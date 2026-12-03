"""Sessions as the API shows them: each with its collection's name, and a session's conversation. Shared by every
endpoint that returns sessions."""

from yada.agent.conversation import Activity, ConversationTurn, Source, Update
from yada.api.schemas import (
    ActivityOut,
    ConversationOut,
    InvestigationOut,
    ProgressOut,
    SessionOut,
    SourceOut,
    TurnOut,
    UpdateOut,
)
from yada.executor import Investigation
from yada.services.session_service import SessionConversation, SessionProgress, SessionSummary


def session_out(summary: SessionSummary, investigation: Investigation | None) -> SessionOut:
    session = summary.session
    return SessionOut(
        id=session.id,
        title=session.title,
        collection_id=session.collection_id,
        collection_name=summary.collection_name,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
        investigation=investigation_out(investigation) if investigation is not None else None,
    )


def investigation_out(investigation: Investigation) -> InvestigationOut:
    return InvestigationOut(
        id=investigation.id,
        operation=investigation.operation,
        status=investigation.status.value,
        turn=investigation.turn,
        question=investigation.question,
        started=investigation.started,
        unstarted_question=investigation.unstarted_question,
        error=investigation.error,
        submitted_at=investigation.submitted_at,
        finished_at=investigation.finished_at,
        stop_requested_at=investigation.stop_requested_at,
    )


def conversation_out(conversation: SessionConversation, investigation: Investigation | None) -> ConversationOut:
    return ConversationOut(
        session=session_out(conversation.summary, investigation),
        turns=[_turn(t) for t in conversation.turns],
        cursor=conversation.cursor,
    )


def progress_out(progress: SessionProgress, investigation: Investigation | None) -> ProgressOut:
    return ProgressOut(
        cursor=progress.cursor,
        investigation=investigation_out(investigation) if investigation is not None else None,
        updates=[_update(u) for u in progress.updates],
    )


def _update(update: Update) -> UpdateOut:
    return UpdateOut(
        position=update.position,
        turn=update.turn,
        kind=update.kind,
        question=update.question,
        activity=_activity(update.activity) if update.activity is not None else None,
        outcome=update.outcome.value if update.outcome is not None else None,
        reason=update.reason,
    )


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
