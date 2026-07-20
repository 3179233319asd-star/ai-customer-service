from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.daily_usage import DailyUsage


class DailyUsageRepository:
    """Database access boundary for daily usage counters."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_user_and_date(
        self,
        *,
        user_id: int,
        usage_date: date,
    ) -> DailyUsage | None:
        """Return usage counters for a user on a specific date."""

        result = await self.session.execute(
            select(DailyUsage).where(
                DailyUsage.user_id == user_id,
                DailyUsage.usage_date == usage_date,
            )
        )
        return result.scalar_one_or_none()

    async def get_today_for_user(self, *, user_id: int) -> DailyUsage | None:
        """Return today's usage counters for a user."""

        return await self.get_by_user_and_date(
            user_id=user_id,
            usage_date=datetime.now(UTC).date(),
        )

    async def get_or_create(
        self,
        *,
        user_id: int,
        usage_date: date,
    ) -> DailyUsage:
        """Return a usage row, creating it when absent."""

        usage = await self.get_by_user_and_date(user_id=user_id, usage_date=usage_date)
        if usage is not None:
            return usage
        usage = DailyUsage(user_id=user_id, usage_date=usage_date)
        self.session.add(usage)
        await self.session.flush()
        await self.session.refresh(usage)
        return usage

    async def increment_chat_success(
        self,
        *,
        user_id: int,
        prompt_tokens: int,
        completion_tokens: int,
        retrieval_count: int = 1,
    ) -> DailyUsage:
        """Increment counters for one successful assistant chat turn."""

        usage = await self.get_or_create(
            user_id=user_id,
            usage_date=datetime.now(UTC).date(),
        )
        usage.message_count += 1
        usage.assistant_message_count += 1
        usage.retrieval_count += retrieval_count
        usage.prompt_tokens += prompt_tokens
        usage.completion_tokens += completion_tokens
        usage.llm_request_count += 1
        await self.session.flush()
        await self.session.refresh(usage)
        return usage

    async def increment_upload(
        self,
        *,
        user_id: int,
        embedding_tokens: int = 0,
    ) -> DailyUsage:
        """Increment upload count and embedding token usage."""

        usage = await self.get_or_create(
            user_id=user_id,
            usage_date=datetime.now(UTC).date(),
        )
        usage.upload_count += 1
        usage.embedding_tokens += embedding_tokens
        await self.session.flush()
        await self.session.refresh(usage)
        return usage

    async def increment_llm_error(self, *, user_id: int) -> DailyUsage:
        """Increment the daily LLM error counter."""

        usage = await self.get_or_create(
            user_id=user_id,
            usage_date=datetime.now(UTC).date(),
        )
        usage.llm_error_count += 1
        await self.session.flush()
        await self.session.refresh(usage)
        return usage

    async def aggregate_usage(
        self,
        *,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> dict[str, object]:
        """Return aggregate usage metrics across all users in a date range."""

        filters = []
        if from_date is not None:
            filters.append(DailyUsage.usage_date >= from_date)
        if to_date is not None:
            filters.append(DailyUsage.usage_date <= to_date)

        result = await self.session.execute(
            select(
                func.count(func.distinct(DailyUsage.user_id)),
                func.sum(DailyUsage.message_count),
                func.sum(DailyUsage.assistant_message_count),
                func.sum(DailyUsage.upload_count),
                func.sum(DailyUsage.retrieval_count),
                func.sum(DailyUsage.prompt_tokens),
                func.sum(DailyUsage.completion_tokens),
                func.sum(DailyUsage.embedding_tokens),
                func.sum(DailyUsage.llm_request_count),
                func.sum(DailyUsage.llm_error_count),
            ).where(*filters)
        )
        row = result.one()
        return {
            "unique_users": int(row[0] or 0),
            "message_count": int(row[1] or 0),
            "assistant_message_count": int(row[2] or 0),
            "upload_count": int(row[3] or 0),
            "retrieval_count": int(row[4] or 0),
            "prompt_tokens": int(row[5] or 0),
            "completion_tokens": int(row[6] or 0),
            "embedding_tokens": int(row[7] or 0),
            "llm_request_count": int(row[8] or 0),
            "llm_error_count": int(row[9] or 0),
        }

    async def get_daily_breakdown(
        self,
        *,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[dict[str, object]]:
        """Return usage grouped by date for chart rendering."""

        filters = []
        if from_date is not None:
            filters.append(DailyUsage.usage_date >= from_date)
        if to_date is not None:
            filters.append(DailyUsage.usage_date <= to_date)

        result = await self.session.execute(
            select(
                DailyUsage.usage_date,
                func.sum(DailyUsage.message_count),
                func.sum(DailyUsage.assistant_message_count),
                func.sum(DailyUsage.llm_request_count),
                func.sum(DailyUsage.llm_error_count),
                func.count(func.distinct(DailyUsage.user_id)),
            )
            .where(*filters)
            .group_by(DailyUsage.usage_date)
            .order_by(DailyUsage.usage_date.asc())
        )
        return [
            {
                "usage_date": str(row[0]),
                "message_count": int(row[1] or 0),
                "assistant_message_count": int(row[2] or 0),
                "llm_request_count": int(row[3] or 0),
                "llm_error_count": int(row[4] or 0),
                "unique_users": int(row[5] or 0),
            }
            for row in result.all()
        ]
