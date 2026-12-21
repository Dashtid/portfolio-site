"""education: shorten the 2026 course's description from six printed lines to three

Data-only, on one education row: the 2026 course that 77301c909189 inserts,
found by its institution and degree (_INSTITUTION, _DEGREE). Its description,
_OLD, runs six lines on the admin CV export, and the course's entry is what
filled the export's second A4 page. _NEW runs three, and every fact in it is
in _OLD: the length, pace and credits, the two parts, and topics of each.

Upgrade sets description to _NEW on that row only while it holds _OLD, so a
description edited in /admin stays. An empty table, or one without the row,
is left alone, and a re-run changes nothing. seed_data.py and HomeView's
static education fallback carry _NEW. The same row feeds the public home
page's education card, so the site shows _NEW there too.

Downgrade sets description back to _OLD on that row only while it holds
_NEW. 77301c909189's downgrade deletes the row only while it is as inserted,
description included, so downgrading past this revision, 6672340fd89e and
77301c909189 still removes the row.

Revision ID: dfbdcf635949
Revises: 6672340fd89e
Create Date: 2026-12-22

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "dfbdcf635949"
down_revision: str | Sequence[str] | None = "6672340fd89e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INSTITUTION = "Företagsuniversitetet"
_DEGREE = "Management and Coordination of Information and Cyber Security (Course)"
# The description 77301c909189 inserts with the row.
_OLD = (
    "Sixteen-week YH course at half pace (40 YH credits) in leading and coordinating "
    "information and cyber security, in two parts: Governance, Risk & Compliance (an "
    "information security management system built on the ISO 27000 series, NIST and CIS "
    "Controls, with classification, risk analysis, continuity and supply-chain security) "
    "and Cybersecurity (threat actors and the cyber kill chain, vulnerability handling with "
    "CVSS, from log analysis to threat hunting, and IT forensics)."
)
_NEW = (
    "Sixteen-week YH course at half pace (40 YH credits) in two parts: Governance, Risk & "
    "Compliance (ISO 27000 series, NIST and CIS Controls, risk analysis, supply-chain "
    "security) and Cybersecurity (cyber kill chain, CVSS, threat hunting, IT forensics)."
)

_education = sa.table(
    "education",
    sa.column("institution", sa.String()),
    sa.column("degree", sa.String()),
    sa.column("description", sa.Text()),
)


def _set_description(old: str, new: str) -> None:
    """Set the course's description to `new` while it holds `old`."""
    op.get_bind().execute(
        _education.update()
        .where(_education.c.institution == _INSTITUTION)
        .where(_education.c.degree == _DEGREE)
        .where(_education.c.description == old)
        .values(description=new)
    )


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    _set_description(_OLD, _NEW)


def downgrade() -> None:
    """Put _OLD back on the course while its description is _NEW."""
    _set_description(_NEW, _OLD)
