"""companies: one outcome and one paragraph replaced, one responsibility removed, by digest

Data-only. Three texts are found by the SHA-256 digest of their exact current
value, so the values themselves are not held in this file:

- an outcomes element whose digest is _OUTCOME_SHA256 becomes _OUTCOME_NEW;
- a detailed_description paragraph (paragraphs are separated by a blank line)
  whose digest is _PARAGRAPH_SHA256 becomes _PARAGRAPH_NEW;
- a responsibilities element whose digest is _RESPONSIBILITY_SHA256 is removed.

Every companies row is checked. A row is written only when one of the three
applies, and that write also sets updated_at, which the sitemap's lastmod
reads. A text edited since no longer has its digest and is left alone; an
empty table is left alone, and a re-run changes nothing. seed_data.py seeds
none of these three columns, so it carries nothing here.

Downgrade is a deliberate no-op: the previous texts are not held in this file.

Revision ID: af4663c33414
Revises: 060ebe8fd107
Create Date: 2026-12-24

"""

import hashlib
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "af4663c33414"
down_revision: str | Sequence[str] | None = "060ebe8fd107"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OUTCOME_SHA256 = "6c60d6516f420580647ec0863eb4674f4f355cff0c2a818aa8e3fe091a89327f"
_OUTCOME_NEW = "Established robustness testing"

_PARAGRAPH_SHA256 = "6bc5afd47312df22dd72c446cc59a6626fb5cbb663e4c1896062131b26e5305a"
_PARAGRAPH_NEW = (
    "**Security Tooling:** I run artifact-level SBOM generation and vulnerability triage "
    "with Grype on demand, and maintain robustness testing."
)
_PARAGRAPH_BREAK = "\n\n"

_RESPONSIBILITY_SHA256 = "791aad74401e8236659a99f64a983fb4525b9aa2135c3d50ba6d32c3bba7f96b"

_companies = sa.table(
    "companies",
    sa.column("id", sa.String()),
    sa.column("detailed_description", sa.Text()),
    sa.column("responsibilities", sa.JSON()),
    sa.column("outcomes", sa.JSON()),
    sa.column("updated_at", sa.DateTime(timezone=True)),
)


def _digest(text: str) -> str:
    """Hex SHA-256 of `text` encoded as UTF-8."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _matches(item: Any, digest: str) -> bool:
    """True when `item` is a string whose digest is `digest`."""
    return isinstance(item, str) and _digest(item) == digest


def _cut(detailed_description: Any, responsibilities: Any, outcomes: Any) -> tuple[Any, Any, Any]:
    """The three values with the matched texts replaced or removed; the rest as given."""
    if isinstance(detailed_description, str):
        detailed_description = _PARAGRAPH_BREAK.join(
            _PARAGRAPH_NEW if _matches(paragraph, _PARAGRAPH_SHA256) else paragraph
            for paragraph in detailed_description.split(_PARAGRAPH_BREAK)
        )
    if isinstance(responsibilities, list):
        responsibilities = [
            item for item in responsibilities if not _matches(item, _RESPONSIBILITY_SHA256)
        ]
    if isinstance(outcomes, list):
        outcomes = [_OUTCOME_NEW if _matches(item, _OUTCOME_SHA256) else item for item in outcomes]
    return detailed_description, responsibilities, outcomes


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(
            _companies.c.id,
            _companies.c.detailed_description,
            _companies.c.responsibilities,
            _companies.c.outcomes,
        )
    ).all()
    for row in rows:
        current = (row.detailed_description, row.responsibilities, row.outcomes)
        description, responsibilities, outcomes = _cut(*current)
        if (description, responsibilities, outcomes) != current:
            bind.execute(
                _companies.update()
                .where(_companies.c.id == row.id)
                .values(
                    detailed_description=description,
                    responsibilities=responsibilities,
                    outcomes=outcomes,
                    updated_at=sa.func.now(),
                )
            )


def downgrade() -> None:
    """Deliberate no-op: the previous texts are not held in this file."""
