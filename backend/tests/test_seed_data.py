"""
Tests for seed_data.py - database seeding functionality
"""

import pytest
from sqlalchemy import select

from app.database import Base
from app.models.company import Company
from app.models.education import Education
from app.models.project import Project
from app.models.skill import Skill
from app.seed_data import (
    clear_existing_data,
    seed_companies,
    seed_education,
    seed_projects,
    seed_skills,
)
from tests.conftest import TestSessionLocal, test_engine


@pytest.fixture
async def db_session():
    """Create database tables and provide a session for testing."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


class TestSeedCompanies:
    """Tests for seed_companies function."""

    @pytest.mark.asyncio
    async def test_seed_companies_creates_correct_count(self, db_session):
        """Test that seed_companies creates exactly 8 companies."""
        await seed_companies(db_session)

        result = await db_session.execute(select(Company))
        companies = result.scalars().all()
        assert len(companies) == 8

    @pytest.mark.asyncio
    async def test_seed_companies_idempotent(self, db_session):
        """Test that running seed_companies twice doesn't duplicate data."""
        await seed_companies(db_session)
        await seed_companies(db_session)

        result = await db_session.execute(select(Company))
        companies = result.scalars().all()
        assert len(companies) == 8

    @pytest.mark.asyncio
    async def test_seed_companies_has_required_fields(self, db_session):
        """Test that seeded companies have all required fields."""
        await seed_companies(db_session)

        result = await db_session.execute(select(Company))
        companies = result.scalars().all()

        for company in companies:
            assert company.name is not None
            assert company.title is not None
            assert company.description is not None
            assert company.location is not None
            assert company.start_date is not None
            assert company.order_index is not None


class TestSeedProjects:
    """Tests for seed_projects function."""

    @pytest.mark.asyncio
    async def test_seed_projects_creates_correct_count(self, db_session):
        """Test that seed_projects creates exactly 3 projects."""
        await seed_projects(db_session)

        result = await db_session.execute(select(Project))
        projects = result.scalars().all()
        assert len(projects) == 3

    @pytest.mark.asyncio
    async def test_every_seeded_project_advertises_an_openable_repo(self, db_session):
        """Every seeded project must point at a Dashtid repo on GitHub, and
        technologies must be a LIST (the column is JSON).
        """
        await seed_projects(db_session)
        projects = (await db_session.execute(select(Project))).scalars().all()

        assert projects, "seed must produce projects"
        for project in projects:
            assert project.github_url, f"{project.name} has no github_url"
            assert project.github_url.startswith("https://github.com/Dashtid/"), project.github_url
            assert isinstance(project.technologies, list), (
                f"{project.name}.technologies must be a list, got "
                f"{type(project.technologies).__name__}"
            )

    @pytest.mark.asyncio
    async def test_seed_projects_has_required_fields(self, db_session):
        """Test that seeded projects have all required fields."""
        await seed_projects(db_session)

        result = await db_session.execute(select(Project))
        projects = result.scalars().all()

        for project in projects:
            assert project.name is not None
            assert project.description is not None
            assert project.technologies is not None
            assert project.order_index is not None


class TestSeedSkills:
    """Tests for seed_skills function."""

    @pytest.mark.asyncio
    async def test_seed_skills_creates_correct_count(self, db_session):
        """Test that seed_skills creates exactly 20 skills.

        The generated CV assembles from this table, so a keyword missing
        here is a keyword missing from the document.
        """
        await seed_skills(db_session)

        result = await db_session.execute(select(Skill))
        skills = result.scalars().all()
        assert len(skills) == 20

    @pytest.mark.asyncio
    async def test_seed_skills_keyword_policy(self, db_session):
        """The seeded skills carry the required names and none of the excluded ones.

        Existing prod is converged by the b5d21e04c7a9 data migration (the
        seed alone cannot reach a populated table).
        """
        await seed_skills(db_session)

        result = await db_session.execute(select(Skill))
        names = {s.name for s in result.scalars().all()}

        required = {
            "NIS 2",
            "GAMP 5",
            "IEC 62304",
            "IEC 81001-5-1",
            "Threat Modeling",
            "Application Security",
            "Software Supply-Chain Security (SBOM)",
            "Secure SDLC",
            "Vulnerability Management",
            "Kubernetes",
            "FDA Premarket Cybersecurity (524B)",
            "HL7",
        }
        assert required <= names, f"required names missing from seed: {required - names}"

        # Substring match on lower-cased names: none of these may appear in
        # any seeded skill name.
        lowered = {n.lower() for n in names}
        for banned in (
            "iso 27001",
            "owasp",
            "pentest",
            "penetration",
            "django",
            "react",
            "azure",
            "auditing",
            "fhir",
        ):
            assert not any(banned in n for n in lowered), (
                f"excluded term '{banned}' present in seeded skills"
            )

        # Removed from existing databases by a7f3c81d9b24. Matched exactly,
        # not as substrings: "SQL" would otherwise ban PostgreSQL, which is a
        # legitimate future entry. The Portfolio Site project row still lists
        # the stack the site is built with; this check reads skills rows only.
        exact_excluded = {"JavaScript/TypeScript", "SQL", "FastAPI", "Vue.js"}
        assert exact_excluded.isdisjoint(names), (
            f"exactly-matched exclusions back in the seed: {exact_excluded & names}"
        )

    @pytest.mark.asyncio
    async def test_seed_skills_column_mapping(self, db_session):
        """Test that skill data maps to correct model columns.

        This test validates that proficiency_level and years_of_experience
        are correctly set (not None) on created skills.
        """
        await seed_skills(db_session)

        result = await db_session.execute(select(Skill))
        skills = result.scalars().all()

        for skill in skills:
            assert skill.name is not None
            assert skill.category is not None
            assert skill.proficiency_level is not None, (
                f"Skill '{skill.name}' has None proficiency_level - "
                "check seed_data.py column mapping"
            )
            assert skill.years_of_experience is not None, (
                f"Skill '{skill.name}' has None years_of_experience - "
                "check seed_data.py column mapping"
            )
            assert skill.order_index is not None

    @pytest.mark.asyncio
    async def test_seed_skills_proficiency_range(self, db_session):
        """Test that proficiency levels are within valid range (0-100)."""
        await seed_skills(db_session)

        result = await db_session.execute(select(Skill))
        skills = result.scalars().all()

        for skill in skills:
            if skill.proficiency_level is not None:
                assert 0 <= skill.proficiency_level <= 100, (
                    f"Skill '{skill.name}' has invalid proficiency_level: {skill.proficiency_level}"
                )


class TestSeedEducation:
    """Tests for seed_education function."""

    @pytest.mark.asyncio
    async def test_seed_education_creates_correct_count(self, db_session):
        """Test that seed_education creates exactly 5 education records."""
        await seed_education(db_session)

        result = await db_session.execute(select(Education))
        education_items = result.scalars().all()
        # Two degrees (KTH, Lund) + two courses + one certification (Security+).
        assert len(education_items) == 5

    @pytest.mark.asyncio
    async def test_seed_education_orders_degrees_then_the_rest_newest_first(self, db_session):
        """order_index puts the degrees first, then the 2026 course, Security+ and the 2024
        course, with no two rows sharing a value; only Security+ is a certification."""
        await seed_education(db_session)

        result = await db_session.execute(select(Education).order_by(Education.order_index))
        rows = result.scalars().all()
        assert [(row.institution, row.degree, row.is_certification) for row in rows] == [
            ("KTH Royal Institute of Technology", "Master of Science", False),
            ("Lund University", "Bachelor of Science", False),
            (
                "Företagsuniversitetet",
                "Management and Coordination of Information and Cyber Security (Course)",
                False,
            ),
            ("CompTIA", "Security+", True),
            ("Företagsuniversitetet", "Cybersecurity Fundamentals (Course)", False),
        ]
        assert [row.order_index for row in rows] == [1, 2, 3, 4, 5]

    @pytest.mark.asyncio
    async def test_seed_education_has_required_fields(self, db_session):
        """Test that seeded education items have all required fields."""
        await seed_education(db_session)

        result = await db_session.execute(select(Education))
        education_items = result.scalars().all()

        for edu in education_items:
            assert edu.institution is not None
            assert edu.degree is not None
            assert edu.start_date is not None
            assert edu.end_date is not None
            assert edu.location is not None
        # field_of_study is optional: the 2026 course has none, since its degree
        # names the subject; every other row has one.
        assert [edu.degree for edu in education_items if edu.field_of_study is None] == [
            "Management and Coordination of Information and Cyber Security (Course)"
        ]


class TestClearExistingData:
    """Tests for clear_existing_data function."""

    @pytest.mark.asyncio
    async def test_clear_existing_data_removes_all_records(self, db_session):
        """Test that clear_existing_data removes all records from all tables."""
        # First seed data
        await seed_companies(db_session)
        await seed_projects(db_session)
        await seed_skills(db_session)
        await seed_education(db_session)

        # Verify data exists
        companies = (await db_session.execute(select(Company))).scalars().all()
        assert len(companies) > 0

        # Clear all data
        await clear_existing_data(db_session)

        # Verify all tables are empty
        companies = (await db_session.execute(select(Company))).scalars().all()
        projects = (await db_session.execute(select(Project))).scalars().all()
        skills = (await db_session.execute(select(Skill))).scalars().all()
        education = (await db_session.execute(select(Education))).scalars().all()

        assert len(companies) == 0
        assert len(projects) == 0
        assert len(skills) == 0
        assert len(education) == 0

    @pytest.mark.asyncio
    async def test_clear_existing_data_respects_fk_constraints(self, db_session):
        """Test that clear_existing_data deletes in correct order for FK constraints."""
        # Seed all data
        await seed_companies(db_session)
        await seed_projects(db_session)
        await seed_skills(db_session)
        await seed_education(db_session)

        # This should not raise FK constraint errors
        await clear_existing_data(db_session)

        # If we get here without exception, FK order is correct


class TestSeedDataIntegration:
    """Integration tests for full seeding workflow."""

    @pytest.mark.asyncio
    async def test_full_seed_workflow(self, db_session):
        """Test complete seeding of all data types."""
        await seed_companies(db_session)
        await seed_projects(db_session)
        await seed_skills(db_session)
        await seed_education(db_session)

        # Verify all data was created
        companies = (await db_session.execute(select(Company))).scalars().all()
        projects = (await db_session.execute(select(Project))).scalars().all()
        skills = (await db_session.execute(select(Skill))).scalars().all()
        education = (await db_session.execute(select(Education))).scalars().all()

        assert len(companies) == 8
        assert len(projects) == 3
        assert len(skills) == 20
        assert len(education) == 5

    @pytest.mark.asyncio
    async def test_reseed_after_clear(self, db_session):
        """Test that data can be reseeded after clearing."""
        # First seed
        await seed_companies(db_session)
        await seed_projects(db_session)
        await seed_skills(db_session)
        await seed_education(db_session)

        # Clear
        await clear_existing_data(db_session)

        # Reseed
        await seed_companies(db_session)
        await seed_projects(db_session)
        await seed_skills(db_session)
        await seed_education(db_session)

        # Verify
        companies = (await db_session.execute(select(Company))).scalars().all()
        assert len(companies) == 8


@pytest.mark.usefixtures("db_session")
class TestSeedDataMain:
    """Tests for the ``main()`` orchestrator in seed_data.

    Covers the previously-uncovered lines 466-491 (the CLI entry point).
    The function does its own engine + session bootstrap, so we patch the
    module-level ``engine`` to point at the test engine before invoking it.
    db_session creates the tables before each test and drops them after it,
    so the rows main() commits do not reach the tests that run next.
    """

    @pytest.mark.asyncio
    async def test_main_seeds_all_data_types(self, monkeypatch):
        """``main()`` runs the four seed_* functions and commits via its own
        session. Patching the module-level engine redirects everything to
        the test database.
        """
        from app import seed_data  # noqa: PLC0415
        from tests.conftest import test_engine  # noqa: PLC0415

        monkeypatch.setattr(seed_data, "engine", test_engine)

        # Run the orchestrator. It is expected to:
        #   - call Base.metadata.create_all (a no-op: db_session made the tables)
        #   - seed companies/projects/skills/education
        #   - call engine.dispose(), which closes the test engine's connections;
        #     the session below checks out a new one.
        await seed_data.main()

        from tests.conftest import TestSessionLocal  # noqa: PLC0415

        async with TestSessionLocal() as session:
            assert len((await session.execute(select(Company))).scalars().all()) == 8
            assert len((await session.execute(select(Project))).scalars().all()) == 3
            assert len((await session.execute(select(Skill))).scalars().all()) == 20
            assert len((await session.execute(select(Education))).scalars().all()) == 5

    @pytest.mark.asyncio
    async def test_main_rolls_back_on_seed_failure(self, monkeypatch):
        """If any seed_* call raises, ``main()`` re-raises so the CLI exits
        non-zero. The ``async with AsyncSession`` block handles teardown.
        """
        from app import seed_data  # noqa: PLC0415
        from tests.conftest import test_engine  # noqa: PLC0415

        monkeypatch.setattr(seed_data, "engine", test_engine)

        async def _boom(_session):
            raise RuntimeError("simulated seed failure")

        monkeypatch.setattr(seed_data, "seed_companies", _boom)

        with pytest.raises(RuntimeError, match="simulated seed failure"):
            await seed_data.main()
