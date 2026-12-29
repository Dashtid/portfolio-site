"""education: give the 2026 course the logo that its school's 2024 course shows

Data-only, on one education row: the 2026 course that 77301c909189 inserts,
found by its institution and degree (_INSTITUTION, _DEGREE). That revision
leaves logo_url NULL, so the course's card on the home page has no logo, while
the 2024 course from the same school shows _LOGO, a file the site serves.

Upgrade sets logo_url to _LOGO on that row only while it is NULL, so a logo
set in /admin stays. An empty table, or one without the row, is left alone,
and a re-run changes nothing. seed_data.py gives no education row a logo.

Downgrade sets logo_url back to NULL on that row only while it holds _LOGO.
77301c909189's downgrade deletes the row only while logo_url is NULL, so
downgrading past both revisions still removes the row.

Revision ID: 8f0d34de3aac
Revises: 9919bef2d2d8
Create Date: 2026-12-29

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "8f0d34de3aac"
down_revision: str | Sequence[str] | None = "9919bef2d2d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INSTITUTION = "Företagsuniversitetet"
_DEGREE = "Management and Coordination of Information and Cyber Security (Course)"
_LOGO = "/images/foretagsuniversitet.png"

_education = sa.table(
    "education",
    sa.column("institution", sa.String()),
    sa.column("degree", sa.String()),
    sa.column("logo_url", sa.String()),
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
        _update_course().where(_education.c.logo_url.is_(None)).values(logo_url=_LOGO)
    )


def downgrade() -> None:
    """Set the course's logo_url back to NULL while it is _LOGO."""
    op.get_bind().execute(
        _update_course().where(_education.c.logo_url == _LOGO).values(logo_url=None)
    )
