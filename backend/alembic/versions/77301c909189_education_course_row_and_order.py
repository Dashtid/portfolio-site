"""education: insert the 2026 course row, move the 2024 course below the certification

Data-only, on the education table, and only while the table has rows:

- _ROW, a course (is_certification false) from Företagsuniversitetet, is
  inserted at order_index 3 unless a row with its institution and degree
  exists. logo_url and certificate_number stay NULL.
- The 2024 course from the same school (_MOVED_DEGREE) moves from order_index
  _MOVED_FROM to _MOVED_TO, only while it holds _MOVED_FROM.

order_index is not unique, and the education API and the CV export order rows
by it. With the two degrees at 1 and 2 and the certification at 4, the order
becomes the two degrees, the 2026 course, the certification and the 2024
course. seed_data.py carries the same rows and order_index values.

An empty table is left alone: fresh databases are seeded by seed_data.py,
whose seed_education skips a table that already has rows. A re-run changes
nothing.

Downgrade reverses both writes, each only while the row still holds what the
upgrade wrote. It deletes the row whose columns equal _ROW and whose logo_url
and certificate_number are NULL, so a row edited in /admin stays, and moves the
2024 course from _MOVED_TO back to _MOVED_FROM, only while it holds _MOVED_TO
and no row holds _MOVED_FROM, so it never ties with a row kept there.

Revision ID: 77301c909189
Revises: 0c6c75e2c56f
Create Date: 2026-12-21

"""

from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "77301c909189"
down_revision: str | Sequence[str] | None = "0c6c75e2c56f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INSTITUTION = "Företagsuniversitetet"

# The inserted row: every column but id, logo_url and certificate_number.
_ROW: dict[str, object] = {
    "institution": _INSTITUTION,
    "degree": "Management and Coordination of Information and Cyber Security (Course)",
    "field_of_study": "Information and Cyber Security",
    "start_date": date(2026, 8, 31),
    "end_date": date(2026, 12, 18),
    "location": "Stockholm, Sweden",
    "description": (
        "Sixteen-week YH course at half pace (40 YH credits) in leading and coordinating "
        "information and cyber security, in two parts: Governance, Risk & Compliance (an "
        "information security management system built on the ISO 27000 series, NIST and CIS "
        "Controls, with classification, risk analysis, continuity and supply-chain security) "
        "and Cybersecurity (threat actors and the cyber kill chain, vulnerability handling with "
        "CVSS, from log analysis to threat hunting, and IT forensics)."
    ),
    "is_certification": False,
    "certificate_url": (
        "https://foretagsuniversitetet-yh.trueoriginal.com/"
        "utbildningsbevis-226768-datacourse-select-title-4437/?lang=en"
    ),
    "order_index": 3,
}

# The 2024 course from the same school, and the order_index it moves from and to.
_MOVED_DEGREE = "Cybersecurity Fundamentals (Course)"
_MOVED_FROM = 3
_MOVED_TO = 5

_education = sa.table(
    "education",
    sa.column("id", sa.Integer()),
    sa.column("institution", sa.String()),
    sa.column("degree", sa.String()),
    sa.column("field_of_study", sa.String()),
    sa.column("start_date", sa.Date()),
    sa.column("end_date", sa.Date()),
    sa.column("location", sa.String()),
    sa.column("description", sa.Text()),
    sa.column("logo_url", sa.String()),
    sa.column("is_certification", sa.Boolean()),
    sa.column("certificate_number", sa.String()),
    sa.column("certificate_url", sa.String()),
    sa.column("order_index", sa.Integer()),
)


def _move_2024_course(bind: sa.engine.Connection, old: int, new: int) -> None:
    """Set the 2024 course's order_index to `new` while it holds `old`."""
    bind.execute(
        _education.update()
        .where(_education.c.institution == _INSTITUTION)
        .where(_education.c.degree == _MOVED_DEGREE)
        .where(_education.c.order_index == old)
        .values(order_index=new)
    )


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    bind = op.get_bind()

    if not bind.execute(sa.select(sa.func.count()).select_from(_education)).scalar_one():
        return

    present = bind.execute(
        sa.select(sa.func.count())
        .select_from(_education)
        .where(_education.c.institution == _ROW["institution"])
        .where(_education.c.degree == _ROW["degree"])
    ).scalar_one()
    if not present:
        bind.execute(_education.insert().values(**_ROW))

    _move_2024_course(bind, _MOVED_FROM, _MOVED_TO)


def downgrade() -> None:
    """Delete the row while it is as inserted; move the 2024 course from 5 back to a free 3."""
    bind = op.get_bind()

    bind.execute(
        _education.delete()
        .where(*(_education.c[column] == value for column, value in _ROW.items()))
        .where(_education.c.logo_url.is_(None))
        .where(_education.c.certificate_number.is_(None))
    )

    # A row at 3, such as one the delete kept, would tie with the 2024 course,
    # and the CV export orders by order_index alone.
    taken = bind.execute(
        sa.select(sa.func.count())
        .select_from(_education)
        .where(_education.c.order_index == _MOVED_FROM)
    ).scalar_one()
    if not taken:
        _move_2024_course(bind, _MOVED_TO, _MOVED_FROM)
