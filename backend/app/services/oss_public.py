"""The merged upstream pull requests the public Open Source section lists.

``list_public_contributions`` is the select behind
``GET /api/v1/oss/contributions``. The admin CV export reads the same rows
through it to fill in the summary's placeholders, so the printed counts and
the homepage strip come from one query over ``oss_contributions``.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.oss import OssContribution
from app.schemas.oss import PublicOssContribution
from app.services.oss_queries import GITHUB_USERNAME


async def list_public_contributions(session: AsyncSession) -> list[PublicOssContribution]:
    """Return merged upstream PRs, newest merge first.

    Filter is server-side and structural: SELF-AUTHORED (the commented-*
    GraphQL searches also persist other people's merged PRs that Dashtid
    reviewed — presenting those as his contributions would be
    misattribution), kind ``pr``, state ``MERGED``, non-draft, with a
    real ``merged_at``. A row can't leak into the public list by bucket
    misclassification alone.
    """

    stmt = (
        select(OssContribution)
        .where(
            OssContribution.author_login == GITHUB_USERNAME,
            OssContribution.kind == "pr",
            OssContribution.state == "MERGED",
            OssContribution.is_draft.is_(False),
            OssContribution.merged_at.is_not(None),
        )
        .order_by(OssContribution.merged_at.desc())
    )
    result = await session.execute(stmt)
    return [PublicOssContribution.model_validate(row) for row in result.scalars().all()]
