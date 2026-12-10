"""Database operations for agent sessions: their rows (numbers, titles, activity), their event logs, and their leases
(locks)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Engine, and_, delete, exists, func, not_, or_, update
from sqlmodel import Session, col, select

from yada.agent.events import TurnEvent, from_json, to_json
from yada.database import read_transaction
from yada.exceptions import YadaException
from yada.ids import CollectionId, SessionId
from yada.jobs.queue import ACTIVE
from yada.models import (
    AgentSession,
    Collection,
    Job,
    JobStatus,
    SessionEvent,
    SessionNumbers,
    SessionRun,
    TitleSource,
)
from yada.pagination import Page, PageRequest

SESSION = "session"
"""Jobs on a session name it so (``Job.resource_type``): its investigation's questions and resumes."""

MOST_RECENTLY_ACTIVE_FIRST = (col(AgentSession.last_active_at).desc(), col(AgentSession.id).desc())


def sequential_title(number: int) -> str:
    """A session's first title, from its number."""
    return f"Session {number}"


KEYED_KINDS = ("turn_started", "tool_finished")
"""The kinds of event that assign reference keys (``yada.agent.history.references``)."""


@dataclass(frozen=True, slots=True)
class LogTail:
    """A session's log from the turn being followed: its length (the position its next event will take), and, when
    a cursor falls within the log, the events from the start of the cursor's turn to the end (``recent``, from
    position ``first``) and, of the turns before, only the events that assign keys (``keyed``)."""

    length: int
    first: int
    keyed: list[tuple[int, TurnEvent]]
    recent: list[tuple[int, TurnEvent]]


class SessionNotFoundError(YadaException):
    """No session has the given ID."""


class SessionBusyError(YadaException):
    """Another run holds the session's lease (or took it over after this one's expired)."""


class SessionRepository:
    """Stores sessions and appends to their event logs; never changes or removes an event."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, collection_id: CollectionId, now: datetime) -> AgentSession:
        """A new session of collection ``collection_id`` (which must exist: the database checks), created and last
        active ``now``. It takes the next number, in the same transaction (so no two sessions share one, and a
        deleted session's number is never given again), and is titled ``Session N``."""
        take_number = (
            update(SessionNumbers)
            .where(col(SessionNumbers.id) == 1)
            .values(last=col(SessionNumbers.last) + 1)
            .returning(col(SessionNumbers.last))
        )
        with self._session() as session, session.begin():
            number = session.connection().execute(take_number).scalar_one()
            created = AgentSession(
                collection_id=collection_id,
                created_at=now,
                number=number,
                title=sequential_title(number),
                title_source=TitleSource.SEQUENTIAL,
                last_active_at=now,
            )
            session.add(created)
        return created

    def page(self, request: PageRequest) -> Page[tuple[AgentSession, str]]:
        """A page of the sessions, most recently active first (by ID, descending, among those last active at the same
        instant), each with its collection's name, and how many there are."""
        with read_transaction(self._engine) as session:
            total = session.exec(select(func.count()).select_from(AgentSession)).one()
            query = (
                select(AgentSession, Collection.name)
                .join(Collection, col(Collection.id) == col(AgentSession.collection_id))
                .order_by(*MOST_RECENTLY_ACTIVE_FIRST)
                .offset(request.offset)
                .limit(request.limit)
            )
            return Page.of([(found, name) for found, name in session.exec(query).all()], total, request)

    def summary(self, session_id: SessionId) -> tuple[AgentSession, str]:
        """Session ``session_id`` and its collection's name. Raises ``SessionNotFoundError``."""
        with self._session() as session:
            row = session.exec(
                select(AgentSession, Collection.name)
                .join(Collection, col(Collection.id) == col(AgentSession.collection_id))
                .where(col(AgentSession.id) == session_id)
            ).first()
        if row is None:
            raise SessionNotFoundError(f"no session has ID {session_id!r}")
        return row[0], row[1]

    def rename(self, session_id: SessionId, title: str) -> AgentSession:
        """Give session ``session_id`` the title ``title``, as a person's (manual) title, which is never replaced
        automatically. Not activity. Raises ``SessionNotFoundError``."""
        self._update(session_id, title=title, title_source=TitleSource.MANUAL)
        return self.get(session_id)

    def retitle(self, session_id: SessionId, title: str) -> bool:
        """Give session ``session_id`` the generated title ``title``, only if its title is still sequential: decided
        in the one statement that writes it, so a manual title given meanwhile, before or after, always wins. Returns
        whether it did. Raises ``SessionNotFoundError``."""
        statement = (
            update(AgentSession)
            .where(and_(col(AgentSession.id) == session_id, col(AgentSession.title_source) == TitleSource.SEQUENTIAL))
            .values(title=title, title_source=TitleSource.GENERATED)
        )
        with self._session() as session, session.begin():
            if session.connection().execute(statement).rowcount:
                return True
        self.get(session_id)  # raises if there is no such session
        return False

    def record_activity(self, session_id: SessionId, now: datetime) -> None:
        """Session ``session_id`` was last active ``now`` (a question or a resume of it was accepted). Raises
        ``SessionNotFoundError``."""
        self._update(session_id, last_active_at=now)

    def delete(self, session_id: SessionId, now: datetime) -> None:
        """Remove session ``session_id``, its event log and its jobs (never its collection), unless it is being
        investigated: a run holds an unexpired lease of it at ``now``, or a job of it is queued or running. Decided in
        the one statement that deletes, so no run can take the lease, nor a job be accepted, in between; its finished
        jobs go in the same transaction. Its number is not given again. Raises ``SessionNotFoundError`` or
        ``SessionBusyError``."""
        free = or_(col(AgentSession.lease_owner).is_(None), col(AgentSession.lease_expires_at) < now)
        idle = not_(exists().where(*_jobs_of(session_id), col(Job.status).in_(ACTIVE)))
        with self._session() as session, session.begin():
            removed = session.connection().execute(
                delete(AgentSession).where(and_(col(AgentSession.id) == session_id, free, idle))
            )
            if removed.rowcount:
                session.connection().execute(delete(Job).where(*_jobs_of(session_id)))
        if not removed.rowcount:
            self.get(session_id)  # raises if there is no such session
            raise SessionBusyError(
                f"session {session_id!r} is being analysed (a question or resume of it is queued or running): "
                "it cannot be deleted until that ends"
            )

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

    def timed_events(self, session_id: SessionId) -> list[tuple[int, TurnEvent, datetime]]:
        """Session ``session_id``'s events in order, each with its turn number and when it was recorded."""
        with self._session() as session:
            rows = session.exec(
                select(SessionEvent).where(SessionEvent.session_id == session_id).order_by(col(SessionEvent.position))
            ).all()
        return [(row.turn, from_json(row.payload), row.created_at) for row in rows]

    def tail(self, session_id: SessionId, cursor: int) -> LogTail:
        """Session ``session_id``'s log from position ``cursor``'s turn, read in one snapshot: the length, and, if
        ``cursor`` is within the log, the events from the start of its turn on, and the earlier turns' events that
        assign keys. Reads no event when ``cursor`` is the length (or outside the log): only the primary key."""
        rows = (
            select(SessionEvent).where(col(SessionEvent.session_id) == session_id).order_by(col(SessionEvent.position))
        )
        with read_transaction(self._engine) as session:
            last = session.exec(
                select(func.max(SessionEvent.position)).where(col(SessionEvent.session_id) == session_id)
            ).one()
            length = 0 if last is None else last + 1
            if not 0 <= cursor < length:
                return LogTail(length, length, [], [])
            turn = session.exec(
                select(SessionEvent.turn).where(
                    col(SessionEvent.session_id) == session_id, col(SessionEvent.position) == cursor
                )
            ).one()
            first = session.exec(
                select(func.min(SessionEvent.position)).where(
                    col(SessionEvent.session_id) == session_id, col(SessionEvent.turn) == turn
                )
            ).one()
            keyed = session.exec(
                rows.where(col(SessionEvent.position) < first, col(SessionEvent.kind).in_(KEYED_KINDS))
            ).all()
            recent = session.exec(rows.where(col(SessionEvent.position) >= first)).all()
            return LogTail(
                first + len(recent),
                first,
                [(row.turn, from_json(row.payload)) for row in keyed],
                [(row.turn, from_json(row.payload)) for row in recent],
            )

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
                SessionEvent(
                    session_id=session_id,
                    position=position,
                    turn=turn,
                    kind=payload["type"],
                    payload=payload,
                    created_at=now,
                )
            )
        return position

    def record_phase(
        self,
        session_id: SessionId,
        owner: str,
        job_id: str,
        phase: str | None,
        detail: dict[str, Any] | None,
        now: datetime,
    ) -> bool:
        """Record what running job ``job_id`` (a run of session ``session_id``) is doing now (``phase``, since ``now``,
        with ``detail``), or nothing (``None``). Only while the job is still running and ``owner`` still holds the
        session's lease: a run that lost either (stopped by a worker restart, or its lease taken) records nothing, and
        ``False`` is returned. The session's log is not touched."""
        holds_lease = exists().where(
            and_(
                col(AgentSession.id) == session_id,
                col(AgentSession.lease_owner) == owner,
                col(AgentSession.lease_expires_at) >= now,
            )
        )
        statement = (
            update(Job)
            .where(and_(col(Job.id) == job_id, col(Job.status) == JobStatus.RUNNING, holds_lease))
            .values(
                phase=phase,
                phase_started_at=now if phase is not None else None,
                phase_detail=detail if phase is not None else None,
            )
        )
        with self._session() as session, session.begin():
            return bool(session.connection().execute(statement).rowcount)

    def record_run(
        self,
        session_id: SessionId,
        owner: str,
        turn: int,
        investigator: dict[str, Any],
        curator: dict[str, Any],
        now: datetime,
        until: datetime,
    ) -> SessionRun:
        """Record that a run of turn ``turn`` of session ``session_id`` begins ``now`` with the configuration given,
        as the turn's next attempt, renewing ``owner``'s lease until ``until``, in one transaction. Nothing of the
        session's log changes. Raises ``SessionBusyError`` if ``owner`` no longer holds the lease (nothing is
        recorded)."""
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
        with self._session() as session, session.begin():
            if not session.connection().execute(renew).rowcount:
                raise SessionBusyError(f"this run no longer holds session {session_id!r}'s lease")
            last_event = session.exec(
                select(func.max(SessionEvent.position)).where(SessionEvent.session_id == session_id)
            ).one()
            last_attempt = session.exec(
                select(func.max(SessionRun.attempt)).where(
                    col(SessionRun.session_id) == session_id, col(SessionRun.turn) == turn
                )
            ).one()
            run = SessionRun(
                session_id=session_id,
                turn=turn,
                attempt=1 if last_attempt is None else last_attempt + 1,
                started_at=now,
                first_event=0 if last_event is None else last_event + 1,
                investigator=investigator,
                curator=curator,
            )
            session.add(run)
        return run

    def last_run(self, session_id: SessionId, turn: int) -> SessionRun | None:
        """Turn ``turn`` of session ``session_id``'s latest run, if any was recorded."""
        with self._session() as session:
            return session.exec(
                select(SessionRun)
                .where(col(SessionRun.session_id) == session_id, col(SessionRun.turn) == turn)
                .order_by(col(SessionRun.attempt).desc())
            ).first()

    def runs(self, session_id: SessionId) -> list[SessionRun]:
        """Session ``session_id``'s runs, by turn, then attempt."""
        with self._session() as session:
            return list(
                session.exec(
                    select(SessionRun)
                    .where(col(SessionRun.session_id) == session_id)
                    .order_by(col(SessionRun.turn), col(SessionRun.attempt))
                ).all()
            )

    def _update(self, session_id: SessionId, **values: object) -> None:
        statement = update(AgentSession).where(col(AgentSession.id) == session_id).values(**values)
        with self._session() as session, session.begin():
            if not session.connection().execute(statement).rowcount:
                raise SessionNotFoundError(f"no session has ID {session_id!r}")

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)


def _jobs_of(session_id: SessionId) -> tuple[ColumnElement[bool], ...]:
    """Conditions selecting session ``session_id``'s jobs."""
    return (col(Job.resource_type) == SESSION, col(Job.resource_id) == session_id)
