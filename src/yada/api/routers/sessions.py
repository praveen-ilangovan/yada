"""``/api/v1/sessions``: investigation sessions, each of one collection, their titles, and their questions and
resumes, queued for the worker. The rules are SessionService's and Investigations'; these routes only translate them to
HTTP; a running investigation is followed by polling its progress from a cursor, and stopped on request."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Path, Query, Response, status

from yada.api.dependencies import Services, ServicesDep
from yada.api.pagination import PageQuery
from yada.api.schemas import (
    ConversationOut,
    ErrorOut,
    ProgressOut,
    QuestionIn,
    ResumeIn,
    SessionCreate,
    SessionOut,
    SessionPage,
    SessionRename,
    TurnDetailsOut,
)
from yada.api.sessions_view import conversation_out, details_out, progress_out, session_out
from yada.ids import CollectionId, SessionId
from yada.jobs.queue import ACTIVE
from yada.run_configuration import ModelSelection, ModelSubstitution
from yada.services.session_service import SessionSummary

router = APIRouter(prefix="/sessions", tags=["sessions"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}
CONFLICT: dict[int | str, dict[str, Any]] = {409: {"model": ErrorOut}}
INVALID: dict[int | str, dict[str, Any]] = {422: {"model": ErrorOut}}
UNCONFIGURED: dict[int | str, dict[str, Any]] = {
    503: {"model": ErrorOut, "description": "The model configuration has a known error: nothing was queued"}
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND | CONFLICT,
    summary="Create a session investigating a collection",
)
def create_session(body: SessionCreate, services: ServicesDep) -> SessionOut:
    """The collection must exist (404) and have documents (409). The session is titled ``Session N``, from its number
    (given in creation order, never reused)."""
    session = services.sessions.create(CollectionId(body.collection_id))
    return _out(services, services.sessions.summary(session.id))


@router.get("", summary="A page of the sessions, most recently active first")
def list_sessions(services: ServicesDep, page: PageQuery) -> SessionPage:
    found = services.sessions.sessions(page)
    latest = services.investigations.latest([SessionId(s.session.id) for s in found.items])
    return SessionPage.of(found.map(lambda items: [session_out(s, latest.get(SessionId(s.session.id))) for s in items]))


@router.get("/{session_id}", responses=NOT_FOUND, summary="A session")
def get_session(session_id: str, services: ServicesDep) -> SessionOut:
    return _out(services, services.sessions.summary(SessionId(session_id)))


@router.get(
    "/{session_id}/conversation",
    responses=NOT_FOUND | CONFLICT,
    summary="A session's conversation: its questions, answers, sources and activity",
)
def get_conversation(session_id: str, services: ServicesDep) -> ConversationOut:
    """Derived from the session's log. Each answer's sources are described from the content they cite; a source whose
    document was deleted is kept, marked unavailable. A session recorded by an earlier version of YADA, which this one
    cannot read, is refused (409); its history is kept."""
    conversation = services.sessions.conversation(SessionId(session_id))
    return conversation_out(
        conversation, services.investigations.latest([SessionId(session_id)]).get(SessionId(session_id))
    )


@router.get(
    "/{session_id}/turns/{number}/details",
    responses=NOT_FOUND | CONFLICT,
    summary="One turn's analysis in detail: timing, models, activity, what was presented, and sources",
)
def get_turn_details(session_id: str, services: ServicesDep, number: int = Path(ge=1)) -> TurnDetailsOut:
    """Derived on request from the session's log and the content it names as stored now: nothing of it is stored. A
    turn still being analysed is read as far as it is recorded. Content that cannot be read now (a deleted document,
    a missing source file) is marked so where it is used; the rest is returned. Refused (404) for an unknown session
    or turn, and (409) as the conversation is, for a session recorded by an earlier version of YADA."""
    return details_out(services.sessions.details(SessionId(session_id), number))


@router.get(
    "/{session_id}/progress",
    responses=NOT_FOUND | CONFLICT | INVALID,
    summary="Follow a session's investigation: what its log recorded from a cursor on",
)
def get_progress(session_id: str, services: ServicesDep, cursor: int = Query(ge=0)) -> ProgressOut:
    """Start from the conversation's ``cursor``; ask again with the ``cursor`` returned, while ``investigation`` is
    ``queued`` or ``running``. Each update comes once, in order, at its position in the log; with nothing new,
    ``updates`` is empty. Once the investigation is no longer queued or running, its updates are all in, and the
    conversation has the answer. Refused (422) for a cursor past the end of the log, and (409) as the conversation
    is, for a session recorded by an earlier version of YADA."""
    investigation = services.investigations.latest([SessionId(session_id)]).get(SessionId(session_id))  # before the
    # log: a finished investigation's events are all recorded by then
    running = investigation is not None and investigation.status in ACTIVE
    progress = services.sessions.progress(SessionId(session_id), cursor, readable=running)
    return progress_out(progress, investigation)


@router.patch("/{session_id}", responses=NOT_FOUND | INVALID, summary="Rename a session")
def rename_session(session_id: str, body: SessionRename, services: ServicesDep) -> SessionOut:
    """The title is trimmed and must have 3 to 100 characters (422); titles may repeat. Renaming is not activity, and a
    title given here is never replaced automatically."""
    return _out(services, services.sessions.rename(SessionId(session_id), body.title))


@router.post(
    "/{session_id}/turns",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_FOUND | CONFLICT | INVALID | UNCONFIGURED,
    summary="Ask the session a question: queued as its next turn",
)
def ask(session_id: str, body: QuestionIn, services: ServicesDep) -> SessionOut:
    """The question (not blank: 422) is queued for the worker, as the session's next turn, with the models its
    ``investigator`` and ``curator`` profiles name, and the session is active. Refused (422) when a profile named is
    missing or invalid, when the curator's profile declares no curator, or when only one of the two is given; (409)
    while the session is already being investigated, while its latest turn is unfinished (resume it), when its
    collection has no documents, or when its history cannot be read. Without a selection, the server's configured
    models are used, and refused (503) when that configuration has a known error. ``investigation`` follows the
    question: its status, and whether its turn began."""
    selection = (
        ModelSelection(body.investigator, body.curator)
        if body.investigator is not None and body.curator is not None
        else None
    )
    services.investigations.ask(SessionId(session_id), body.question, selection)
    return _out(services, services.sessions.summary(SessionId(session_id)))


@router.post(
    "/{session_id}/resume",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_FOUND | CONFLICT | INVALID | UNCONFIGURED,
    summary="Resume the session: continue its unfinished turn, or ask again a question that never began",
)
def resume(session_id: str, services: ServicesDep, body: Annotated[ResumeIn | None, Body()] = None) -> SessionOut:
    """Queued for the worker: the unfinished turn continues where it stopped, with the models it last ran with; with
    none, the latest question whose turn never began (it failed or was stopped first) is asked again, with the models
    it was asked with. Either way, an ``investigator`` or ``curator`` given replaces that model (each profile checked:
    422 with the reason). A turn recorded before runs were, or a question asked without a selection, keeps no model
    to replace from: given one, both are needed (422); given none, the server's configured models are used, for now.
    Refused (409) when there is nothing to resume, and as a question is (409, 503)."""
    substitution = ModelSubstitution(body.investigator, body.curator) if body is not None else None
    services.investigations.resume(SessionId(session_id), substitution)
    return _out(services, services.sessions.summary(SessionId(session_id)))


@router.post(
    "/{session_id}/stop",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_FOUND | CONFLICT,
    summary="Stop the session's investigation: a queued one is cancelled, a running one stops at its next step",
)
def stop(session_id: str, services: ServicesDep) -> SessionOut:
    """A queued question or resume is cancelled (``cancelled``: it never runs). A running one stops before its next
    model call or tool call: what it has started is finished and recorded first, and a final answer already given
    still finishes the turn; then its turn pauses as ``stopped``, and its status is ``succeeded``. Until then it is
    ``running`` with ``stop_requested_at`` set. Asking again changes nothing. Resume takes it up again. Refused (409)
    when nothing is queued or running."""
    services.investigations.stop(SessionId(session_id))
    return _out(services, services.sessions.summary(SessionId(session_id)))


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND | CONFLICT,
    summary="Delete a session and its history",
)
def delete_session(session_id: str, services: ServicesDep) -> Response:
    """Its questions, answers and investigation are deleted for good; its collection and documents are kept. Refused
    (409) while it is being investigated: a question or resume of it queued or running."""
    services.sessions.delete(SessionId(session_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _out(services: Services, summary: SessionSummary) -> SessionOut:
    session_id = SessionId(summary.session.id)
    return session_out(summary, services.investigations.latest([session_id]).get(session_id))
