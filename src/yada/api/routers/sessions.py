"""``/api/v1/sessions``: investigation sessions, each of one collection, and their titles. The rules are
SessionService's; these routes only translate them to HTTP. Investigating (asking, resuming, stopping) comes with the
session jobs."""

from typing import Any

from fastapi import APIRouter, Response, status

from yada.api.dependencies import ServicesDep
from yada.api.pagination import PageQuery
from yada.api.schemas import ConversationOut, ErrorOut, SessionCreate, SessionOut, SessionPage, SessionRename
from yada.api.sessions_view import conversation_out, session_out
from yada.ids import CollectionId, SessionId

router = APIRouter(prefix="/sessions", tags=["sessions"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}
CONFLICT: dict[int | str, dict[str, Any]] = {409: {"model": ErrorOut}}
INVALID: dict[int | str, dict[str, Any]] = {422: {"model": ErrorOut}}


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
    return session_out(services.sessions.summary(session.id))


@router.get("", summary="A page of the sessions, most recently active first")
def list_sessions(services: ServicesDep, page: PageQuery) -> SessionPage:
    return SessionPage.of(services.sessions.sessions(page).map(lambda items: [session_out(s) for s in items]))


@router.get("/{session_id}", responses=NOT_FOUND, summary="A session")
def get_session(session_id: str, services: ServicesDep) -> SessionOut:
    return session_out(services.sessions.summary(SessionId(session_id)))


@router.get(
    "/{session_id}/conversation",
    responses=NOT_FOUND | CONFLICT,
    summary="A session's conversation: its questions, answers, sources and activity",
)
def get_conversation(session_id: str, services: ServicesDep) -> ConversationOut:
    """Derived from the session's log. Each answer's sources are described from the content they cite; a source whose
    document was deleted is kept, marked unavailable. A session recorded by an earlier version of YADA, which this one
    cannot read, is refused (409); its history is kept."""
    return conversation_out(services.sessions.conversation(SessionId(session_id)))


@router.patch("/{session_id}", responses=NOT_FOUND | INVALID, summary="Rename a session")
def rename_session(session_id: str, body: SessionRename, services: ServicesDep) -> SessionOut:
    """The title is trimmed and must have 3 to 100 characters (422); titles may repeat. Renaming is not activity, and a
    title given here is never replaced automatically."""
    return session_out(services.sessions.rename(SessionId(session_id), body.title))


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND | CONFLICT,
    summary="Delete a session and its history",
)
def delete_session(session_id: str, services: ServicesDep) -> Response:
    """Its questions, answers and investigation are deleted for good; its collection and documents are kept. Refused
    (409) while an investigation of it runs."""
    services.sessions.delete(SessionId(session_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
