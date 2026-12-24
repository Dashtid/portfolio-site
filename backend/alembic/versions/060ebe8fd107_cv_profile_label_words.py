"""cv_profile: the label's leading words _OLD_WORDS become _NEW_WORDS

Data-only, on the singleton cv_profile row. A label that is _OLD_WORDS, or
_OLD_WORDS followed by _SEPARATOR and a tail, gets _NEW_WORDS in their place
and keeps its tail as it is. A label that starts any other way, such as one
rewritten in /admin/cv, is left alone; an empty table is left alone, and a
re-run changes nothing. seed_data.py carries the new words. The label is read
only by the admin-only CV export.

Downgrade puts _OLD_WORDS back, the same way, on a label that starts with
_NEW_WORDS.

Revision ID: 060ebe8fd107
Revises: dfbdcf635949
Create Date: 2026-12-24

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "060ebe8fd107"
down_revision: str | Sequence[str] | None = "dfbdcf635949"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_WORDS = "Product & Application Security Engineer"
_NEW_WORDS = "Product Security Engineer"
_SEPARATOR = " — "

_cv_profile = sa.table(
    "cv_profile",
    sa.column("id", sa.Integer()),
    sa.column("label", sa.String()),
)


def _swapped(label: str, old: str, new: str) -> str | None:
    """`label` with its leading `old` words replaced by `new`; None if it does not start so."""
    if label == old:
        return new
    if label.startswith(old + _SEPARATOR):
        return new + label[len(old) :]
    return None


def _swap_words(old: str, new: str) -> None:
    """Replace the leading words `old` with `new` on every label that starts with them."""
    bind = op.get_bind()
    rows = bind.execute(sa.select(_cv_profile.c.id, _cv_profile.c.label)).all()
    for row in rows:
        label = _swapped(row.label, old, new)
        if label is not None:
            bind.execute(_cv_profile.update().where(_cv_profile.c.id == row.id).values(label=label))


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    _swap_words(_OLD_WORDS, _NEW_WORDS)


def downgrade() -> None:
    """Put _OLD_WORDS back on a label that starts with _NEW_WORDS."""
    _swap_words(_NEW_WORDS, _OLD_WORDS)
