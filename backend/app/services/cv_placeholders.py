"""Placeholders in the CV summary, filled in from the public OSS rows.

``render_placeholders`` replaces ``{merged_prs}``, ``{merged_projects}``,
``{security_merged_prs}`` and ``{security_tools}`` with values counted from
the rows ``GET /api/v1/oss/contributions`` serves (``app.services.oss_public``).
Only the CV export calls it, on its own copy of ``cv_profile.summary``; the
stored column keeps the placeholders, so the profile form reads and writes the
raw text and every export counts again.

Rendering fails closed: a brace that is not part of a placeholder, an unknown
placeholder, or one whose value is 0 or empty, raises ``CvPlaceholderError``
instead of printing a brace or a zero on the CV.
"""

import re
from collections.abc import Mapping, Sequence
from types import MappingProxyType

from app.schemas.oss import PublicOssContribution

SECURITY_TOOLS: Mapping[str, str] = MappingProxyType(
    {
        "anchore/syft": "Syft",
        "anchore/grype": "Grype",
        "anchore/stereoscope": "Stereoscope",
        "DefectDojo/django-DefectDojo": "DefectDojo",
        "cartography-cncf/cartography": "Cartography",
        "bridgecrewio/checkov": "Checkov",
    }
)
"""Tracked repos that count as security tools, mapped to the name the CV prints.

``{security_tools}`` lists the names in this order. Every key must be an entry
of ``oss_queries.TRACKED_REPOS``, the repos the refresh searches;
``tests/test_cv_placeholders.py`` checks it.
"""

PLACEHOLDERS: tuple[str, ...] = (
    "merged_prs",
    "merged_projects",
    "security_merged_prs",
    "security_tools",
)
"""The placeholder names ``render_placeholders`` fills in, without their braces."""

# A name directly in braces, in any case; only the PLACEHOLDERS names are filled
# in, so {Merged_prs} is unknown.
_TOKEN = re.compile(r"\{([A-Za-z][A-Za-z0-9_]*)\}")

# A name in braces, or a single brace outside one. A one-character match is a
# brace no placeholder accounts for, as in {{merged_prs}}, { merged_prs } or {2026}.
_TOKEN_OR_BRACE = re.compile(r"\{[A-Za-z][A-Za-z0-9_]*\}|[{}]")

# The text before a number word that opens a sentence: only white space, or a
# ".", "!" or "?" and white space, line breaks included. The CV prints the
# summary as one paragraph, so a line break alone opens no sentence.
_SENTENCE_START = re.compile(r"(?:\A|[.!?]\s)\s*\Z")

_NUMBER_WORDS: tuple[str, ...] = (
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
)


class CvPlaceholderError(ValueError):
    """A placeholder in the CV summary that cannot be filled in.

    ``placeholder`` is the placeholder as written, braces included, or the
    single brace that is not part of one. The message names it and says what
    to change; the CV export answers 409 with the message as its detail.
    """

    def __init__(self, placeholder: str, message: str) -> None:
        super().__init__(message)
        self.placeholder = placeholder


def _stray_brace(text: str, match: re.Match[str]) -> CvPlaceholderError:
    """The error for a brace that is not part of a placeholder, quoted with up to
    30 characters on each side and its whitespace collapsed."""
    start = match.start()
    near = " ".join(text[max(0, start - 30) : start + 31].split())
    return CvPlaceholderError(
        match.group(0),
        f'The CV summary has a brace that is not part of a placeholder, near "{near}". '
        "Write each placeholder in single braces with no spaces, as in {merged_prs}, "
        "and remove any other brace from the summary.",
    )


def _unknown(name: str) -> CvPlaceholderError:
    """The error for a name in braces that is not in PLACEHOLDERS, compared case-sensitively."""
    known = ", ".join(f"{{{placeholder}}}" for placeholder in PLACEHOLDERS)
    return CvPlaceholderError(
        f"{{{name}}}",
        f"The CV summary uses an unknown placeholder {{{name}}}. The known placeholders "
        f"are {known}; correct it or remove it from the summary.",
    )


def _empty(name: str) -> CvPlaceholderError:
    """The error for a known placeholder whose value is 0 or empty."""
    if name.startswith("security_"):
        tools = ", ".join(SECURITY_TOOLS.values())
        missing = f"no merged pull requests in a security tool ({tools})"
    else:
        missing = "no merged pull requests"
    return CvPlaceholderError(
        f"{{{name}}}",
        f"The CV summary uses {{{name}}}, but the open-source data holds {missing} yet. "
        "Refresh it in /admin/oss, or remove the placeholder from the summary.",
    )


def _values(rows: Sequence[PublicOssContribution]) -> dict[str, int | str]:
    """Every placeholder's value, counted from ``rows``."""
    repos = {row.repo_name_with_owner for row in rows}
    security = [row for row in rows if row.repo_name_with_owner in SECURITY_TOOLS]
    return {
        "merged_prs": len(rows),
        "merged_projects": len(repos),
        "security_merged_prs": len(security),
        "security_tools": ", ".join(name for repo, name in SECURITY_TOOLS.items() if repo in repos),
    }


def _number(value: int, *, capitalise: bool) -> str:
    """``value`` as the CV prints it: a word from 1 to 9, digits from 10 up."""
    if value >= 10:
        return str(value)
    word = _NUMBER_WORDS[value - 1]
    return word.capitalize() if capitalise else word


def render_placeholders(text: str, rows: Sequence[PublicOssContribution]) -> str:
    """Return ``text`` with every placeholder replaced by its value from ``rows``.

    ``{merged_prs}`` counts the rows, ``{merged_projects}`` their distinct
    repositories and ``{security_merged_prs}`` the rows in a SECURITY_TOOLS
    repository. ``{security_tools}`` joins with ", " the SECURITY_TOOLS names
    that have at least one row, in that mapping's order. A count from 1 to 9 is
    a word, capitalised where it opens the text or a sentence; a count from 10
    up is digits.

    Text without a brace comes back unchanged. Raises ``CvPlaceholderError``
    for a brace that is not part of a placeholder, as in ``{{merged_prs}}``,
    ``{ merged_prs }`` or ``{2026}``, checked first; then for an unknown name
    in braces, in any case, such as ``{Merged_prs}``; then for a placeholder
    whose value is 0 or empty. A returned text therefore holds no brace.
    """
    stray = next((m for m in _TOKEN_OR_BRACE.finditer(text) if len(m.group(0)) == 1), None)
    if stray is not None:
        raise _stray_brace(text, stray)
    names = [match.group(1) for match in _TOKEN.finditer(text)]
    if not names:
        return text
    unknown = next((name for name in names if name not in PLACEHOLDERS), None)
    if unknown is not None:
        raise _unknown(unknown)
    values = _values(rows)
    empty = next((name for name in names if not values[name]), None)
    if empty is not None:
        raise _empty(empty)

    def fill(match: re.Match[str]) -> str:
        value = values[match.group(1)]
        if isinstance(value, str):
            return value
        opens = _SENTENCE_START.search(text, 0, match.start()) is not None
        return _number(value, capitalise=opens)

    return _TOKEN.sub(fill, text)
