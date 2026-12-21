"""
Tests for the admin-only CV profile + export endpoints.

The public site is the CV; this feature is admin-only and its payload carries
the owner's private contact, so authorization is the first thing asserted.
Export data is assembled from the same companies/education/skills the public
homepage renders — seeded here through the real admin CRUD endpoints, except
in the test that writes seed_data.py's education rows with seed_education.
The oss_contributions rows behind the summary placeholders have no CRUD
endpoint, so those tests insert them through the test session.
"""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.oss import OssContribution
from app.schemas.oss import PublicOssContribution
from app.seed_data import seed_education
from app.services.bucket_classifier import Bucket
from app.services.oss_queries import GITHUB_USERNAME
from tests.conftest import TestSessionLocal

PROFILE_URL = "/api/v1/admin/cv/profile"
EXPORT_URL = "/api/v1/admin/cv/export"
PUBLIC_OSS_URL = "/api/v1/oss/contributions"


def _seed_cv_sources(client: TestClient, headers: dict[str, str]) -> None:
    """Create one company, two education rows (degree + cert), two skills."""
    client.post(
        "/api/v1/companies/",
        headers=headers,
        json={
            "name": "Hermes Medical Solutions",
            "title": "QA/RA & Security Specialist",
            "location": "Stockholm, Sweden",
            "start_date": "2024-05-01",
            "end_date": None,
            "order_index": 1,
            "responsibilities": ["Threat modeling", "SBOM-based SCA"],
            "outcomes": ["Cut vulnerability triage time"],
        },
    )
    client.post(
        "/api/v1/education/",
        headers=headers,
        json={
            "institution": "KTH Royal Institute of Technology",
            "degree": "M.Sc.",
            "field_of_study": "Biomedical Engineering",
            "start_date": "2018-08-01",
            "end_date": "2021-06-01",
            "is_certification": False,
            "order_index": 1,
        },
    )
    client.post(
        "/api/v1/education/",
        headers=headers,
        json={
            "institution": "CompTIA",
            "degree": "Security+",
            "start_date": "2024-01-01",
            "end_date": "2026-01-31",
            "is_certification": True,
            "certificate_url": "https://www.credly.com/badges/example/public_url",
            "order_index": 2,
        },
    )
    client.post(
        "/api/v1/skills/",
        headers=headers,
        json={"name": "Python", "category": "Technical", "order_index": 1},
    )
    client.post(
        "/api/v1/skills/",
        headers=headers,
        json={"name": "Threat Modeling", "category": "Security", "order_index": 2},
    )


def _oss_row(repo: str, number: int, **overrides: Any) -> OssContribution:
    """A self-authored merged PR row, which the public OSS endpoint serves."""
    fields: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "github_node_id": f"NODE_{uuid.uuid4().hex[:12]}",
        "kind": "pr",
        "repo_name_with_owner": repo,
        "number": number,
        "title": f"Merged change {number}",
        "url": f"https://github.com/{repo}/pull/{number}",
        "state": "MERGED",
        "is_draft": False,
        "author_login": GITHUB_USERNAME,
        "bucket": Bucket.DONE.value,
        "created_at": datetime(2026, 6, 1, tzinfo=UTC),
        "last_activity_at": datetime(2026, 6, 15, tzinfo=UTC),
        "closed_at": datetime(2026, 6, 15, tzinfo=UTC),
        "merged_at": datetime(2026, 6, 15, tzinfo=UTC),
    }
    fields.update(overrides)
    return OssContribution(**fields)


def _seed_oss_rows(rows: list[OssContribution]) -> None:
    """Insert rows into oss_contributions in the test database."""

    async def insert() -> None:
        async with TestSessionLocal() as session:
            session.add_all(rows)
            await session.commit()

    asyncio.run(insert())


def _seed_education_rows() -> None:
    """Insert seed_data.py's education rows into the test database."""

    async def seed() -> None:
        async with TestSessionLocal() as session:
            await seed_education(session)

    asyncio.run(seed())


class TestCvProfileEndpoint:
    def test_profile_requires_admin(self, client: TestClient, test_user_in_db: dict[str, Any]):
        """A non-admin token never sees the profile (which carries contact)."""
        response = client.get(PROFILE_URL, headers=test_user_in_db["headers"])
        assert response.status_code in (401, 403)

    def test_profile_unauthenticated_rejected(self, client: TestClient):
        assert client.get(PROFILE_URL).status_code in (401, 403)
        assert client.put(PROFILE_URL, json={}).status_code in (401, 403)

    def test_admin_gets_singleton_with_blank_contact(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """First GET creates the singleton; private contact is blank by default."""
        response = client.get(PROFILE_URL, headers=admin_user_in_db["headers"])
        assert response.status_code == 200
        body = response.json()
        assert "id" in body
        assert body["email"] == ""
        assert body["phone"] == ""
        assert body["personnummer"] == ""

    def test_update_profile_persists(self, client: TestClient, admin_user_in_db: dict[str, Any]):
        """PUT applies a partial update and the singleton persists it."""
        headers = admin_user_in_db["headers"]
        response = client.put(
            PROFILE_URL,
            headers=headers,
            json={
                "name": "David Dashti",
                "summary": "Product security engineer.",
                "email": "me@example.com",
                "phone": "+46 70 000 00 00",
                "languages": [{"language": "Swedish", "fluency": "Native"}],
            },
        )
        assert response.status_code == 200
        assert response.json()["email"] == "me@example.com"

        # Same singleton on the next request (no duplicate rows).
        again = client.get(PROFILE_URL, headers=headers).json()
        assert again["summary"] == "Product security engineer."
        assert again["languages"] == [{"language": "Swedish", "fluency": "Native"}]

    def test_update_ignores_explicit_null(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """An explicit JSON null means 'leave unchanged' — never a 500.

        Columns are NOT NULL; writing None would raise on commit. The handler
        skips null-valued fields instead.
        """
        headers = admin_user_in_db["headers"]
        client.put(PROFILE_URL, headers=headers, json={"summary": "Kept."})
        response = client.put(PROFILE_URL, headers=headers, json={"summary": None, "email": None})
        assert response.status_code == 200
        body = response.json()
        assert body["summary"] == "Kept."  # the null did not overwrite it


class TestCvExportEndpoint:
    def test_export_requires_admin(self, client: TestClient, test_user_in_db: dict[str, Any]):
        response = client.get(EXPORT_URL, headers=test_user_in_db["headers"])
        assert response.status_code in (401, 403)

    def test_export_unauthenticated_rejected(self, client: TestClient):
        assert client.get(EXPORT_URL).status_code in (401, 403)

    def test_export_assembles_from_db(self, client: TestClient, admin_user_in_db: dict[str, Any]):
        """Export builds a JSON Resume from profile + companies + education + skills."""
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)
        client.put(
            PROFILE_URL,
            headers=headers,
            json={
                "name": "David Dashti",
                "label": "Product & Application Security Engineer",
                "email": "me@example.com",
                "linkedin_url": "https://www.linkedin.com/in/david-dashti/",
                "github_url": "https://github.com/Dashtid",
                "languages": [{"language": "Swedish", "fluency": "Native"}],
            },
        )

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 200
        cv = response.json()

        # basics from the profile, including private contact (admin-only).
        assert cv["basics"]["name"] == "David Dashti"
        assert cv["basics"]["email"] == "me@example.com"
        assert {p["network"] for p in cv["basics"]["profiles"]} == {"LinkedIn", "GitHub"}
        # personnummer is off by default -> key absent entirely.
        assert "personalNumber" not in cv["basics"]

        # work from companies; open-ended. With no cv_highlights set, the export
        # falls back to outcomes ALONE — never responsibilities + outcomes, which
        # are two parallel descriptions of the same role and restate each other.
        assert len(cv["work"]) == 1
        assert cv["work"][0]["name"] == "Hermes Medical Solutions"
        assert cv["work"][0]["endDate"] == ""
        assert cv["work"][0]["highlights"] == ["Cut vulnerability triage time"]

        # education vs certificate split on is_certification.
        assert [e["institution"] for e in cv["education"]] == ["KTH Royal Institute of Technology"]
        assert [c["name"] for c in cv["certificates"]] == ["Security+"]
        assert cv["certificates"][0]["issuer"] == "CompTIA"

        # flat skills grouped by category, preserving order.
        groups = {g["name"]: g["keywords"] for g in cv["skills"]}
        assert groups["Technical"] == ["Python"]
        assert groups["Security"] == ["Threat Modeling"]

        assert cv["languages"] == [{"language": "Swedish", "fluency": "Native"}]

    def test_export_includes_personnummer_only_when_set(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        client.put(PROFILE_URL, headers=headers, json={"personnummer": "900101-0000"})
        cv = client.get(EXPORT_URL, headers=headers).json()
        assert cv["basics"]["personalNumber"] == "900101-0000"


class TestCvOtherSection:
    """Övrigt / logistics items.

    B-körkort must render as logistics info at the bottom of the CV and can
    NEVER appear in a certifications section. The structural guarantee is
    that it lives in cv_profile.other_items and is exported under "other" —
    a key the certificates assembly cannot reach.
    """

    ITEM = "B-körkort (category B driving licence)"

    def test_other_items_round_trip(self, client: TestClient, admin_user_in_db: dict[str, Any]):
        headers = admin_user_in_db["headers"]
        response = client.put(PROFILE_URL, headers=headers, json={"other_items": [self.ITEM]})
        assert response.status_code == 200
        assert response.json()["other_items"] == [self.ITEM]

        again = client.get(PROFILE_URL, headers=headers).json()
        assert again["other_items"] == [self.ITEM]

    def test_export_carries_other_never_certificates(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)  # includes a real certificate row
        client.put(PROFILE_URL, headers=headers, json={"other_items": [self.ITEM]})

        cv = client.get(EXPORT_URL, headers=headers).json()
        assert cv["other"] == [self.ITEM]
        # The certificates section carries ONLY is_certification education
        # rows; no logistics string can appear there.
        assert all("körkort" not in c["name"].lower() for c in cv["certificates"])
        assert [c["name"] for c in cv["certificates"]] == ["Security+"]

    def test_blank_other_items_rejected_not_500(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """Blank rows 422 at the schema layer — including whitespace-only.

        strip_whitespace runs before min_length, so "   " cannot sneak past
        as a visually blank bullet the way it would with min_length alone.
        """
        headers = admin_user_in_db["headers"]
        for blank in ("", "   "):
            response = client.put(PROFILE_URL, headers=headers, json={"other_items": [blank]})
            assert response.status_code == 422, f"blank item {blank!r} was accepted"


class TestCvHighlightsPrecedence:
    """The CV bullet list must be curated, not the site's two lists concatenated.

    `responsibilities` and `outcomes` describe the same role twice for the
    public detail page. Concatenating them for the CV produced 11 bullets for
    one job.
    """

    def test_cv_highlights_win_over_both_lists(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)

        company_id = client.get("/api/v1/companies/", headers=headers).json()[0]["id"]
        curated = ["Curated CV bullet one", "Curated CV bullet two"]
        patch = client.put(
            f"/api/v1/companies/{company_id}",
            headers=headers,
            json={"cv_highlights": curated},
        )
        assert patch.status_code == 200, patch.text

        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["work"][0]["highlights"] == curated
        # The site's own lists are untouched and must NOT leak into the CV.
        assert "Threat modeling" not in cv["work"][0]["highlights"]
        assert "Cut vulnerability triage time" not in cv["work"][0]["highlights"]

    def test_empty_cv_highlights_means_no_bullets_not_fallback(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """An EMPTY curated list is a decision, not an absence.

        The f3d8b17c6e42 bullet pack trims early-career stints to title+dates
        only. If [] fell through to outcomes/responsibilities, the trim would
        silently resurrect the site's bullets on the printed CV.
        """
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)
        company_id = client.get("/api/v1/companies/", headers=headers).json()[0]["id"]

        patch = client.put(
            f"/api/v1/companies/{company_id}",
            headers=headers,
            json={"cv_highlights": []},
        )
        assert patch.status_code == 200, patch.text

        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["work"][0]["highlights"] == []

    def test_falls_back_to_outcomes_then_responsibilities(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)
        company_id = client.get("/api/v1/companies/", headers=headers).json()[0]["id"]

        # No cv_highlights -> outcomes alone (never concatenated).
        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["work"][0]["highlights"] == ["Cut vulnerability triage time"]

        # No outcomes either -> responsibilities.
        client.put(f"/api/v1/companies/{company_id}", headers=headers, json={"outcomes": []})
        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["work"][0]["highlights"] == ["Threat modeling", "SBOM-based SCA"]


class TestCvCertificateDates:
    def test_certificate_date_is_issue_not_expiry(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """Exporting end_date printed the EXPIRY as if it were the award date."""
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)

        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        cert = cv["certificates"][0]
        assert cert["date"] == "2024-01", "date must be the issue month (start_date)"
        assert cert["expires"] == "2026-01", "expiry belongs in its own field"

    def test_education_keeps_its_verification_url(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """A completed course kept its certificate_url; the export dropped it."""
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)
        client.post(
            "/api/v1/education/",
            headers=headers,
            json={
                "institution": "Företagsuniversitetet",
                "degree": "Cybersecurity Fundamentals (Course)",
                "start_date": "2024-10-01",
                "end_date": "2024-12-31",
                "is_certification": False,
                "certificate_url": "https://example.com/verify/abc",
                "order_index": 3,
            },
        )

        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        course = next(e for e in cv["education"] if "Course" in e["studyType"])
        assert course["url"] == "https://example.com/verify/abc"


class TestCvSeededEducation:
    def test_courses_export_under_education_and_only_the_certification_under_certificates(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """seed_data.py's rows in order_index order: the degrees, the 2026 course and the
        2024 course under education, with Security+ alone under certificates."""
        _seed_education_rows()

        cv = client.get(EXPORT_URL, headers=admin_user_in_db["headers"]).json()
        assert [(e["institution"], e["studyType"]) for e in cv["education"]] == [
            ("KTH Royal Institute of Technology", "Master of Science"),
            ("Lund University", "Bachelor of Science"),
            (
                "Företagsuniversitetet",
                "Management and Coordination of Information and Cyber Security (Course)",
            ),
            ("Företagsuniversitetet", "Cybersecurity Fundamentals (Course)"),
        ]
        assert [c["name"] for c in cv["certificates"]] == ["Security+"]

        course = cv["education"][2]
        # No field of study: the CV titles the entry with the course name alone.
        assert course["area"] == ""
        assert course["location"] == "Stockholm, Sweden"
        assert (course["startDate"], course["endDate"]) == ("2026-08", "2026-12")
        [description] = course["courses"]
        assert description.startswith("Sixteen-week YH course at half pace (40 YH credits)")
        assert course["url"] == (
            "https://foretagsuniversitetet-yh.trueoriginal.com/"
            "utbildningsbevis-226768-datacourse-select-title-4437/?lang=en"
        )


class TestCvPhoto:
    """The headshot rides in the 401-gated payload, never a public file."""

    _PNG = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )

    def test_photo_round_trips_and_reaches_export(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        assert (
            client.put(
                "/api/v1/admin/cv/profile", headers=headers, json={"photo": self._PNG}
            ).status_code
            == 200
        )

        assert client.get("/api/v1/admin/cv/profile", headers=headers).json()["photo"] == self._PNG
        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["basics"]["image"] == self._PNG

    def test_absent_photo_omits_the_key(self, client: TestClient, admin_user_in_db: dict[str, Any]):
        headers = admin_user_in_db["headers"]
        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert "image" not in cv["basics"]

    def test_non_image_data_uri_rejected(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """An <img src> fed an unrestricted data: URI is an injection surface."""
        headers = admin_user_in_db["headers"]
        for bad in (
            "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
            "javascript:alert(1)",
            "https://example.com/photo.jpg",
        ):
            resp = client.put("/api/v1/admin/cv/profile", headers=headers, json={"photo": bad})
            assert resp.status_code == 422, f"{bad!r} should be rejected, got {resp.status_code}"


class TestCvHighlightsStayPrivate:
    def test_public_companies_endpoint_never_returns_cv_highlights(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """GET /api/v1/companies/ is PUBLIC — the printed CV's wording is not.

        cv_highlights briefly sat on CompanyBase, which CompanyResponse
        inherits, so the curated CV bullets were served on the open API.
        """
        headers = admin_user_in_db["headers"]
        _seed_cv_sources(client, headers)
        company_id = client.get("/api/v1/companies/", headers=headers).json()[0]["id"]
        client.put(
            f"/api/v1/companies/{company_id}",
            headers=headers,
            json={"cv_highlights": ["Curated CV bullet"]},
        )

        public = client.get("/api/v1/companies/")
        assert public.status_code == 200
        body = public.text
        assert "cv_highlights" not in body
        assert "Curated CV bullet" not in body

        # ...but it still reaches the admin-gated CV export.
        cv = client.get("/api/v1/admin/cv/export", headers=headers).json()
        assert cv["work"][0]["highlights"] == ["Curated CV bullet"]


class TestCvSummaryPlaceholders:
    """The export fills in basics.summary from the rows the public OSS endpoint serves.

    The stored summary keeps its placeholders: GET and PUT /profile return the
    raw text, which the admin form writes back on save.
    """

    TEMPLATE = (
        "{merged_prs} merged pull requests in {merged_projects} projects, "
        "{security_merged_prs} of them in {security_tools}."
    )

    def test_export_fills_in_the_summary_and_the_profile_keeps_the_text(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_oss_rows(
            [
                _oss_row("anchore/grype", 1),
                _oss_row("anchore/syft", 2),
                _oss_row("anchore/syft", 3),
                _oss_row("pydicom/pydicom", 4),
            ]
        )
        saved = client.put(PROFILE_URL, headers=headers, json={"summary": self.TEMPLATE})
        assert saved.status_code == 200
        assert saved.json()["summary"] == self.TEMPLATE

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 200
        assert response.json()["basics"]["summary"] == (
            "Four merged pull requests in three projects, three of them in Syft, Grype."
        )
        # The export wrote nothing back to cv_profile.
        assert client.get(PROFILE_URL, headers=headers).json()["summary"] == self.TEMPLATE

    def test_export_counts_the_rows_the_public_endpoint_serves(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        """Rows the public filter drops are left out of the counts as well."""
        headers = admin_user_in_db["headers"]
        served = [_oss_row(f"example/project-{index}", index) for index in range(10)]
        served += [_oss_row("example/project-0", 10), _oss_row("example/project-1", 11)]
        dropped = [
            _oss_row("example/dropped", 20, author_login="someone-else"),
            _oss_row("example/dropped", 21, author_login=None),
            _oss_row("example/dropped", 22, state="OPEN", closed_at=None, merged_at=None),
            _oss_row("example/dropped", 23, state="CLOSED", merged_at=None),
            _oss_row("example/dropped", 24, is_draft=True),
            _oss_row("example/dropped", 25, kind="issue", state="CLOSED"),
        ]
        _seed_oss_rows(served + dropped)
        client.put(
            PROFILE_URL,
            headers=headers,
            json={"summary": "{merged_prs} merged pull requests in {merged_projects} projects."},
        )

        public = client.get(PUBLIC_OSS_URL).json()
        projects = {row["repoNameWithOwner"] for row in public}
        assert (len(public), len(projects)) == (12, 10)
        cv = client.get(EXPORT_URL, headers=headers).json()
        assert cv["basics"]["summary"] == (
            f"{len(public)} merged pull requests in {len(projects)} projects."
        )

    def test_an_unknown_placeholder_answers_409_naming_it(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_oss_rows([_oss_row("anchore/syft", 1)])
        client.put(PROFILE_URL, headers=headers, json={"summary": "Merged {merged_pr} so far."})

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert "unknown placeholder {merged_pr}" in detail
        assert "{merged_prs}, {merged_projects}, {security_merged_prs}, {security_tools}" in detail

        profile = client.get(PROFILE_URL, headers=headers)
        assert profile.status_code == 200
        assert profile.json()["summary"] == "Merged {merged_pr} so far."

    @pytest.mark.parametrize(
        "summary", ["{{merged_prs}} merged.", "{ merged_prs } merged.", "Since {2026}."]
    )
    def test_a_brace_outside_a_placeholder_answers_409(
        self, client: TestClient, admin_user_in_db: dict[str, Any], summary: str
    ):
        """No brace reaches the CV: a double-braced or spaced placeholder is refused,
        not filled in half-way or printed raw."""
        headers = admin_user_in_db["headers"]
        _seed_oss_rows([_oss_row("anchore/syft", 1)])
        client.put(PROFILE_URL, headers=headers, json={"summary": summary})

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 409
        assert f'not part of a placeholder, near "{summary}"' in response.json()["detail"]

    def test_a_zero_value_answers_409_and_points_at_the_oss_refresh(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        client.put(
            PROFILE_URL, headers=headers, json={"summary": "{merged_prs} merged pull requests."}
        )

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert "uses {merged_prs}" in detail
        assert "holds no merged pull requests yet" in detail
        assert "Refresh it in /admin/oss" in detail

    def test_no_security_tool_row_answers_409_for_the_tool_list(
        self, client: TestClient, admin_user_in_db: dict[str, Any]
    ):
        headers = admin_user_in_db["headers"]
        _seed_oss_rows([_oss_row("pydicom/pydicom", 1)])
        client.put(PROFILE_URL, headers=headers, json={"summary": "Merged in {security_tools}."})

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert "uses {security_tools}" in detail
        assert "no merged pull requests in a security tool" in detail

    @pytest.mark.parametrize(
        "summary",
        ["Product security engineer.", "Security (product) engineer: [SBOM] <SPDX>."],
    )
    def test_a_summary_without_a_brace_exports_on_an_empty_table(
        self, client: TestClient, admin_user_in_db: dict[str, Any], summary: str
    ):
        headers = admin_user_in_db["headers"]
        client.put(PROFILE_URL, headers=headers, json={"summary": summary})

        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 200
        assert response.json()["basics"]["summary"] == summary

    def test_only_a_summary_with_a_brace_reads_the_oss_rows(
        self,
        client: TestClient,
        admin_user_in_db: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ):
        """The export reads the rows through the shared select, and only for a summary
        that holds a brace."""
        sessions: list[AsyncSession] = []
        row = PublicOssContribution(
            repo_name_with_owner="anchore/syft",
            number=1,
            title="A merged pull request",
            url="https://github.com/anchore/syft/pull/1",
            merged_at=datetime(2026, 1, 1, tzinfo=UTC),
        )

        async def recorded(session: AsyncSession) -> list[PublicOssContribution]:
            sessions.append(session)
            return [row]

        monkeypatch.setattr("app.api.v1.cv.list_public_contributions", recorded)
        headers = admin_user_in_db["headers"]

        client.put(PROFILE_URL, headers=headers, json={"summary": "Product security engineer."})
        assert client.get(EXPORT_URL, headers=headers).status_code == 200
        assert sessions == []

        client.put(PROFILE_URL, headers=headers, json={"summary": "{merged_prs} merged."})
        response = client.get(EXPORT_URL, headers=headers)
        assert response.status_code == 200
        assert response.json()["basics"]["summary"] == "One merged."
        assert len(sessions) == 1
        assert isinstance(sessions[0], AsyncSession)

        client.put(PROFILE_URL, headers=headers, json={"summary": "A closing } alone."})
        assert client.get(EXPORT_URL, headers=headers).status_code == 409
        assert len(sessions) == 2
