"""Public read-only OSS contributions endpoint (D3-FEAT-01).

``GET /api/v1/oss/contributions`` returns merged upstream pull requests
only — the third-party-verifiable subset of the admin OSS dashboard.
Everything in-flight (open PRs, drafts, issues, watch/wait buckets) and
every person-derived field (maintainer logins) stays behind the admin
surface in ``oss.py``; this endpoint discloses nothing that isn't
already public on the upstream PR page itself.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.oss import PublicOssContribution
from app.services.oss_public import list_public_contributions

router = APIRouter()

DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("/contributions", response_model=list[PublicOssContribution])
async def get_public_contributions(session: DbSession) -> list[PublicOssContribution]:
    """Return merged upstream PRs, newest merge first.

    The select and its filter live in ``app.services.oss_public``, which the
    admin CV export also reads its summary placeholders through.
    """

    return await list_public_contributions(session)
