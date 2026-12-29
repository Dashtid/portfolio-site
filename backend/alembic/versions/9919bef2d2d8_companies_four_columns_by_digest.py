"""companies: four text columns replaced on the row that holds the digested values

Data-only. _TEXTS names four columns, and for each the SHA-256 digest of the
value it replaces and the new value. The values behind the digests are not
held in this file. A text is digested as it stands; a JSON list as its compact
JSON dump.

Every companies row is checked, each column on its own: a value whose digest is
the listed one becomes the new value, and any other value is left alone, so an
edit made since stays. A row is written only when a column changes, and that
write also sets updated_at, which the sitemap's lastmod reads. An empty table
is left alone, and a re-run changes nothing. seed_data.py seeds description
only, with the same new text.

Downgrade is a deliberate no-op: the previous values are not held in this file.

Revision ID: 9919bef2d2d8
Revises: af4663c33414
Create Date: 2026-12-29

"""

import hashlib
import json
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision: str = "9919bef2d2d8"
down_revision: str | Sequence[str] | None = "af4663c33414"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# column -> (digest of the value it replaces, new value)
_TEXTS: dict[str, tuple[str, Any]] = {
    "description": (
        "74d110f3d93da99300e9fa1042e2d82b357502d28705e5e64683a9bf26df1dc6",
        "Product security for regulated medical software: threat modeling, security "
        "requirements, SBOM-based vulnerability monitoring, dynamic security testing, IEC "
        "81001-5-1 secure-lifecycle work and FDA premarket security documentation.",
    ),
    "detailed_description": (
        "11986c0204bfe2c5c3a69c6e300e9f86c3a7d62ad89f9fad4c562dc9a6cc5032",
        "**Hermes Medical Solutions** is a healthcare technology company that develops software "
        "solutions for nuclear medicine, supporting medical professionals with diagnostic "
        "imaging and treatment planning tools.\n\n"
        "My job is **product security** for regulated medical software.\n\n"
        "**Threat Modeling:** I build and present the threat model of every product with "
        "engineers, product management and QA. I turn the results into security requirements, "
        "and work with the engineers to get them built into the product.\n\n"
        "**Security Tooling:** I built the vulnerability monitoring on Grype. It runs across the "
        "SBOMs I generate with Syft, with known-exploited (KEV) matching, and I do the triage. I "
        "also defined the product's static-analysis (SAST) ruleset, with every enabled rule "
        "traced to a threat in the threat model, and introduced black-box dynamic security "
        "testing into product verification.\n\n"
        "**Standards and Documentation:** I write the cybersecurity documentation that goes into "
        "FDA premarket submissions, run gap analyses against IEC 81001-5-1 and work on the "
        "secure development improvements that come out of them. I also contribute to NIS 2 "
        "compliance work across the organization.",
    ),
    "responsibilities": (
        "f08d934ce61c251a0c18bdbdcb283c0bdd697e0b88bde50f354872f346310b10",
        [
            "Build and present every product's threat model and turn it into security requirements",
            "Generate SBOMs with Syft, and run vulnerability monitoring and triage with Grype",
            "Maintain the black-box dynamic security testing in product verification",
            "Run gap analyses against IEC 81001-5-1 and work on the improvements that come out "
            "of them",
            "Write the cybersecurity documentation for FDA premarket submissions",
        ],
    ),
    "outcomes": (
        "55ab23787251baa628407585a5928d651622bc939b59417c75d3b7e81c46c3b5",
        [
            "Built vulnerability monitoring on Grype that runs across multiple SBOMs, with "
            "known-exploited (KEV) matching",
            "Defined the product's static-analysis (SAST) ruleset, with every enabled rule "
            "traced to a threat in the threat model",
            "Introduced black-box dynamic security testing into product verification",
            "Got security requirements built into the product, working with system engineers and "
            "developers",
            "Ran gap analyses against IEC 81001-5-1 and worked on the secure development "
            "improvements that came out of them",
        ],
    ),
}

_companies = sa.table(
    "companies",
    sa.column("id", sa.String()),
    sa.column("description", sa.Text()),
    sa.column("detailed_description", sa.Text()),
    sa.column("responsibilities", sa.JSON()),
    sa.column("outcomes", sa.JSON()),
    sa.column("updated_at", sa.DateTime(timezone=True)),
)


def _digest(value: Any) -> str | None:
    """Hex SHA-256 of a text, or of a list's compact JSON dump; None for anything else."""
    if isinstance(value, list):
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if not isinstance(value, str):
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def upgrade() -> None:
    """Upgrade schema (data-only)."""
    bind = op.get_bind()
    columns = [_companies.c[name] for name in _TEXTS]
    for row in bind.execute(sa.select(_companies.c.id, *columns)).mappings().all():
        changed = {
            name: new for name, (digest, new) in _TEXTS.items() if _digest(row[name]) == digest
        }
        if changed:
            bind.execute(
                _companies.update()
                .where(_companies.c.id == row["id"])
                .values(**changed, updated_at=sa.func.now())
            )


def downgrade() -> None:
    """Deliberate no-op: the previous values are not held in this file."""
