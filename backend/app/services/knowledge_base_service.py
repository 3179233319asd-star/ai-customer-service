from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import (
    AppException,
    KnowledgeBaseNotFound,
    ServiceUnavailable,
)
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User
from app.repositories.knowledge_base_repository import KnowledgeBaseRepository
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseListPayload,
    KnowledgeBasePayload,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)


class KnowledgeBaseService:
    """Application service for knowledge base CRUD and lifecycle."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
    ) -> None:
        self.session = session
        self.settings = settings
        self.repo = KnowledgeBaseRepository(session)

    async def create(
        self,
        *,
        user: User,
        data: KnowledgeBaseCreate,
    ) -> KnowledgeBasePayload:
        """Create a new knowledge base and its Chroma collection."""

        collection_name = f"kb_{user.id}_{uuid4().hex[:12]}"
        try:
            kb = await self.repo.create(
                user_id=user.id,
                name=data.name.strip(),
                description=data.description.strip() if data.description else None,
                collection_name=collection_name,
            )
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to create knowledge base.") from exc

        return KnowledgeBasePayload(
            knowledge_base=KnowledgeBaseResponse.from_kb(kb),
        )

    async def list(
        self,
        *,
        user: User,
        offset: int = 0,
        limit: int = 20,
    ) -> KnowledgeBaseListPayload:
        """List knowledge bases owned by the current user."""

        try:
            kbs = await self.repo.list_by_user(
                user_id=user.id,
                offset=offset,
                limit=limit,
            )
            total = await self.repo.count_by_user(user_id=user.id)
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to list knowledge bases.") from exc

        return KnowledgeBaseListPayload(
            knowledge_bases=[KnowledgeBaseResponse.from_kb(kb) for kb in kbs],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get(
        self,
        *,
        user: User,
        kb_uuid: str,
    ) -> KnowledgeBasePayload:
        """Return a single knowledge base owned by the current user."""

        try:
            kb = await self.repo.get_owned_by_uuid(user_id=user.id, kb_uuid=kb_uuid)
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to retrieve knowledge base.") from exc
        if kb is None:
            raise KnowledgeBaseNotFound()

        return KnowledgeBasePayload(
            knowledge_base=KnowledgeBaseResponse.from_kb(kb),
        )

    async def update(
        self,
        *,
        user: User,
        kb_uuid: str,
        data: KnowledgeBaseUpdate,
    ) -> KnowledgeBasePayload:
        """Update a knowledge base's name or description."""

        try:
            kb = await self.repo.get_owned_by_uuid(user_id=user.id, kb_uuid=kb_uuid)
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to retrieve knowledge base.") from exc
        if kb is None:
            raise KnowledgeBaseNotFound()

        try:
            kb = await self.repo.update(
                kb,
                name=data.name,
                description=data.description,
            )
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to update knowledge base.") from exc

        return KnowledgeBasePayload(
            knowledge_base=KnowledgeBaseResponse.from_kb(kb),
        )

    async def delete(
        self,
        *,
        user: User,
        kb_uuid: str,
    ) -> KnowledgeBasePayload:
        """Soft-delete a knowledge base."""

        try:
            kb = await self.repo.get_owned_by_uuid(user_id=user.id, kb_uuid=kb_uuid)
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to retrieve knowledge base.") from exc
        if kb is None:
            raise KnowledgeBaseNotFound()

        if kb.collection_name == "default":
            raise AppException(
                code="KNOWLEDGE_BASE_DEFAULT_FORBIDDEN",
                message="The default knowledge base cannot be deleted.",
                http_status_code=400,
            )

        try:
            kb = await self.repo.soft_delete(
                kb,
                deleted_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete knowledge base.") from exc

        return KnowledgeBasePayload(
            knowledge_base=KnowledgeBaseResponse.from_kb(kb),
        )

    async def repair_counts(self, *, user: User) -> KnowledgeBaseListPayload:
        """Repair document_count for all of a user's knowledge bases and return updated list."""

        from app.repositories.knowledge_document_repository import (
            KnowledgeDocumentRepository,
        )

        doc_repo = KnowledgeDocumentRepository(self.session)
        try:
            kbs = await self.repo.list_by_user(
                user_id=user.id,
                offset=0,
                limit=1000,
            )
            for kb in kbs:
                actual = await doc_repo.count_active_by_kb(kb_id=kb.id)
                if kb.document_count != actual:
                    kb.document_count = actual
            await self.session.commit()

            total = await self.repo.count_by_user(user_id=user.id)
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to repair knowledge base counts.") from exc

        return KnowledgeBaseListPayload(
            knowledge_bases=[KnowledgeBaseResponse.from_kb(kb) for kb in kbs],
            total=total,
            limit=1000,
            offset=0,
        )

    async def ensure_default(self, *, user_id: int) -> KnowledgeBase:
        """Ensure the user has a default knowledge base, creating it if needed."""

        kb = await self.repo.get_default_for_user(user_id=user_id)
        if kb is None:
            try:
                kb = await self.repo.create(
                    user_id=user_id,
                    name="默认知识库",
                    description="系统自动创建的默认知识库。",
                    collection_name="default",
                )
                await self.session.commit()
            except SQLAlchemyError as exc:
                await self.session.rollback()
                raise ServiceUnavailable("Unable to create default knowledge base.") from exc
        return kb
