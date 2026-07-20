from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import Feedback
from app.models.message import Message
from app.models.session import ConversationSession


class FeedbackRepository:
    """Database access boundary for feedback."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_owned_message(
        self,
        *,
        user_id: int,
        message_uuid: str,
    ) -> Message | None:
        """Return a message when its session belongs to the user."""

        result = await self.session.execute(
            select(Message)
            .join(ConversationSession, Message.session_id == ConversationSession.id)
            .where(
                Message.uuid == message_uuid,
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_duplicate(
        self,
        *,
        user_id: int,
        message_id: int,
        chunk_unique_key: int,
    ) -> Feedback | None:
        """Return duplicate feedback for the same user, message, and target."""

        result = await self.session.execute(
            select(Feedback).where(
                Feedback.user_id == user_id,
                Feedback.message_id == message_id,
                Feedback.chunk_unique_key == chunk_unique_key,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: int,
        message_id: int,
        rating: int,
        category: str,
        comment: str | None,
        citation_snapshot: dict[str, object] | None,
        chunk_id: int | None = None,
        chunk_unique_key: int | None = None,
    ) -> Feedback:
        """Create and persist feedback."""

        feedback = Feedback(
            user_id=user_id,
            message_id=message_id,
            chunk_id=chunk_id,
            rating=rating,
            category=category,
            comment=comment,
            citation_snapshot=citation_snapshot,
            chunk_unique_key=(
                chunk_unique_key if chunk_unique_key is not None else chunk_id or 0
            ),
        )
        self.session.add(feedback)
        await self.session.flush()
        await self.session.refresh(feedback)
        return feedback

    async def aggregate_stats(self) -> dict[str, object]:
        """Return aggregate feedback statistics across all users."""

        total_result = await self.session.execute(
            select(func.count(Feedback.id))
        )
        total = int(total_result.scalar_one())

        rating_result = await self.session.execute(
            select(Feedback.rating, func.count(Feedback.id))
            .group_by(Feedback.rating)
            .order_by(Feedback.rating)
        )
        rating_distribution = {
            str(rating): count for rating, count in rating_result.all()
        }

        avg_rating_result = await self.session.execute(
            select(func.avg(Feedback.rating))
        )
        avg_rating = avg_rating_result.scalar()
        avg_rating_float = round(float(avg_rating), 2) if avg_rating is not None else None

        category_result = await self.session.execute(
            select(Feedback.category, func.count(Feedback.id))
            .group_by(Feedback.category)
            .order_by(func.count(Feedback.id).desc())
        )
        category_counts = {category: count for category, count in category_result.all()}

        return {
            "total": total,
            "rating_distribution": rating_distribution,
            "average_rating": avg_rating_float,
            "category_counts": category_counts,
        }

    async def get_by_sessions(
        self,
        *,
        session_ids: list[int],
    ) -> dict[int, dict[str, object]]:
        """Return per-session feedback stats: feedback_count, average_rating, category counts.

        Returns a dict keyed by session_id (int).
        """

        if not session_ids:
            return {}

        # Aggregate count + avg per session
        agg_result = await self.session.execute(
            select(
                Message.session_id,
                func.count(Feedback.id).label("feedback_count"),
                func.avg(Feedback.rating).label("average_rating"),
            )
            .join(Feedback, Feedback.message_id == Message.id)
            .where(Message.session_id.in_(session_ids))
            .group_by(Message.session_id)
        )
        agg_map: dict[int, dict[str, object]] = {
            row.session_id: {
                "feedback_count": row.feedback_count,
                "average_rating": round(float(row.average_rating), 1) if row.average_rating is not None else None,
            }
            for row in agg_result.all()
        }

        # Per-category counts
        cat_result = await self.session.execute(
            select(
                Message.session_id,
                Feedback.category,
                func.count(Feedback.id).label("cnt"),
            )
            .join(Feedback, Feedback.message_id == Message.id)
            .where(Message.session_id.in_(session_ids))
            .group_by(Message.session_id, Feedback.category)
        )
        for row in cat_result.all():
            entry = agg_map.setdefault(row.session_id, {"feedback_count": 0, "average_rating": None})
            entry[f"cat_{row.category}"] = row.cnt

        return agg_map
