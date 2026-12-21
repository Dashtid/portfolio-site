"""education: clear the 2026 course's field_of_study, which repeats its degree

Data-only, on one education row: the 2026 course that 77301c909189 inserts,
found by its institution and degree (_INSTITUTION, _DEGREE). Its
field_of_study, _FIELD, repeats part of the degree, and the CV document
titles an education entry "field_of_study | degree", so this entry named the
subject twice. With the field NULL the CV titles the entry with the degree
alone, and the home page shows no field line under it.

Upgrade sets field_of_study to NULL on that row only while it holds _FIELD,
so a field edited in /admin stays. An empty table, or one without the row,
is left alone, and a re-run changes nothing. seed_data.py carries the row
without a field of study.

Downgrade sets field_of_study back to _FIELD on that row only while it is
NULL. 77301c909189's downgrade deletes the row only while it is as inserted,
field_of_study included, so downgrading past both revisions still removes
the row.

Revision ID: 6672340fd89e
Revises: 77301c909189
Create Date: 2026-12-21

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "6672340fd89e"
down_revision: str | Sequence[str] | None = "77301c909189"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INSTITUTION = "Företagsuniversitetet"
_DEGREE = "Management and Coordination of Information and Cyber Security (Course)"
# The field_of_study 77301c909189 inserts with the row.
_FIELD = "Information and Cyber Security"

_education = sa.table(
    "education",
    sa.column("institution", sa.String()),
    sa.column("degree", sa.String()),
    sa.column("field_of_study", sa.String()),
)


def _update_course() -> sa.Update:
    """An UPDATE of the row with the course's institution and degree."""
    return (
        _education.update()
        .where(_education.c.institution == _INSTITUTION)
        .where(_education.c.degree == _DEGREE)
    )


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    op.get_bind().execute(
        _update_course().where(_education.c.field_of_study == _FIELD).values(field_of_study=None)
    )


def downgrade() -> None:
    """Put _FIELD back on the course while its field_of_study is NULL."""
    op.get_bind().execute(
        _update_course().where(_education.c.field_of_study.is_(None)).values(field_of_study=_FIELD)
    )
