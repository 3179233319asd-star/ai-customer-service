from __future__ import annotations

from datetime import datetime

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_base import KnowledgeBase


class KnowledgeBaseRepository:
    """Database access boundary for knowledge base metadata."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_uuid(self, kb_uuid: str) -> KnowledgeBase | None:
        """Return a non-deleted knowledge base by public UUID."""

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.uuid == kb_uuid,
                KnowledgeBase.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, *, kb_id: int) -> KnowledgeBase | None:
        """Return a non-deleted knowledge base by internal primary key id."""

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == kb_id,
                KnowledgeBase.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_owned_by_uuid(
        self,
        *,
        user_id: int,
        kb_uuid: str,
    ) -> KnowledgeBase | None:
        """Return one non-deleted knowledge base owned by a user."""

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.uuid == kb_uuid,
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: int,
        name: str,
        description: str | None,
        collection_name: str,
    ) -> KnowledgeBase:
        """Create and persist a knowledge base."""

        kb = KnowledgeBase(
            user_id=user_id,
            name=name,
            description=description,
            collection_name=collection_name,
        )
        self.session.add(kb)
        await self.session.flush()
        await self.session.refresh(kb)
        return kb

    async def list_by_user(
        self,
        *,
        user_id: int,
        offset: int = 0,
        limit: int = 20,
    ) -> list[KnowledgeBase]:
        """Return non-deleted knowledge bases owned by a user, newest first."""

        result = await self.session.execute(
            select(KnowledgeBase)
            .where(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.deleted_at.is_(None),
            )
            .order_by(desc(KnowledgeBase.created_at))
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_user(self, *, user_id: int) -> int:
        """Return the total number of non-deleted knowledge bases for a user."""

        result = await self.session.execute(
            select(func.count())
            .select_from(KnowledgeBase)
            .where(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.deleted_at.is_(None),
            )
        )
        return result.scalar_one()

    async def update(
        self,
        kb: KnowledgeBase,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> KnowledgeBase:
        """Update a knowledge base's metadata."""

        if name is not None:
            kb.name = name
        if description is not None:
            kb.description = description
        await self.session.flush()
        await self.session.refresh(kb)
        return kb

    async def soft_delete(
        self,
        kb: KnowledgeBase,
        *,
        deleted_at: datetime,
    ) -> KnowledgeBase:
        """Mark a knowledge base deleted."""

        kb.deleted_at = deleted_at
        await self.session.flush()
        await self.session.refresh(kb)
        return kb

    async def increment_document_count(self, kb: KnowledgeBase) -> KnowledgeBase:
        """Increment the document count counter."""

        kb.document_count = (kb.document_count or 0) + 1
        await self.session.flush()
        await self.session.refresh(kb)
        return kb

    async def decrement_document_count(self, kb: KnowledgeBase) -> KnowledgeBase:
        """Decrement the document count counter (minimum 0)."""

        kb.document_count = max((kb.document_count or 1) - 1, 0)
        await self.session.flush()
        await self.session.refresh(kb)
        return kb

    async def get_default_for_user(self, *, user_id: int) -> KnowledgeBase | None:
        """Return the default knowledge base for a user."""

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.collection_name == "default",
                KnowledgeBase.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()
