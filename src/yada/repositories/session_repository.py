"""Database operations for agent sessions: their rows, their event logs, and their leases (locks)."""

from datetime import datetime

from sqlalchemy import Engine, and_, func, or_, update
from sqlmodel import Session, col, select

from yada.agent.events import TurnEvent, from_json, to_json
from yada.exceptions import YadaException
from yada.ids import CollectionId, SessionId
from yada.models import AgentSession, SessionEvent


class SessionNotFoundError(YadaException):
    """No session has the given ID."""


class SessionBusyError(YadaException):
    """Another run holds the session's lease (or took it over after this one's expired)."""


class SessionRepository:
    """Stores sessions and appends to their event logs; never changes or removes an event."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, collection_id: CollectionId) -> AgentSession:
        """A new session of collection ``collection_id`` (which must exist: the database checks)."""
        with self._session() as session, session.begin():
            created = AgentSession(collection_id=collection_id)
            session.add(created)
        return created

    def get(self, session_id: SessionId) -> AgentSession:
        """The session with ``session_id``. Raises ``SessionNotFoundError``."""
        with self._session() as session:
            found = session.get(AgentSession, session_id)
        if found is None:
            raise SessionNotFoundError(f"no session has ID {session_id!r}")
        return found

    def events(self, session_id: SessionId) -> list[tuple[int, TurnEvent]]:
        """Session ``session_id``'s events in order, each with its turn number."""
        with self._session() as session:
            rows = session.exec(
                select(SessionEvent).where(SessionEvent.session_id == session_id).order_by(col(SessionEvent.position))
            ).all()
        return [(row.turn, from_json(row.payload)) for row in rows]

    def acquire(self, session_id: SessionId, owner: str, now: datetime, until: datetime) -> None:
        """Take session ``session_id``'s lease for ``owner`` until ``until``, if no one else holds an
        unexpired one at ``now``. Raises ``SessionNotFoundError`` or ``SessionBusyError``."""
        free = or_(
            col(AgentSession.lease_owner).is_(None),
            col(AgentSession.lease_owner) == owner,
            col(AgentSession.lease_expires_at) < now,
        )
        statement = (
            update(AgentSession)
            .where(and_(col(AgentSession.id) == session_id, free))
            .values(lease_owner=owner, lease_expires_at=until)
        )
        with self._session() as session, session.begin():
            taken = session.connection().execute(statement).rowcount
        if not taken:
            held = self.get(session_id)  # raises if there is no such session
            expires = held.lease_expires_at
            wait = (
                f"; if that run was stopped, it is free in {max(1, int((expires - now).total_seconds()) + 1)}s"
                if expires
                else ""
            )
            raise SessionBusyError(f"session {session_id!r} is in use by another run{wait}")

    def renew(self, session_id: SessionId, owner: str, now: datetime, until: datetime) -> bool:
        """Extend ``owner``'s lease of session ``session_id`` until ``until``, if it still holds it unexpired at
        ``now``. Returns whether it did (``False``: the lease was lost)."""
        statement = (
            update(AgentSession)
            .where(
                and_(
                    col(AgentSession.id) == session_id,
                    col(AgentSession.lease_owner) == owner,
                    col(AgentSession.lease_expires_at) >= now,
                )
            )
            .values(lease_expires_at=until)
        )
        with self._session() as session, session.begin():
            return bool(session.connection().execute(statement).rowcount)

    def release(self, session_id: SessionId, owner: str) -> None:
        """Give up ``owner``'s lease of session ``session_id`` (nothing if it does not hold it)."""
        statement = (
            update(AgentSession)
            .where(and_(col(AgentSession.id) == session_id, col(AgentSession.lease_owner) == owner))
            .values(lease_owner=None, lease_expires_at=None)
        )
        with self._session() as session, session.begin():
            session.connection().execute(statement)

    def append(
        self, session_id: SessionId, owner: str, turn: int, event: TurnEvent, now: datetime, until: datetime
    ) -> int:
        """Append ``event`` (of turn ``turn``) to session ``session_id``'s log, renewing ``owner``'s lease
        until ``until``, in one transaction: durable when this returns. Returns its position. Raises
        ``SessionBusyError`` if ``owner`` no longer holds the lease (nothing is appended)."""
        renew = (
            update(AgentSession)
            .where(
                and_(
                    col(AgentSession.id) == session_id,
                    col(AgentSession.lease_owner) == owner,
                    col(AgentSession.lease_expires_at) >= now,
                )
            )
            .values(lease_expires_at=until)
        )
        payload = to_json(event)
        with self._session() as session, session.begin():
            if not session.connection().execute(renew).rowcount:
                raise SessionBusyError(f"this run no longer holds session {session_id!r}'s lease")
            last = session.exec(
                select(func.max(SessionEvent.position)).where(SessionEvent.session_id == session_id)
            ).one()
            position = 0 if last is None else last + 1
            session.add(
                SessionEvent(session_id=session_id, position=position, turn=turn, kind=payload["type"], payload=payload)
            )
        return position

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)
