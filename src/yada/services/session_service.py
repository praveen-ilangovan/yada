"""Agent sessions: conversational investigations of a collection, kept in the database turn by turn.

A session belongs to one collection. Each question is a turn the agent investigates (``yada.agent``);
everything a turn does is appended to the session's event log as it happens (``SessionRepository``),
and the log is the authoritative record: the session's turns, answers, reference keys and the model's
context for the next turn are all derived from it (``yada.agent.history``), never stored separately.

- ``create`` makes a session; ``ask`` runs a new turn, with the earlier turns' answers and
  keys in play (a follow-up can refer to them);
- ``resume`` continues an unfinished turn exactly where it stopped: paused at a limit, or interrupted
  (the process stopped, an error), even partway through a model response's tool calls: completed tool
  calls are reused, only unfinished work is done again (see ``Agent``). No new question is taken while
  a turn is unfinished, so a session's history stays linear;
- ``history`` reads a session back; ``conversation`` reads it as a person does (``yada.agent.conversation``),
  ``progress`` follows it from a cursor (a position in its log) while it is investigated, and ``details`` reads one
  turn's analysis in detail (``yada.agent.details``).

Each session has a number, given in the order sessions are created and never reused, and a title: ``Session N`` at
first; ``rename`` gives it a person's title, which always wins; ``retitle`` writes a generated one only while the title
is still ``Session N``. Titles follow the rule for names (``yada.names``). Sessions are listed (``sessions``) most
recently active first: a session is active when created, and when a question or a resume of it is accepted (a run
that passes its checks); reading, renaming or a refused request is not activity.

The investigation memory (the session's notes, what was examined) belongs to the session: it is replayed
from the log for every run, so it carries over from turn to turn and survives restarts and resumes.

A run holds the session's lease (its lock) while it works: a short lease (``LEASE``, 30 seconds), renewed
every ``RENEW_EVERY`` (10 seconds) by a background thread for as long as the process is alive, so also
while it waits on a long LLM call; and with every event it records. It gives the lease up when it ends,
also when interrupted. A process killed without giving it up stops renewing it: within ``LEASE`` the
lease expires, and another run may take it (to resume the investigation). A run that has lost its lease
(it expired, e.g. the process was suspended, or another run took it) records nothing more: every event is
written only while its writer holds the unexpired lease, checked in the same transaction.
"""

import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from yada.agent import create_agent, toolboxes
from yada.agent.conversation import ACTIONS, QUERIES, ConversationTurn, Describe, Update, conversation, updates
from yada.agent.details import (
    ConfiguredModel,
    Evidence,
    RecordedRun,
    TurnDetails,
    configured_curator,
    configured_investigator,
    details,
)
from yada.agent.events import (
    Curated,
    CurationFailed,
    ModelFailed,
    ModelResponded,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
)
from yada.agent.harness import (
    Agent,
    AgentNotice,
    Curating,
    ModelCalling,
    Observer,
    TurnResult,
    never,
    no_notices,
    pending_budget,
)
from yada.agent.history import (
    TokenUsage,
    Turn,
    TurnState,
    references,
    replay_notes,
    turns,
)
from yada.agent.refs import References
from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import CollectionId, SessionId, new_id
from yada.investigation import InvestigationMemory, create_investigation_memory
from yada.models import AgentSession
from yada.names import checked_name
from yada.pagination import Page, PageRequest
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import (
    ModelSelection,
    ModelSubstitution,
    Recorded,
    ResolvedModels,
    RunConfiguration,
    execution_configuration,
    resolve_resume,
    resolve_selection,
    resolve_settings,
)
from yada.settings import Settings

logger = logging.getLogger(__name__)

LEASE = timedelta(seconds=30)
"""How long a session's lease lasts unless renewed: how soon a killed run's session can be resumed."""
RENEW_EVERY = timedelta(seconds=10)
"""How often a working run renews its lease."""


class InvalidQuestionError(YadaException):
    """The question is blank."""


class UnfinishedTurnError(YadaException):
    """The session has an unfinished turn: it must be resumed before a new question."""


class NothingToResumeError(YadaException):
    """The session has no unfinished turn."""


class CollectionNotEligibleError(YadaException):
    """The session's collection has no documents: there is nothing to investigate."""


class SessionUnreadableError(YadaException):
    """The session's log was recorded by an earlier version of YADA, and cannot be read by this one (it is kept)."""


class InvalidCursorError(YadaException):
    """The cursor is not a position in the session's log (before its start, or past its end)."""


class TurnNotFoundError(YadaException):
    """The session has no turn with that number."""


class InvalidSessionTitleError(YadaException):
    """The title would be invalid: blank, or shorter or longer than allowed (``yada.names``)."""


@dataclass(frozen=True, slots=True)
class SessionTurn:
    """A run of a session's turn: which turn, and how the run ended."""

    session_id: SessionId
    turn: int
    result: TurnResult
    session_usage: TokenUsage
    """Tokens the session's model calls used, every turn and run of it (this one included), as reported."""


@dataclass(frozen=True, slots=True)
class SessionSummary:
    """A session as it is listed: the session, and the name of its collection."""

    session: AgentSession
    collection_name: str


@dataclass(frozen=True, slots=True)
class SessionConversation:
    """A session as a person reads it: the session, with its collection's name, and its turns."""

    summary: SessionSummary
    turns: tuple[ConversationTurn, ...]
    cursor: int
    """How many events of the log it was derived from: where to follow it from (``progress``)."""
    resume_models: tuple[ConfiguredModel, ConfiguredModel] | None = None
    """For an unfinished last turn, the investigator and curator its last run was recorded with (what resuming uses
    unless substituted); ``None`` when it has none recorded, or no turn is unfinished."""


@dataclass(frozen=True, slots=True)
class SessionProgress:
    """What a session's log recorded from a cursor on: the updates, and the cursor to follow it from next (the log's
    length when read)."""

    cursor: int
    updates: tuple[Update, ...]


@dataclass(frozen=True, slots=True)
class SessionHistory:
    """A session read back from its log."""

    session: AgentSession
    turns: tuple[Turn, ...]
    references: References
    notes: InvestigationMemory
    """The investigation memory as the log leaves it, unfinished turn included."""

    @property
    def usage(self) -> TokenUsage:
        """Tokens the session's model calls used, every turn and run of it, as reported."""
        return sum((turn.usage for turn in self.turns), TokenUsage())

    @property
    def unfinished(self) -> Turn | None:
        last = self.turns[-1] if self.turns else None
        return last if last is not None and last.state is not TurnState.FINISHED else None


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Resume:
    """An app's resume: from the models the turn last ran with, the roles in ``substitution`` replaced."""

    substitution: ModelSubstitution


class SessionService:
    """Creates, continues, resumes and reads agent sessions."""

    def __init__(
        self,
        sessions: SessionRepository,
        collections: CollectionRepository,
        agents: Callable[[CollectionId, Observer, ResolvedModels | None], Agent],
        lease: timedelta = LEASE,
        renew_every: timedelta = RENEW_EVERY,
        clock: Callable[[], datetime] = _now,
        memories: Callable[[], InvestigationMemory] = create_investigation_memory,
        describers: Callable[[CollectionId], Describe] | None = None,
        evidence: Callable[[CollectionId], Evidence] | None = None,
        resolve: Callable[[ModelSelection | None], ResolvedModels] | None = None,
        resolve_resume: Callable[[Recorded | None, ModelSubstitution], ResolvedModels] | None = None,
    ) -> None:
        """``agents`` builds each run's agent from the models it resolved to. ``resolve`` resolves a run's models,
        once, as it begins: those a person selected, or (``None``) those the settings configure; the run's agent is
        built from them, and they are recorded as its configuration (``session_runs``). ``resolve_resume`` resolves
        those an unfinished turn resumes with in the app (``run_configuration.resolve_resume``): those its last run
        recorded, with the roles a person substituted. Without them (tests with agents that stand in for configured
        ones), nothing is resolved or recorded."""
        if not timedelta(0) < renew_every < lease:
            raise ValueError("the lease must be renewed more often than it lasts")
        self._sessions = sessions
        self._collections = collections
        self._agents = agents
        self._lease = lease
        self._renew_every = renew_every
        self._clock = clock
        self._memories = memories
        self._describers = describers
        self._evidence = evidence
        self._resolve = resolve
        self._resolve_resume = resolve_resume

    def create(self, collection_id: CollectionId) -> AgentSession:
        """A new session investigating collection ``collection_id``, which must have documents. Raises
        ``CollectionNotFoundError`` or ``CollectionNotEligibleError``."""
        self._check_eligible(collection_id)
        return self._sessions.create(collection_id, self._clock())

    def sessions(self, request: PageRequest) -> Page[SessionSummary]:
        """A page of the sessions, most recently active first, each with its collection's name, and how many there
        are."""
        return self._sessions.page(request).map(lambda rows: [SessionSummary(s, name) for s, name in rows])

    def summary(self, session_id: SessionId) -> SessionSummary:
        """Session ``session_id`` with its collection's name. Raises ``SessionNotFoundError``."""
        return SessionSummary(*self._sessions.summary(session_id))

    def rename(self, session_id: SessionId, title: str) -> SessionSummary:
        """Give session ``session_id`` a person's title (trimmed), which is never replaced automatically. Not activity.
        Raises ``InvalidSessionTitleError`` or ``SessionNotFoundError``."""
        self._sessions.rename(session_id, _title(title))
        return self.summary(session_id)

    def delete(self, session_id: SessionId) -> None:
        """Remove session ``session_id`` and its history, never its collection or documents; refused while a run holds
        it (an unexpired lease). Raises ``SessionNotFoundError`` or ``SessionBusyError``."""
        self._sessions.delete(session_id, self._clock())

    def retitle(self, session_id: SessionId, title: str) -> bool:
        """Give session ``session_id`` a generated title (trimmed), only while its title is still ``Session N``: a
        person's title, given before or after, always wins. Returns whether it did. Raises
        ``InvalidSessionTitleError`` or ``SessionNotFoundError``."""
        return self._sessions.retitle(session_id, _title(title))

    def ask(
        self,
        session_id: SessionId,
        question: str,
        observer: Observer = no_notices,
        record_activity: bool = True,
        stop_requested: Callable[[], bool] = never,
        selection: ModelSelection | None = None,
        job_id: str | None = None,
    ) -> SessionTurn:
        """Investigate ``question`` as session ``session_id``'s next turn, with the models ``selection`` names
        (``None``: those the settings configure). Once the run is accepted (its checks passed), the session is active,
        unless ``record_activity`` is false (the request was accepted, and recorded, before: a queued job). Once
        ``stop_requested`` says so, the turn pauses as stopped (``Agent.run``).

        Raises ``SessionNotFoundError``, ``CollectionNotEligibleError`` (its collection has no documents any more),
        ``SessionBusyError``, ``InvalidQuestionError``, ``UnfinishedTurnError``, or the agent's errors (the turn is
        then left to ``resume``). Run as job ``job_id`` (the worker's), the job's current phase is recorded as it runs
        (``_PhaseRecorder``).
        """
        if not question.strip():
            raise InvalidQuestionError("the question is blank")
        return self._run(session_id, question.strip(), observer, record_activity, stop_requested, selection, job_id)

    def resume(
        self,
        session_id: SessionId,
        observer: Observer = no_notices,
        record_activity: bool = True,
        stop_requested: Callable[[], bool] = never,
        substitution: ModelSubstitution | None = None,
        recorded: bool = False,
        job_id: str | None = None,
    ) -> SessionTurn:
        """Continue session ``session_id``'s unfinished turn where it stopped. Activity and stopping as for ``ask``.
        With ``recorded`` (the app's resumes), the models are those the turn last ran with, each role named in
        ``substitution`` replaced; without (the command line's), those the settings configure, as ever.

        Raises ``SessionNotFoundError``, ``CollectionNotEligibleError``, ``SessionBusyError``,
        ``NothingToResumeError``, or the agent's errors (the turn is then left to resume again).
        """
        how = Resume(substitution or ModelSubstitution()) if recorded else None
        return self._run(session_id, None, observer, record_activity, stop_requested, how, job_id)

    def history(self, session_id: SessionId) -> SessionHistory:
        """Session ``session_id`` as its log tells it. Raises ``SessionNotFoundError``."""
        session = self._sessions.get(session_id)
        all_turns = turns(self._sessions.events(session.id))
        return SessionHistory(
            session,
            tuple(all_turns),
            references(all_turns),
            replay_notes(all_turns, self._memories()),
        )

    def conversation(self, session_id: SessionId) -> SessionConversation:
        """Session ``session_id`` as a person reads it: each turn's question, state, answer with its sources described,
        and activity, derived from its log. Raises ``SessionNotFoundError`` or ``SessionUnreadableError`` (a log this
        version cannot read, which is kept as it is)."""
        summary = self.summary(session_id)
        try:
            events = self._sessions.events(session_id)
            all_turns = turns(events)
        except ValueError as error:
            raise unreadable(session_id) from error
        describe = self._describe(summary.session.collection_id)
        last = all_turns[-1] if all_turns else None
        resume_models = None
        if last is not None and last.state is not TurnState.FINISHED:
            run = self._sessions.last_run(session_id, last.number)
            if run is not None:
                resume_models = (configured_investigator(run.investigator), configured_curator(run.curator))
        return SessionConversation(
            summary, tuple(conversation(all_turns, references(all_turns), describe)), len(events), resume_models
        )

    def details(self, session_id: SessionId, number: int) -> TurnDetails:
        """Turn ``number`` of session ``session_id`` in detail, derived from its log and the content it names as stored
        now (``yada.agent.details``); a turn still being analysed, as far as it is recorded. Raises
        ``SessionNotFoundError``, ``SessionUnreadableError`` or ``TurnNotFoundError``."""
        summary = self.summary(session_id)
        try:
            timed = self._sessions.timed_events(session_id)
            all_turns = turns([(turn, event) for turn, event, _ in timed])
        except ValueError as error:
            raise unreadable(session_id) from error
        index = next((i for i, turn in enumerate(all_turns) if turn.number == number), None)
        if index is None:
            raise TurnNotFoundError(f"session {session_id!r} has no turn {number}")
        times = [at for turn, _, at in timed if turn == number]
        if self._evidence is None:
            raise RuntimeError("this SessionService was made without reading evidence")
        evidence = self._evidence(summary.session.collection_id)
        runs = [
            RecordedRun(run.attempt, run.started_at, run.first_event, run.investigator, run.curator)
            for run in self._sessions.runs(session_id)
            if run.turn == number
        ]
        return details(all_turns, index, times, references(all_turns), self._memories(), evidence, runs)

    def progress(self, session_id: SessionId, cursor: int, *, readable: bool = False) -> SessionProgress:
        """What session ``session_id``'s log recorded from position ``cursor`` on (a cursor this gave, or the
        conversation's), in words, as its conversation tells it. Raises ``SessionNotFoundError``,
        ``InvalidCursorError`` or ``SessionUnreadableError``.

        ``readable``: the log is known to be readable, because a question or resume of it is queued or running (it
        was read when accepted, and only this version has appended to it since). Then nothing before the cursor's
        turn is read but the events that assign keys (activity names what earlier turns' keys name), and with nothing
        new, no event is read at all. Otherwise the whole log is read, as for ``conversation``, and refused alike if
        this version cannot read it."""
        session = self._sessions.get(session_id)
        try:
            if readable:
                tail = self._sessions.tail(session_id, cursor)
                length, first, keyed, recent = tail.length, tail.first, tail.keyed, tail.recent
            else:
                recent = self._sessions.events(session_id)
                length, first, keyed = len(recent), 0, []
            if not 0 <= cursor <= length:
                raise InvalidCursorError(f"cursor {cursor} is not in session {session_id!r}'s log of {length} events")
            followed = turns(recent)
        except ValueError as error:
            raise unreadable(session_id) from error
        if cursor == length:
            return SessionProgress(length, ())
        refs = References()  # every key the log assigned, replayed in order, as the conversation resolves them
        for event in [event for _, event in keyed] + [event for turn in followed for event in turn.events]:
            if isinstance(event, TurnStarted | ToolFinished):
                refs.apply(event.changes)
        describe = self._describe(session.collection_id)
        return SessionProgress(length, tuple(updates(followed, first, refs, describe, cursor)))

    def _describe(self, collection_id: CollectionId) -> Describe:
        if self._describers is None:
            raise RuntimeError("this SessionService was made without describing sources")
        return self._describers(collection_id)

    def _budgeted_otherwise(
        self,
        session_id: SessionId,
        number: int,
        first: int,
        events: Sequence[TurnEvent],
        investigator: dict[str, Any],
    ) -> bool:
        """Whether the budget recorded for the turn's next call, if one was and the call went unanswered, was recorded
        under an investigator configured otherwise than ``investigator`` (``execution_configuration``), or by a run
        whose configuration was not recorded: the call's budget is then asked for again. The run that recorded it owns
        its position (``first``: where the turn begins in the session's log), as the turn's details attribute events."""
        at = pending_budget(events)
        if at is None:
            return False
        owners = [r for r in self._sessions.runs(session_id) if r.turn == number and r.first_event <= first + at]
        owner = max(owners, key=lambda r: r.attempt, default=None)
        if owner is None:
            return True
        return execution_configuration(owner.investigator) != execution_configuration(investigator)

    def _check_eligible(self, collection_id: CollectionId) -> None:
        """Refuse a collection with no documents (its members are all ready: only ready documents join). Raises
        ``CollectionNotFoundError`` or ``CollectionNotEligibleError``."""
        collection, documents = self._collections.summary(collection_id)
        if not documents:
            raise not_eligible(collection.name)

    def _run(
        self,
        session_id: SessionId,
        question: str | None,
        observer: Observer,
        record_activity: bool,
        stop_requested: Callable[[], bool],
        selection: "ModelSelection | Resume | None",
        job_id: str | None = None,
    ) -> SessionTurn:
        session = self._sessions.get(session_id)
        self._check_eligible(session.collection_id)  # it may have been emptied since: its history stays readable
        owner = new_id()
        now = self._clock()
        self._sessions.acquire(session.id, owner, now, now + self._lease)
        keeper = _LeaseKeeper(self, session.id, owner)
        if job_id is not None:
            observer = _PhaseRecorder(observer, self._sessions, session.id, owner, job_id, self._clock)
        try:
            all_turns = turns(self._sessions.events(session.id))
            last = all_turns[-1] if all_turns else None
            unfinished = last if last is not None and last.state is not TurnState.FINISHED else None
            recorded: tuple[TurnEvent, ...] = ()
            if question is not None:
                if unfinished is not None:
                    raise unfinished_turn(session.id, unfinished)
                number, earlier = len(all_turns) + 1, all_turns
            else:
                if unfinished is None:
                    raise NothingToResumeError(f"session {session.id!r} has no unfinished turn to resume")
                number, earlier, recorded = unfinished.number, all_turns[:-1], unfinished.events
            if record_activity:  # accepted: every check passed
                self._sessions.record_activity(session.id, now)
            log = _SessionLog(self, session.id, owner, number, recorded)
            models = None
            rebudget = False
            if isinstance(selection, Resume) and self._resolve_resume is not None:  # from the turn's last run
                previous = self._sessions.last_run(session.id, number)
                recorded_with = (previous.investigator, previous.curator) if previous is not None else None
                models = self._resolve_resume(recorded_with, selection.substitution)
            elif self._resolve is not None:  # resolved once: this attempt is built with, and records, exactly these
                models = self._resolve(selection if isinstance(selection, ModelSelection) else None)
            if models is not None:
                configured = RunConfiguration.of(models)
                at = self._clock()
                rebudget = self._budgeted_otherwise(
                    session.id, number, sum(len(turn.events) for turn in earlier), recorded, configured.investigator
                )
                self._sessions.record_run(
                    session.id, owner, number, configured.investigator, configured.curator, at, at + self._lease
                )
            agent = self._agents(session.collection_id, observer, models)
            notes = replay_notes(earlier, self._memories())
            result = agent.run(log, references(earlier), question, notes, earlier, stop_requested, rebudget)
            used = sum((turn.usage for turn in earlier), result.turn_usage)
            return SessionTurn(session.id, number, result, used)
        finally:
            keeper.stop()
            self._sessions.release(session.id, owner)


class _PhaseRecorder:
    """An ``Observer`` that, besides passing every notice on, records the run's job's current phase (``record_phase``,
    guarded by the job's status and the run's lease): a model call (``ModelCalling``) until its response is recorded,
    a curation (``Curating``) until its outcome is, a tool call (``ToolStarted``) until its result is, with the tool's
    action and a search's query or a read's page (as the activity tells them, never its other arguments). Between them,
    and once the turn pauses or finishes, nothing. Only what the harness says it is doing is recorded: never inferred.
    A phase that cannot be recorded (the database unavailable) is logged and the run goes on."""

    def __init__(
        self,
        observer: Observer,
        sessions: SessionRepository,
        session_id: SessionId,
        owner: str,
        job_id: str,
        clock: Callable[[], datetime],
    ) -> None:
        self._observer, self._sessions, self._session_id = observer, sessions, session_id
        self._owner, self._job_id, self._clock = owner, job_id, clock

    def __call__(self, notice: AgentNotice) -> None:
        self._observer(notice)
        phase = phase_of(notice)
        if phase is not UNCHANGED:
            kind, detail = phase
            try:
                self._sessions.record_phase(self._session_id, self._owner, self._job_id, kind, detail, self._clock())
            except Exception:  # transient metadata: never worth failing the run for
                logger.warning("job %s: its phase could not be recorded", self._job_id, exc_info=True)


UNCHANGED: Any = object()
"""What ``phase_of`` returns for a notice that neither begins nor ends a phase."""
_ENDS = (ModelResponded, ModelFailed, ToolFinished, Curated, CurationFailed, TurnPaused, TurnFinished)


def phase_of(notice: AgentNotice) -> "tuple[str | None, dict[str, Any] | None] | Any":
    """The phase ``notice`` begins (``kind``, ``detail``), ``(None, None)`` for one it ends, or ``UNCHANGED``: what the
    harness says it is doing, as a job records it (``_PhaseRecorder``) and the CLI shows it as it goes."""
    if isinstance(notice, ModelCalling):
        return "model", None
    if isinstance(notice, Curating):
        return "curating", None
    if isinstance(notice, ToolStarted):
        call = notice.call
        query = call.arguments.get("query") if call.name in QUERIES else None
        page = call.arguments.get("page")
        detail: dict[str, Any] = {"action": ACTIONS.get(call.name)}
        if isinstance(query, str) and query.strip():
            detail["query"] = query.strip()
        if isinstance(page, int) and not isinstance(page, bool):
            detail["page"] = page
        return "tool", detail
    if isinstance(notice, _ENDS):
        return None, None
    return UNCHANGED


class _LeaseKeeper:
    """Renews a run's lease every ``renew_every`` from a background thread until stopped (or the lease is lost:
    then it stops, and the run's next event is refused). A daemon thread: it ends with the process."""

    def __init__(self, service: SessionService, session_id: SessionId, owner: str) -> None:
        self._service, self._session_id, self._owner = service, session_id, owner
        self._stopped = threading.Event()
        self.lost = False
        self._thread = threading.Thread(target=self._keep, name=f"lease {session_id}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()
        self._thread.join()

    def _keep(self) -> None:
        service = self._service
        while not self._stopped.wait(service._renew_every.total_seconds()):
            now = service._clock()
            try:
                renewed = service._sessions.renew(self._session_id, self._owner, now, now + service._lease)
            except Exception:  # e.g. the database briefly locked: try again at the next interval
                continue
            if not renewed:
                self.lost = True
                return


class _SessionLog:
    """One turn's log in the session's stored log: each append is durable, and renews the lease."""

    def __init__(
        self, service: SessionService, session_id: SessionId, owner: str, turn: int, recorded: tuple[TurnEvent, ...]
    ) -> None:
        self._service, self._session_id, self._owner, self._turn = service, session_id, owner, turn
        self._events = list(recorded)

    def events(self) -> tuple[TurnEvent, ...]:
        return tuple(self._events)

    def append(self, event: TurnEvent) -> None:
        """Record ``event``: durable when this returns. Raises ``SessionBusyError`` if this run lost the lease."""
        service = self._service
        now = service._clock()
        service._sessions.append(self._session_id, self._owner, self._turn, event, now, now + service._lease)
        self._events.append(event)


def unfinished_turn(session_id: SessionId, turn: Turn) -> UnfinishedTurnError:
    return UnfinishedTurnError(f"session {session_id!r} has an unfinished turn ({turn.state.value}): resume it first")


def not_eligible(collection_name: str) -> CollectionNotEligibleError:
    return CollectionNotEligibleError(
        f"collection {collection_name!r} has no documents: add documents to it to analyse it"
    )


def unreadable(session_id: SessionId) -> SessionUnreadableError:
    return SessionUnreadableError(
        f"session {session_id!r} was recorded by an earlier version of YADA and cannot be read by this one "
        "(its history is kept as it was)"
    )


def _title(title: str) -> str:
    try:
        return checked_name(title, "session title")
    except ValueError as error:
        raise InvalidSessionTitleError(str(error)) from None


def create_session_service(settings: Settings) -> SessionService:
    """A ``SessionService`` over the configured database, with agents configured from ``settings``."""
    engine = create_db_engine(settings)

    def agents(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        return create_agent(settings, collection_id, observer, models)

    def resolve(selection: ModelSelection | None) -> ResolvedModels:
        return resolve_selection(selection, settings) if selection is not None else resolve_settings(settings)

    def resolving_resume(recorded: Recorded | None, substitution: ModelSubstitution) -> ResolvedModels:
        return resolve_resume(recorded, substitution, settings)

    toolbox = toolboxes(settings)  # the services once, shared by every read; a new toolbox for each read, so what it
    # caches (documents' outlines) lasts that read. The shared CoverageService keeps each document's block structure for
    # the life of the process: a document's blocks never change once stored (parsing again is refused).

    def describers(collection_id: CollectionId) -> Describe:
        return toolbox(collection_id).describe

    def evidence(collection_id: CollectionId) -> Evidence:
        return toolbox(collection_id)

    return SessionService(
        SessionRepository(engine),
        CollectionRepository(engine),
        agents,
        memories=lambda: create_investigation_memory(settings),
        describers=describers,
        evidence=evidence,
        resolve=resolve,
        resolve_resume=resolving_resume,
    )
