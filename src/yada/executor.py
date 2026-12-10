"""The executor: resolves a job's contract and calls the service that performs it (ADR 0006).

The only place where jobs meet the domain. The worker hands it each job; the API builds job requests with the
functions here, so the operation and resource names live in one place, and requests a document's ingestion
(``IngestionRequests``) and a session's questions and resumes (``Investigations``) here.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, delete, exists, func, literal, update
from sqlmodel import Session, col, select

from yada.agent.events import from_json
from yada.agent.history import Turn, TurnState, turns
from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import DocumentId, SessionId
from yada.ingestion_events import IngestionRestarted, to_json
from yada.jobs.queue import ACTIVE, JobQueue, JobRequest, new_job
from yada.models import (
    AgentSession,
    Block,
    Collection,
    CollectionDocument,
    Document,
    DocumentEvent,
    Job,
    JobStatus,
    SessionEvent,
    SessionRun,
    UnitConfigRecord,
    UnitEmbeddingRecord,
    UnitRecord,
)
from yada.processing_status import DOCUMENT, ProcessingStatus, processing_status
from yada.repositories.document_repository import DocumentNotFoundError
from yada.repositories.session_repository import SESSION, SessionBusyError, SessionNotFoundError
from yada.run_configuration import ModelSelection, ModelSubstitution, Recorded, substituted
from yada.services.ingestion_service import IngestionService, create_ingestion_service
from yada.services.session_service import (
    InvalidQuestionError,
    NothingToResumeError,
    SessionService,
    create_session_service,
    not_eligible,
    unfinished_turn,
    unreadable,
)
from yada.settings import Settings

INGEST = "ingest"
ASK = "ask"
"""Investigate a question as a session's next turn (``SessionService.ask``)."""
RESUME = "resume"
"""Continue a session's unfinished turn (``SessionService.resume``)."""


class UnknownOperationError(YadaException):
    """The job names an operation the executor does not know."""


def ingestion_job(document_id: DocumentId) -> JobRequest:
    """The job that ingests document ``document_id`` (``IngestionService.ingest``)."""
    return JobRequest(INGEST, DOCUMENT, document_id)


class IngestionRequests:
    """Requesting a document's ingestion, by its ID (ADR 0011). Idempotent: a document that is queued, running or
    ready is left as it is; a failed one is restarted from the beginning. A document never has two active ingestion
    jobs."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def request(self, document_id: DocumentId) -> ProcessingStatus:
        """Request document ``document_id``'s ingestion, and return its status before the request: ``failed`` means
        it was restarted (now ``queued``); any other status means nothing was done. Raises
        ``DocumentNotFoundError``.

        A restart, in one transaction: what the earlier runs stored (blocks, units and their config, and embeddings;
        the lexical index follows the units) is deleted, ``IngestionRestarted`` is appended to the document's event
        log (kept whole), and a new ingestion job is queued. The document, its ID, its source file and its
        collection memberships (a failed document has none) are kept.

        The transaction starts by writing the document's row, which locks it (SQLite's single writer; a row lock on
        PostgreSQL): requests for the same document run one after the other, and each decides from what the one
        before it committed. A document with any active job, even one older than its latest (a history from before
        this rule), is never restarted."""
        with Session(self._engine) as session, session.begin():
            locked = session.connection().execute(
                update(Document).where(col(Document.id) == document_id).values(id=Document.id)
            )
            if not locked.rowcount:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            status = ProcessingStatus(session.exec(select(processing_status(literal(document_id)))).one())
            if status is not ProcessingStatus.FAILED or self._active(session, document_id):
                return status
            for table in (UnitEmbeddingRecord, UnitRecord, UnitConfigRecord, Block):
                session.connection().execute(delete(table).where(col(table.document_id) == document_id))
            self._append(session, document_id)
            session.add(new_job(ingestion_job(document_id)))
        return status

    @staticmethod
    def _active(session: Session, document_id: DocumentId) -> bool:
        active = exists().where(
            col(Job.resource_type) == DOCUMENT, col(Job.resource_id) == document_id, col(Job.status).in_(ACTIVE)
        )
        return bool(session.exec(select(active)).one())

    @staticmethod
    def _append(session: Session, document_id: DocumentId) -> None:
        last = session.exec(
            select(func.max(DocumentEvent.position)).where(DocumentEvent.document_id == document_id)
        ).one()
        payload = to_json(IngestionRestarted())
        session.add(
            DocumentEvent(
                document_id=document_id,
                position=0 if last is None else last + 1,
                kind=payload["type"],
                payload=payload,
            )
        )


def question_job(
    session_id: SessionId, question: str, turn: int, selection: ModelSelection | None = None
) -> JobRequest:
    """The job that investigates ``question`` as session ``session_id``'s turn ``turn`` (its next, when accepted), with
    the models ``selection`` names (``None``: those the settings configure)."""
    chosen = {"investigator": selection.investigator, "curator": selection.curator} if selection is not None else {}
    return JobRequest(ASK, SESSION, session_id, {"question": question, "turn": turn, **chosen})


def job_selection(values: dict[str, Any]) -> ModelSelection | None:
    """The models a job's input names, if it names them (jobs queued before selections were carried do not)."""
    investigator, curator = values.get("investigator"), values.get("curator")
    if isinstance(investigator, str) and isinstance(curator, str):
        return ModelSelection(investigator, curator)
    return None


def resume_job(
    session_id: SessionId, turn: int, substitution: ModelSubstitution | None = None, recorded: bool = False
) -> JobRequest:
    """The job that continues session ``session_id``'s unfinished turn ``turn``. ``recorded`` (the app's): with the
    models the turn last ran with, each role named in ``substitution`` replaced; otherwise with the settings' models."""
    chosen = {}
    if substitution is not None:
        chosen = {
            k: v for k, v in (("investigator", substitution.investigator), ("curator", substitution.curator)) if v
        }
    return JobRequest(RESUME, SESSION, session_id, {"turn": turn, **({"recorded": True} if recorded else {}), **chosen})


def job_substitution(values: dict[str, Any]) -> ModelSubstitution:
    """The roles a resume job names to replace (none named: keep both)."""
    investigator, curator = values.get("investigator"), values.get("curator")
    return ModelSubstitution(
        investigator if isinstance(investigator, str) else None, curator if isinstance(curator, str) else None
    )


@dataclass(frozen=True, slots=True)
class Investigation:
    """A session's latest question or resume, as its job records it. The job's status is whether the work ran, never
    how the turn ended (the log says that): a turn that paused at a limit was investigated, and its job succeeded.

    ``started``: the turn is in the session's log. A question whose job never started it (it is queued, or failed or
    was stopped before the turn began) is still the session's: ``question`` keeps it, to resume (it is asked again)."""

    id: str
    """Its job's: which question or resume this is (two reads of one job are of the same investigation)."""
    operation: str
    """``ask`` or ``resume``."""
    status: JobStatus
    turn: int
    question: str | None
    """The question asked (an ``ask``'s; a resume's turn has its question in the log)."""
    started: bool
    error: str | None
    """Why its job failed."""
    submitted_at: datetime
    finished_at: datetime | None
    stop_requested_at: datetime | None
    """When someone asked it to stop: a queued one was cancelled then; a running one is stopping until it is no longer
    running."""
    investigator: str | None = None
    """The investigator its request named (a question's selection, a resume's substitution), if any."""
    curator: str | None = None
    """The curator its request named, if any."""
    started_at: datetime | None = None
    """When its job began running (``None`` while queued, or if it never ran): this run's start, a resume's included."""
    phase: str | None = None
    """While it runs, what it is doing now, as its run recorded it (``model``, ``curating``, ``tool``); ``None`` between
    phases, when not recorded, and once it is no longer running."""
    phase_started_at: datetime | None = None
    phase_detail: dict[str, Any] | None = None

    @property
    def unstarted_question(self) -> str | None:
        """The question asked, while its turn is not in the log: queued, running before the turn began, or ended so."""
        return self.question if self.operation == ASK and not self.started else None


def _investigation(job: Job, last_turn: int | None) -> Investigation:
    turn = int(job.input["turn"])
    question = job.input.get("question")
    return Investigation(
        job.id,
        job.operation,
        job.status,
        turn,
        question if isinstance(question, str) else None,
        last_turn is not None and last_turn >= turn,  # turns are recorded in order
        job.error,
        job.created_at,
        job.finished_at,
        job.stop_requested_at,
        _named(job.input, "investigator"),
        _named(job.input, "curator"),
        job.started_at,
        *(
            (job.phase, job.phase_started_at, job.phase_detail)
            if job.status is JobStatus.RUNNING
            else (None, None, None)
        ),
    )


def _named(values: dict[str, Any], role: str) -> str | None:
    value = values.get(role)
    return value if isinstance(value, str) else None


def _now() -> datetime:
    return datetime.now(UTC)


class NothingToStopError(YadaException):
    """The session is not being investigated: no question or resume of it is queued or running."""


class Investigations:
    """Requesting a session's investigation, a question or a resume, as a job for the worker (ADR 0006), stopping it,
    and reading the latest of each session's.

    A request is accepted, in one transaction, only if: the session exists; it is not already being investigated (a
    job of it queued or running, or a run holding its unexpired lease, e.g. from the command line); its collection
    has documents; its log is readable; what is asked fits its turns (below); and the model configuration has no
    known error (``check_settings``, which contacts nothing). Then the session is active (``last_active_at``) and the
    job is queued. The transaction starts by writing the session's row, which locks it: requests for the same session
    run one after the other, and each decides from what the one before it committed, so a session never has two
    active jobs.

    - ``ask``: a non-blank question, when no turn is unfinished. It becomes the next turn when the job runs.
    - ``resume``: continues the unfinished turn; with none, asks again the latest question whose turn never began (its
      job failed or was stopped before), as the next turn; with neither, there is nothing to resume.

    Nothing is resumed automatically: an interrupted job (the worker stopped) is failed when the worker starts again,
    and its session waits for a request.

    ``stop``: a queued job is cancelled (it never runs); a running one is asked to stop, and stops before its next
    model call or tool call (``Agent.run``), its turn paused as stopped. Either way, ``resume`` takes it up again.
    """

    def __init__(
        self,
        engine: Engine,
        check_settings: Callable[[], None],
        clock: Callable[[], datetime] = _now,
        check_selection: Callable[[ModelSelection], object] = lambda _selection: None,
        check_resume: Callable[[Recorded | None, ModelSubstitution], object] = lambda _recorded, _substitution: None,
    ) -> None:
        """``check_settings`` checks the settings' model configuration, for a request that selects no models;
        ``check_selection`` checks a selection (``resolve_selection``: its profiles exist, are valid, and the curator's
        curates), raising ``SelectionError``; ``check_resume`` checks what an unfinished turn would resume with
        (``resolve_resume``: its last run's configuration, still valid, with the roles substituted). None contacts
        anything."""
        self._engine = engine
        self._check_settings = check_settings
        self._clock = clock
        self._check_selection = check_selection
        self._check_resume = check_resume

    def ask(self, session_id: SessionId, question: str, selection: ModelSelection | None = None) -> Investigation:
        """Queue ``question`` as session ``session_id``'s next turn, with the models ``selection`` names (``None``:
        those the settings configure). Raises ``InvalidQuestionError``, ``SessionNotFoundError``,
        ``SessionBusyError``, ``CollectionNotEligibleError``, ``SessionUnreadableError``, ``UnfinishedTurnError``,
        ``SelectionError`` or ``ModelProfileError``."""
        if not question.strip():
            raise InvalidQuestionError("the question is blank")

        def decide(all_turns: list[Turn], latest: Job | None) -> JobRequest:
            unfinished = _unfinished(all_turns)
            if unfinished is not None:
                raise unfinished_turn(session_id, unfinished)
            return question_job(session_id, question.strip(), len(all_turns) + 1, selection)

        return self._accept(session_id, decide)

    def resume(self, session_id: SessionId, substitution: ModelSubstitution | None = None) -> Investigation:
        """Queue the continuation of session ``session_id``'s unfinished turn, with the models it last ran with, or ask
        again its question that never began, with the models it was asked with; either way, each role named in
        ``substitution`` replaced. Raises ``SessionNotFoundError``, ``SessionBusyError``,
        ``CollectionNotEligibleError``, ``SessionUnreadableError``, ``NothingToResumeError``, ``SelectionError`` or
        ``ModelProfileError``."""
        replacing = substitution or ModelSubstitution()

        def decide(all_turns: list[Turn], latest: Job | None) -> JobRequest:
            unfinished = _unfinished(all_turns)
            if unfinished is not None:
                return resume_job(session_id, unfinished.number, replacing, recorded=True)
            last = all_turns[-1].number if all_turns else None
            unstarted = _investigation(latest, last).unstarted_question if latest is not None else None
            if unstarted is not None:  # asked again with the models it was asked with, as substituted
                assert latest is not None
                selection = substituted(job_selection(latest.input), replacing)
                return question_job(session_id, unstarted, len(all_turns) + 1, selection)
            raise NothingToResumeError(
                f"session {session_id!r} has no unfinished turn, nor a question that never began, to resume"
            )

        return self._accept(session_id, decide)

    def stop(self, session_id: SessionId) -> Investigation:
        """Stop session ``session_id``'s queued or running question or resume. Once asked, asking again changes
        nothing. Decided with the session's row locked, by the transaction's first write: a job the worker has claimed
        is stopped as a running one; one it has not is cancelled (a claim waiting meanwhile then skips it, as claims
        take only jobs still queued). Raises ``SessionNotFoundError`` or ``NothingToStopError`` (nothing is queued or
        running: e.g. it finished first)."""
        with Session(self._engine, expire_on_commit=False) as session, session.begin():
            locked = session.connection().execute(
                update(AgentSession).where(col(AgentSession.id) == session_id).values(id=AgentSession.id)
            )
            if not locked.rowcount:
                raise SessionNotFoundError(f"no session has ID {session_id!r}")
            job = session.exec(
                select(Job).where(
                    col(Job.resource_type) == SESSION, col(Job.resource_id) == session_id, col(Job.status).in_(ACTIVE)
                )
            ).first()
            if job is None:
                raise NothingToStopError(f"session {session_id!r} is not being analysed: there is nothing to stop")
            now = self._clock()
            if job.stop_requested_at is None:  # asked again: nothing changes
                job.stop_requested_at = now
            if job.status is JobStatus.QUEUED:  # the worker cannot claim it meanwhile: its claim waits, then skips it
                job.status, job.finished_at = JobStatus.CANCELLED, now
            last_turn = session.exec(
                select(func.max(SessionEvent.turn)).where(col(SessionEvent.session_id) == session_id)
            ).one()
        return _investigation(job, last_turn)

    def latest(self, session_ids: Sequence[SessionId]) -> dict[SessionId, Investigation]:
        """The latest question or resume of each of ``session_ids`` (those never asked anything are left out)."""
        if not session_ids:
            return {}
        with Session(self._engine) as session:
            jobs = session.exec(
                select(Job)
                .where(col(Job.resource_type) == SESSION, col(Job.resource_id).in_(session_ids))
                .order_by(col(Job.created_at), col(Job.id))
            ).all()
            last_turns: dict[str, int] = dict(
                session.exec(
                    select(SessionEvent.session_id, func.max(SessionEvent.turn))
                    .where(col(SessionEvent.session_id).in_(session_ids))
                    .group_by(col(SessionEvent.session_id))
                ).all()
            )
        latest = {job.resource_id: job for job in jobs}  # later jobs replace earlier ones
        return {SessionId(sid): _investigation(job, last_turns.get(sid)) for sid, job in latest.items()}

    def _accept(self, session_id: SessionId, decide: Callable[[list[Turn], Job | None], JobRequest]) -> Investigation:
        with Session(self._engine, expire_on_commit=False) as session, session.begin():
            locked = session.connection().execute(
                update(AgentSession).where(col(AgentSession.id) == session_id).values(id=AgentSession.id)
            )
            if not locked.rowcount:
                raise SessionNotFoundError(f"no session has ID {session_id!r}")
            found = session.exec(select(AgentSession).where(col(AgentSession.id) == session_id)).one()
            now = self._clock()
            jobs = session.exec(
                select(Job)
                .where(col(Job.resource_type) == SESSION, col(Job.resource_id) == session_id)
                .order_by(col(Job.created_at).desc(), col(Job.id).desc())
            )
            latest = jobs.first()
            _check_idle(session, found, now)
            _check_eligible(session, found)
            all_turns = _turns(session, session_id)
            request = decide(all_turns, latest)
            if request.operation == RESUME and request.input.get("recorded"):
                previous = session.exec(
                    select(SessionRun)
                    .where(col(SessionRun.session_id) == session_id, col(SessionRun.turn) == request.input["turn"])
                    .order_by(col(SessionRun.attempt).desc())
                ).first()
                recorded = (previous.investigator, previous.curator) if previous is not None else None
                self._check_resume(recorded, job_substitution(request.input))
            elif (selected := job_selection(request.input) if request.operation == ASK else None) is not None:
                self._check_selection(selected)
            else:
                self._check_settings()
            found.last_active_at = now
            job = new_job(request)
            session.add(job)
            session.flush()
        last = all_turns[-1].number if all_turns else None
        return _investigation(job, last)


def _check_idle(session: Session, found: AgentSession, now: datetime) -> None:
    active = session.exec(
        select(Job.status).where(
            col(Job.resource_type) == SESSION, col(Job.resource_id) == found.id, col(Job.status).in_(ACTIVE)
        )
    ).first()
    if active is not None:
        raise SessionBusyError(f"session {found.id!r} is already being analysed (a question or resume is {active})")
    expires = found.lease_expires_at
    if found.lease_owner is not None and expires is not None and expires >= now:
        free_in = max(1, int((expires - now).total_seconds()) + 1)
        raise SessionBusyError(
            f"session {found.id!r} is in use by another run; if that run was stopped, it is free in {free_in}s"
        )


def _check_eligible(session: Session, found: AgentSession) -> None:
    has_documents = exists().where(col(CollectionDocument.collection_id) == found.collection_id)
    if not session.exec(select(has_documents)).one():
        name = session.exec(select(Collection.name).where(col(Collection.id) == found.collection_id)).one()
        raise not_eligible(name)


def _turns(session: Session, session_id: SessionId) -> list[Turn]:
    rows = session.exec(
        select(SessionEvent).where(col(SessionEvent.session_id) == session_id).order_by(col(SessionEvent.position))
    ).all()
    try:
        return turns([(row.turn, from_json(row.payload)) for row in rows])
    except ValueError as error:
        raise unreadable(session_id) from error


def _unfinished(all_turns: list[Turn]) -> Turn | None:
    last = all_turns[-1] if all_turns else None
    return last if last is not None and last.state is not TurnState.FINISHED else None


class Executor:
    """Runs jobs with the services configured in ``settings``, made once, when first needed (or those given)."""

    def __init__(self, settings: Settings, sessions: SessionService | None = None) -> None:
        self._settings = settings
        self._ingestion: IngestionService | None = None
        self._sessions = sessions
        self._queue: JobQueue | None = None

    def __call__(self, job: Job) -> None:
        if (job.operation, job.resource_type) == (INGEST, DOCUMENT):
            self.ingestion.ingest(DocumentId(job.resource_id))
        elif (job.operation, job.resource_type) == (ASK, SESSION):
            # accepted, and recorded as activity, when queued; how the turn ends (answered or paused) is the log's
            self.sessions.ask(
                SessionId(job.resource_id),
                _text(job.input, "question"),
                record_activity=False,
                stop_requested=self._stop_requested(job),
                selection=job_selection(job.input),
                job_id=job.id,  # its phase recorded as it runs
            )
        elif (job.operation, job.resource_type) == (RESUME, SESSION):
            self.sessions.resume(
                SessionId(job.resource_id),
                record_activity=False,
                stop_requested=self._stop_requested(job),
                substitution=job_substitution(job.input),
                recorded=bool(job.input.get("recorded")),  # a job queued before runs were recorded: the settings'
                job_id=job.id,
            )
        else:
            raise UnknownOperationError(f"no operation {job.operation!r} on a {job.resource_type!r}")

    @property
    def ingestion(self) -> IngestionService:
        if self._ingestion is None:
            self._ingestion = create_ingestion_service(self._settings)
        return self._ingestion

    def _stop_requested(self, job: Job) -> Callable[[], bool]:
        if self._queue is None:
            self._queue = JobQueue(create_db_engine(self._settings))
        queue = self._queue
        return lambda: queue.stop_requested(job.id)

    @property
    def sessions(self) -> SessionService:
        if self._sessions is None:
            self._sessions = create_session_service(self._settings)
        return self._sessions


def _text(values: dict[str, Any], name: str) -> str:
    value = values.get(name)
    if not isinstance(value, str):
        raise UnknownOperationError(f"the job has no {name!r}")
    return value
