"""Sessions as the API shows them: each with its collection's name. Shared by every endpoint that returns sessions."""

from yada.api.schemas import SessionOut
from yada.services.session_service import SessionSummary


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
