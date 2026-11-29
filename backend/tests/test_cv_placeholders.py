"""Pure-function tests for the CV summary placeholders.

``render_placeholders`` gets PublicOssContribution rows built in memory, the
same DTO the public OSS endpoint serves, so no database is involved. The CV
export's own tests (test_cv_export.py) cover the route, the 409 and the
shared select.
"""

from datetime import UTC, datetime

import pytest

from app.schemas.oss import PublicOssContribution
from app.services.cv_placeholders import (
    PLACEHOLDERS,
    SECURITY_TOOLS,
    CvPlaceholderError,
    render_placeholders,
)
from app.services.oss_queries import TRACKED_REPOS

# Merged PRs per repository: 19 in 11 repositories, 8 of them in security tools.
SPREAD: dict[str, int] = {
    "fo-dicom/fo-dicom": 3,
    "Efferent-Health/fo-dicom.Codecs": 3,
    "anchore/syft": 2,
    "anchore/grype": 2,
    "DefectDojo/django-DefectDojo": 2,
    "pydicom/pydicom": 2,
    "anchore/stereoscope": 1,
    "data-privacy-stack/presidio": 1,
    "scanoss/purl2cpe": 1,
    "flameshot-org/flameshot": 1,
    "cartography-cncf/cartography": 1,
}


def _rows(*repos: str) -> list[PublicOssContribution]:
    """One merged PR for each argument, in the repository it names."""
    return [
        PublicOssContribution(
            repo_name_with_owner=repo,
            number=number,
            title=f"Merged change {number}",
            url=f"https://github.com/{repo}/pull/{number}",
            merged_at=datetime(2026, 6, 1, tzinfo=UTC),
        )
        for number, repo in enumerate(repos, start=1)
    ]


def _spread_rows() -> list[PublicOssContribution]:
    return _rows(*[repo for repo, count in SPREAD.items() for _ in range(count)])


class TestSecurityTools:
    def test_every_security_tool_is_a_tracked_repo(self) -> None:
        """Only TRACKED_REPOS get rows, so a key outside it could never count."""
        assert set(SECURITY_TOOLS) <= set(TRACKED_REPOS)

    def test_names_and_order(self) -> None:
        assert list(SECURITY_TOOLS.items()) == [
            ("anchore/syft", "Syft"),
            ("anchore/grype", "Grype"),
            ("anchore/stereoscope", "Stereoscope"),
            ("DefectDojo/django-DefectDojo", "DefectDojo"),
            ("cartography-cncf/cartography", "Cartography"),
            ("bridgecrewio/checkov", "Checkov"),
        ]


class TestValues:
    def test_the_four_values(self) -> None:
        text = (
            "{merged_prs} merged pull requests in {merged_projects} projects, "
            "{security_merged_prs} of them in {security_tools}."
        )
        assert render_placeholders(text, _spread_rows()) == (
            "19 merged pull requests in 11 projects, "
            "eight of them in Syft, Grype, Stereoscope, DefectDojo, Cartography."
        )

    def test_projects_count_distinct_repositories(self) -> None:
        rows = _rows("anchore/syft", "anchore/syft", "anchore/syft", "pydicom/pydicom")
        assert render_placeholders("In {merged_projects} projects", rows) == "In two projects"

    def test_security_count_leaves_other_repositories_out(self) -> None:
        rows = _rows("anchore/grype", "pydicom/pydicom", "scanoss/purl2cpe", "anchore/grype")
        assert render_placeholders("With {security_merged_prs}", rows) == "With two"

    def test_a_repeated_placeholder_is_filled_every_time(self) -> None:
        rows = _rows("anchore/syft", "anchore/grype")
        text = "{merged_prs} merged; again {merged_prs}."
        assert render_placeholders(text, rows) == "Two merged; again two."


class TestNumberRule:
    @pytest.mark.parametrize(
        ("count", "printed"),
        [
            (1, "one"),
            (2, "two"),
            (3, "three"),
            (4, "four"),
            (5, "five"),
            (6, "six"),
            (7, "seven"),
            (8, "eight"),
            (9, "nine"),
            (10, "10"),
            (19, "19"),
            (120, "120"),
        ],
    )
    def test_one_to_nine_are_words_and_ten_up_are_digits(self, count: int, printed: str) -> None:
        rows = _rows(*["anchore/syft"] * count)
        assert render_placeholders("In all {merged_prs} merged", rows) == f"In all {printed} merged"

    @pytest.mark.parametrize(
        "text",
        [
            "{merged_prs} merged.",
            "Upstream work. {merged_prs} merged.",
            "Upstream work! {merged_prs} merged.",
            "Upstream work? {merged_prs} merged.",
            "Upstream work.  {merged_prs} merged.",
            "Upstream work.\t{merged_prs} merged.",
            "Upstream work.\n\n{merged_prs} merged.",
            "Upstream work.\r\n{merged_prs} merged.",
            "Upstream work.\N{NO-BREAK SPACE}{merged_prs} merged.",
            "  {merged_prs} merged.",
            "\n{merged_prs} merged.",
        ],
    )
    def test_a_number_word_is_capitalised_where_a_sentence_starts(self, text: str) -> None:
        rows = _rows(*["anchore/syft"] * 8)
        assert render_placeholders(text, rows) == text.replace("{merged_prs}", "Eight")

    @pytest.mark.parametrize(
        "text",
        [
            "In all, {merged_prs} merged.",
            "Merged: {merged_prs}.",
            "Merged ({merged_prs}).",
            "Release 2.{merged_prs} merged.",
            "Release 2.5 {merged_prs} merged.",
            "Upstream work\n{merged_prs} merged.",
            "Upstream work\r\n{merged_prs} merged.",
        ],
    )
    def test_a_number_word_inside_a_sentence_stays_lowercase(self, text: str) -> None:
        """The CV prints the summary as one paragraph, so a line break without a
        full stop before it opens no sentence."""
        rows = _rows(*["anchore/syft"] * 8)
        assert render_placeholders(text, rows) == text.replace("{merged_prs}", "eight")

    def test_digits_are_the_same_at_a_sentence_start(self) -> None:
        assert render_placeholders("{merged_prs} merged.", _spread_rows()) == "19 merged."

    def test_each_placeholder_is_capitalised_by_its_own_position(self) -> None:
        rows = _rows("anchore/syft", "anchore/syft", "pydicom/pydicom")
        text = "{merged_prs} merged in {merged_projects} projects. {security_merged_prs} in Syft."
        assert render_placeholders(text, rows) == "Three merged in two projects. Two in Syft."


class TestSecurityToolList:
    def test_names_follow_the_mapping_order_not_the_row_order(self) -> None:
        rows = _rows(
            "cartography-cncf/cartography",
            "anchore/grype",
            "pydicom/pydicom",
            "anchore/syft",
            "anchore/syft",
        )
        assert render_placeholders("{security_tools}", rows) == "Syft, Grype, Cartography"

    def test_only_tools_with_a_merged_row_are_named(self) -> None:
        rows = _rows("bridgecrewio/checkov", "scanoss/purl2cpe")
        assert render_placeholders("Contributed to {security_tools}.", rows) == (
            "Contributed to Checkov."
        )

    def test_every_tool_with_a_row_is_named(self) -> None:
        rows = _rows(*SECURITY_TOOLS)
        assert render_placeholders("{security_tools}", rows) == ", ".join(SECURITY_TOOLS.values())


class TestFailClosed:
    def test_an_unknown_placeholder_raises_and_lists_the_known_ones(self) -> None:
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders("Merged {merged_pr} so far.", _spread_rows())
        assert raised.value.placeholder == "{merged_pr}"
        message = str(raised.value)
        assert "unknown placeholder {merged_pr}" in message
        assert all(f"{{{name}}}" in message for name in PLACEHOLDERS)

    @pytest.mark.parametrize("written", ["{Merged_PRs}", "{Merged_prs}", "{MERGED_PRS}"])
    def test_a_placeholder_in_another_case_is_unknown(self, written: str) -> None:
        """Names are compared case-sensitively, so a capital letter fails closed."""
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders(f"Merged {written} so far.", _spread_rows())
        assert raised.value.placeholder == written
        assert f"unknown placeholder {written}" in str(raised.value)

    def test_an_unknown_placeholder_is_reported_before_an_empty_one(self) -> None:
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders("{merged_prs} merged, {typo}.", [])
        assert raised.value.placeholder == "{typo}"

    @pytest.mark.parametrize(
        ("text", "brace"),
        [
            ("{{merged_prs}} merged", "{"),
            ("{{ merged_prs }} merged", "{"),
            ("{merged_prs}} merged", "}"),
            ("{{merged_prs} merged", "{"),
            ("{ merged_prs } merged", "{"),
            ("{merged-prs} merged", "{"),
            ("{merged prs} merged", "{"),
            ("Since {2026}.", "{"),
            ("Empty {} braces", "{"),
            ("A lone } brace", "}"),
        ],
    )
    def test_a_brace_outside_a_placeholder_raises(self, text: str, brace: str) -> None:
        """Filling only the inner {merged_prs} of {{merged_prs}}, or skipping
        { merged_prs }, would leave a brace on the CV."""
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders(text, _spread_rows())
        assert raised.value.placeholder == brace
        message = str(raised.value)
        assert f'not part of a placeholder, near "{text}"' in message
        assert "in single braces with no spaces, as in {merged_prs}" in message

    def test_a_stray_brace_is_quoted_with_thirty_characters_on_each_side(self) -> None:
        text = "x" * 50 + " {2026}\n" + "y" * 50
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders(text, _spread_rows())
        assert f'near "{"x" * 29} {{2026}} {"y" * 24}"' in str(raised.value)

    def test_a_stray_brace_is_reported_before_an_unknown_or_empty_placeholder(self) -> None:
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders("{typo} and {merged_prs} since {2026}", [])
        assert raised.value.placeholder == "{"
        assert 'near "{typo} and {merged_prs} since {2026}"' in str(raised.value)

    def test_adjacent_placeholders_hold_no_stray_brace(self) -> None:
        """A "}{" closes one placeholder and opens the next; 19 and 11 print side by side."""
        assert render_placeholders("{merged_prs}{merged_projects}", _spread_rows()) == "1911"

    @pytest.mark.parametrize("name", PLACEHOLDERS)
    def test_every_placeholder_raises_without_merged_rows(self, name: str) -> None:
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders(f"Count: {{{name}}}.", [])
        assert raised.value.placeholder == f"{{{name}}}"
        message = str(raised.value)
        assert f"uses {{{name}}}" in message
        assert "holds no merged pull requests" in message
        assert "Refresh it in /admin/oss" in message

    @pytest.mark.parametrize("name", ["security_merged_prs", "security_tools"])
    def test_a_security_placeholder_raises_without_a_security_tool_row(self, name: str) -> None:
        rows = _rows("pydicom/pydicom", "scanoss/purl2cpe")
        assert render_placeholders("{merged_prs} merged", rows) == "Two merged"
        with pytest.raises(CvPlaceholderError) as raised:
            render_placeholders(f"{{merged_prs}} merged, {{{name}}} in tools.", rows)
        assert raised.value.placeholder == f"{{{name}}}"
        message = str(raised.value)
        assert "no merged pull requests in a security tool" in message
        assert ", ".join(SECURITY_TOOLS.values()) in message
        assert "Refresh it in /admin/oss" in message


class TestTextWithoutBraces:
    @pytest.mark.parametrize(
        "text",
        [
            "",
            "Product security engineer.",
            "Security (product) engineer: [SBOM] <SPDX>, 100% public.\nSecond line.",
        ],
    )
    def test_comes_back_unchanged_even_without_rows(self, text: str) -> None:
        assert render_placeholders(text, []) == text
