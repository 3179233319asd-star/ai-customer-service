from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.base import EmbeddingError
from app.ai.intent.classifier import IntentClassifier, IntentResult
from app.ai.llm.base import LLMClient, LLMError
from app.ai.llm.factory import build_llm_client
from app.ai.prompts.intent_prompts import (
    FOLLOW_UP_SYSTEM_PROMPT,
    FOLLOW_UP_USER_TEMPLATE,
)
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
    intent: dict[str, object]
    suggestions: list[str]


@dataclass(frozen=True)
class RagStreamStart:
    """Initial streaming RAG metadata before assistant tokens."""

    model_name: str
    citations: list[dict[str, object]]
    retrieval_snapshot: dict[str, object]
    intent: dict[str, object]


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
    intent: dict[str, object]
    suggestions: list[str]


RagStreamEvent = RagStreamStart | RagStreamDelta | RagStreamEnd


def _intent_to_dict(intent_result: IntentResult) -> dict[str, object]:
    """Serialise an IntentResult to a JSON-safe dict."""
    return {
        "intent": intent_result.intent,
        "confidence": intent_result.confidence,
        "skipped_retrieval": intent_result.should_skip_retrieval,
    }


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
        intent_classifier: IntentClassifier | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.sessions = SessionRepository(session)
        self.messages = MessageRepository(session)
        self.retriever = retriever or KnowledgeRetriever(
            session=session,
            settings=settings,
        )
        _llm = llm_client or build_llm_client(settings)
        self.llm_client = _llm
        self.prompt_builder = prompt_builder or PromptBuilder(settings=settings)
        self.intent_classifier = intent_classifier or IntentClassifier(
            llm_client=_llm,
            model=settings.llm_model,
        )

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
            intent_result = await self.intent_classifier.classify(question=question)

            if intent_result.should_skip_retrieval:
                retrieval_result = RetrievalResult(
                    items=[],
                    snapshot=self._empty_snapshot(question),
                )
            else:
                retrieval_result = await self.retriever.retrieve(
                    user=user,
                    question=question,
                )

            prompt = self.prompt_builder.build(
                user_input=question,
                retrieved_context=self._context_from_retrieval(retrieval_result),
                conversation_history=self._history_from_messages(history_messages),
                business_prompt=self._build_business_prompt(intent_result),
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
            intent=_intent_to_dict(intent_result),
            suggestions=await self._generate_suggestions(
                history_messages=history_messages,
                answer=llm_response.content,
            ),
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
            intent_result = await self.intent_classifier.classify(question=question)

            if intent_result.should_skip_retrieval:
                retrieval_result = RetrievalResult(
                    items=[],
                    snapshot=self._empty_snapshot(question),
                )
            else:
                retrieval_result = await self.retriever.retrieve(
                    user=user,
                    question=question,
                )

            citations = self._citations_from_retrieval(retrieval_result)
            retrieval_snapshot = asdict(retrieval_result.snapshot)
            intent_dict = _intent_to_dict(intent_result)
            prompt = self.prompt_builder.build(
                user_input=question,
                retrieved_context=self._context_from_retrieval(retrieval_result),
                conversation_history=self._history_from_messages(history_messages),
                business_prompt=self._build_business_prompt(intent_result),
            )
            yield RagStreamStart(
                model_name=self.settings.llm_model,
                citations=citations,
                retrieval_snapshot=retrieval_snapshot,
                intent=intent_dict,
            )

            final_model = self.settings.llm_model
            final_usage = None
            final_finish_reason = None
            answer_parts: list[str] = []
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
                    answer_parts.append(chunk.content)
                    yield RagStreamDelta(content=chunk.content)
        except (SQLAlchemyError, EmbeddingError, VectorStoreError, LLMError) as exc:
            raise ServiceUnavailable("Unable to stream RAG answer.") from exc

        full_answer = "".join(answer_parts)
        suggestions = await self._generate_suggestions(
            history_messages=history_messages,
            answer=full_answer,
        )
        yield RagStreamEnd(
            model_name=final_model,
            prompt_tokens=final_usage.prompt_tokens if final_usage is not None else 0,
            completion_tokens=(
                final_usage.completion_tokens if final_usage is not None else 0
            ),
            finish_reason=final_finish_reason,
            citations=citations,
            retrieval_snapshot=retrieval_snapshot,
            intent=intent_dict,
            suggestions=suggestions,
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

    def _build_business_prompt(self, intent_result: IntentResult) -> str | None:
        """Build the business prompt, optionally including intent guidance."""

        addition = intent_result.business_prompt_addition
        if addition is None:
            return None
        return addition + "\n\n" + PromptBuilder.DEFAULT_BUSINESS_PROMPT

    def _empty_snapshot(self, question: str) -> "RetrievalSnapshot":
        """Build a snapshot for cases where retrieval is skipped."""
        from app.ai.retrieval.retriever import RetrievalSnapshot

        return RetrievalSnapshot(
            query=question,
            top_k=self.settings.rag_top_k,
            similarity_threshold=self.settings.rag_similarity_threshold,
            candidates_considered=0,
            returned_count=0,
            embedding_model=self.settings.embedding_model,
            vector_collection=self.settings.chroma_collection_name,
        )

    async def _generate_suggestions(
        self,
        *,
        history_messages: list[Message],
        answer: str,
    ) -> list[str]:
        """Generate 2-3 follow-up questions based on conversation context."""

        import json

        turns = [
            msg
            for msg in history_messages[-6:]
            if msg.role in {"user", "assistant"}
        ]
        if not turns and not answer.strip():
            return []

        history_text = "\n".join(
            f"{msg.role}: {msg.content}" for msg in turns
        )
        try:
            response = await self.llm_client.complete(
                messages=[
                    {"role": "system", "content": FOLLOW_UP_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": FOLLOW_UP_USER_TEMPLATE.format(
                            history=history_text or "(no history)",
                            answer=answer or "(no answer)",
                        ),
                    },
                ],
                model=self.settings.llm_model,
                max_tokens=128,
                temperature=0.3,
            )
            raw = response.content.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("\n```", 1)[0].strip()
            suggestions = json.loads(raw)
            if isinstance(suggestions, list):
                return [str(s).strip() for s in suggestions[:3] if str(s).strip()]
            return []
        except Exception:
            return []
