from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.base import EmbeddingError
from app.ai.llm.base import LLMClient, LLMError
from app.ai.llm.factory import build_llm_client
from app.ai.prompts.prompt_builder import (
    ConversationTurn,
    PromptBuilder,
    RetrievedContext,
)
from app.ai.retrieval.retriever import KnowledgeRetriever, RetrievalResult
from app.ai.vector_store.base import VectorStoreError
from app.core.config import Settings
from app.core.exceptions import ServiceUnavailable, SessionNotFound
from app.models.message import Message
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository


@dataclass(frozen=True)
class RagAnswerResult:
    """Non-streaming RAG answer data for future persistence and API layers."""

    answer: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str | None
    citations: list[dict[str, object]]
    retrieval_snapshot: dict[str, object]


@dataclass(frozen=True)
class RagStreamStart:
    """Initial streaming RAG metadata before assistant tokens."""

    model_name: str
    citations: list[dict[str, object]]
    retrieval_snapshot: dict[str, object]


@dataclass(frozen=True)
class RagStreamDelta:
    """One assistant content delta."""

    content: str


@dataclass(frozen=True)
class RagStreamEnd:
    """Final streaming RAG metadata after assistant tokens."""

    model_name: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str | None
    citations: list[dict[str, object]]
    retrieval_snapshot: dict[str, object]


RagStreamEvent = RagStreamStart | RagStreamDelta | RagStreamEnd


class RagAnswerService:
    """Coordinate retrieval, prompt construction, and one LLM answer."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        retriever: KnowledgeRetriever | None = None,
        llm_client: LLMClient | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.sessions = SessionRepository(session)
        self.messages = MessageRepository(session)
        self.retriever = retriever or KnowledgeRetriever(
            session=session,
            settings=settings,
        )
        self.llm_client = llm_client or build_llm_client(settings)
        self.prompt_builder = prompt_builder or PromptBuilder(settings=settings)

    async def answer_question(
        self,
        *,
        user: User,
        session_uuid: str,
        question: str,
    ) -> RagAnswerResult:
        """Return a non-streaming RAG answer for an owned session."""

        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user.id,
                session_uuid=session_uuid,
            )
            if conversation is None:
                raise SessionNotFound()

            history_messages = await self.sessions.list_recent_messages(
                session_id=conversation.id,
                limit=max(self.settings.rag_history_turns * 2, self.settings.rag_history_turns),
            )
            return await self.generate_answer(
                user=user,
                question=question,
                history_messages=history_messages,
            )
        except SessionNotFound:
            raise
        except (SQLAlchemyError, EmbeddingError, VectorStoreError, LLMError) as exc:
            raise ServiceUnavailable("Unable to generate RAG answer.") from exc

    async def generate_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> RagAnswerResult:
        """Generate one RAG answer from already loaded conversation history."""

        try:
            retrieval_result = await self.retriever.retrieve(
                user=user,
                question=question,
            )
            prompt = self.prompt_builder.build(
                user_input=question,
                retrieved_context=self._context_from_retrieval(retrieval_result),
                conversation_history=self._history_from_messages(history_messages),
            )
            llm_response = await self.llm_client.complete(
                messages=prompt.to_chat_messages(),
                model=self.settings.llm_model,
                max_tokens=self.settings.llm_max_tokens,
                temperature=self.settings.llm_temperature,
            )
        except (SQLAlchemyError, EmbeddingError, VectorStoreError, LLMError) as exc:
            raise ServiceUnavailable("Unable to generate RAG answer.") from exc

        return RagAnswerResult(
            answer=llm_response.content,
            model_name=llm_response.model,
            prompt_tokens=llm_response.usage.prompt_tokens,
            completion_tokens=llm_response.usage.completion_tokens,
            finish_reason=llm_response.finish_reason,
            citations=self._citations_from_retrieval(retrieval_result),
            retrieval_snapshot=asdict(retrieval_result.snapshot),
        )

    async def stream_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> AsyncIterator[RagStreamEvent]:
        """Stream one RAG answer from already loaded conversation history."""

        try:
            retrieval_result = await self.retriever.retrieve(
                user=user,
                question=question,
            )
            citations = self._citations_from_retrieval(retrieval_result)
            retrieval_snapshot = asdict(retrieval_result.snapshot)
            prompt = self.prompt_builder.build(
                user_input=question,
                retrieved_context=self._context_from_retrieval(retrieval_result),
                conversation_history=self._history_from_messages(history_messages),
            )
            yield RagStreamStart(
                model_name=self.settings.llm_model,
                citations=citations,
                retrieval_snapshot=retrieval_snapshot,
            )

            final_model = self.settings.llm_model
            final_usage = None
            final_finish_reason = None
            async for chunk in self.llm_client.stream(
                messages=prompt.to_chat_messages(),
                model=self.settings.llm_model,
                max_tokens=self.settings.llm_max_tokens,
                temperature=self.settings.llm_temperature,
            ):
                if chunk.model:
                    final_model = chunk.model
                if chunk.usage is not None:
                    final_usage = chunk.usage
                if chunk.finish_reason is not None:
                    final_finish_reason = chunk.finish_reason
                if chunk.content:
                    yield RagStreamDelta(content=chunk.content)
        except (SQLAlchemyError, EmbeddingError, VectorStoreError, LLMError) as exc:
            raise ServiceUnavailable("Unable to stream RAG answer.") from exc

        yield RagStreamEnd(
            model_name=final_model,
            prompt_tokens=final_usage.prompt_tokens if final_usage is not None else 0,
            completion_tokens=(
                final_usage.completion_tokens if final_usage is not None else 0
            ),
            finish_reason=final_finish_reason,
            citations=citations,
            retrieval_snapshot=retrieval_snapshot,
        )

    def _history_from_messages(
        self,
        messages: list[Message],
    ) -> list[ConversationTurn]:
        """Convert persisted messages to prompt conversation turns."""

        return [
            ConversationTurn(role=message.role, content=message.content)
            for message in messages
            if message.role in {"user", "assistant"}
        ]

    def _context_from_retrieval(
        self,
        retrieval_result: RetrievalResult,
    ) -> list[RetrievedContext]:
        """Convert retrieval items to prompt context items."""

        return [
            RetrievedContext(
                citation_id=f"C{item.rank}",
                content=item.content,
                source=item.citation.original_filename,
                score=item.score,
            )
            for item in retrieval_result.items
        ]

    def _citations_from_retrieval(
        self,
        retrieval_result: RetrievalResult,
    ) -> list[dict[str, object]]:
        """Convert retrieval items to JSON-safe citation dictionaries."""

        citations: list[dict[str, object]] = []
        for item in retrieval_result.items:
            citation = asdict(item.citation)
            citation["citation_id"] = f"C{item.rank}"
            citation["rank"] = item.rank
            citation["score"] = item.score
            citations.append(citation)
        return citations
