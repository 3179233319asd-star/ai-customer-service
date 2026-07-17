from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select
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
