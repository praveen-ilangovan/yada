"""Sessions as the API shows them: each with its collection's name, and a session's conversation. Shared by every
endpoint that returns sessions."""

from yada.agent.conversation import Activity, ConversationTurn, Source
from yada.api.schemas import ActivityOut, ConversationOut, SessionOut, SourceOut, TurnOut
from yada.services.session_service import SessionConversation, SessionSummary


def session_out(summary: SessionSummary) -> SessionOut:
    session = summary.session
    return SessionOut(
        id=session.id,
        title=session.title,
        collection_id=session.collection_id,
        collection_name=summary.collection_name,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
    )


def conversation_out(conversation: SessionConversation) -> ConversationOut:
    return ConversationOut(session=session_out(conversation.summary), turns=[_turn(t) for t in conversation.turns])


def _turn(turn: ConversationTurn) -> TurnOut:
    return TurnOut(
        number=turn.number,
        question=turn.question,
        state=turn.state.value,
        outcome=turn.outcome.value if turn.outcome is not None else None,
        reason=turn.reason,
        answer=turn.answer,
        citations=list(turn.citations),
        sources=[_source(s) for s in turn.sources],
        validation=turn.validation.value if turn.validation is not None else None,
        warnings=list(turn.warnings),
        activity=[_activity(a) for a in turn.activity],
    )


def _source(source: Source) -> SourceOut:
    return SourceOut(
        key=source.key,
        entity=source.entity.value,
        id=source.id,
        available=source.available,
        document_id=source.document_id,
        document_name=source.document_name,
        block_ids=list(source.block_ids),
        unit_id=source.unit_id,
        pages=list(source.pages),
        section=source.section,
    )


def _activity(activity: Activity) -> ActivityOut:
    return ActivityOut(position=activity.position, kind=activity.kind, text=activity.text, failed=activity.failed)
