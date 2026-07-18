from __future__ import annotations

from datetime import datetime, UTC
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_log import SystemLog


class SystemLogRepository:
    """Database access boundary for system audit logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        level: str,
        event_type: str,
        source: str,
        message: str,
        trace_id: str | None = None,
        request_id: str | None = None,
        user_id: int | None = None,
        error_code: str | None = None,
        payload: dict[str, object] | None = None,
    ) -> SystemLog:
        """Persist a single system log entry."""

        log = SystemLog(
            uuid=str(uuid4()),
            trace_id=trace_id,
            request_id=request_id,
            user_id=user_id,
            level=level,
            event_type=event_type,
            source=source,
            message=message,
            error_code=error_code,
            payload=payload,
        )
        self.session.add(log)
        await self.session.flush()
        await self.session.refresh(log)
        return log
