"""Sessions as the API shows them: each with its collection's name, and a session's conversation. Shared by every
endpoint that returns sessions."""

from yada.agent.conversation import Activity, ConversationTurn, Source, Target, Update
from yada.agent.details import ConfiguredModel, DocumentPresented, ModelUse, RunDetail, SourceDetail, Step, TurnDetails
from yada.agent.refs import RefKind
from yada.agent.toolbox import PathSection
from yada.api.schemas import (
    ActionTargetOut,
    ActivityOut,
    BlocksOut,
    ConfiguredModelOut,
    ConversationOut,
    CurationOut,
    DocumentPresentedOut,
    InvestigationOut,
    ModelUseOut,
    NewlyPresentedOut,
    PauseOut,
    PhaseOut,
    ProgressOut,
    ResumeModelsOut,
    ReturnedOut,
    RunOut,
    SectionPresentedOut,
    SectionRefOut,
    SessionOut,
    SourceDetailOut,
    SourceOut,
    StepOut,
    StructuredActivityOut,
    TurnDetailsOut,
    TurnOut,
    UpdateOut,
)
from yada.executor import Investigation
from yada.services.coverage_service import Tally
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


def _phase(investigation: Investigation) -> PhaseOut | None:
    if investigation.phase not in ("model", "curating", "tool") or investigation.phase_started_at is None:
        return None
    detail = investigation.phase_detail or {}
    query, page = detail.get("query"), detail.get("page")
    return PhaseOut(
        kind=investigation.phase,
        since=investigation.phase_started_at,
        action=detail.get("action"),
        query=query if isinstance(query, str) else None,
        page=page if isinstance(page, int) else None,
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
        started_at=investigation.started_at,
        phase=_phase(investigation),
        finished_at=investigation.finished_at,
        stop_requested_at=investigation.stop_requested_at,
        investigator=investigation.investigator,
        curator=investigation.curator,
    )


def conversation_out(conversation: SessionConversation, investigation: Investigation | None) -> ConversationOut:
    return ConversationOut(
        session=session_out(conversation.summary, investigation),
        turns=[_turn(t) for t in conversation.turns],
        cursor=conversation.cursor,
        resume_models=(
            ResumeModelsOut(
                investigator=_configured(conversation.resume_models[0]),
                curator=_configured(conversation.resume_models[1]),
            )
            if conversation.resume_models is not None
            else None
        ),
    )


def progress_out(progress: SessionProgress, investigation: Investigation | None) -> ProgressOut:
    return ProgressOut(
        cursor=progress.cursor,
        investigation=investigation_out(investigation) if investigation is not None else None,
        updates=[_update(u) for u in progress.updates],
    )


def details_out(details: TurnDetails) -> TurnDetailsOut:
    return TurnDetailsOut(
        number=details.number,
        question=details.question,
        state=details.state.value,
        outcome=details.outcome.value if details.outcome is not None else None,
        reason=details.reason,
        started_at=details.started_at,
        last_activity_at=details.last_activity_at,
        elapsed_seconds=details.elapsed.total_seconds(),
        pauses=[
            PauseOut(position=p.position, at=p.at, outcome=p.outcome.value, reason=p.reason) for p in details.pauses
        ],
        models=[_model(m) for m in details.models],
        unusable_responses=details.unusable_responses,
        tool_calls=details.tool_calls,
        failed_tool_calls=details.failed_tool_calls,
        activity=[_step(s) for s in details.activity],
        presented=[_presented(d) for d in details.presented],
        sources=[_source_detail(s) for s in details.sources],
        validation=details.validation.value if details.validation is not None else None,
        warnings=list(details.warnings),
        runs=[_run(run) for run in details.runs],
    )


def _run(run: RunDetail) -> RunOut:
    return RunOut(
        attempt=run.attempt,
        started_at=run.started_at,
        investigator=_configured(run.investigator) if run.investigator is not None else None,
        curator=_configured(run.curator) if run.curator is not None else None,
        events=run.events,
        models=[_model(m) for m in run.models],
        curations=run.curations,
        curation_failures=run.curation_failures,
    )


def _configured(model: ConfiguredModel) -> ConfiguredModelOut:
    return ConfiguredModelOut(
        profile=model.profile,
        display_name=model.display_name,
        provider=model.provider,
        name=model.name,
        revision=model.revision,
        context_window=model.context_window,
        max_output_tokens=model.max_output_tokens,
        provider_name=model.provider_name,
    )


def _model(use: ModelUse) -> ModelUseOut:
    return ModelUseOut(
        role=use.role,
        provider=use.provider,
        name=use.name,
        revision=use.revision,
        count=use.count,
        input_tokens=use.usage.input_tokens,
        output_tokens=use.usage.output_tokens,
        cached_input_tokens=use.usage.cached_input_tokens,
        display_name=use.display_name,
        provider_name=use.provider_name,
    )


def _step(step: Step) -> StepOut:
    returned, curation = step.returned, step.curation
    return StepOut(
        position=step.position,
        at=step.at,
        kind=step.kind,
        text=step.text,
        failed=step.failed,
        returned=ReturnedOut(passages=returned.passages, documents=returned.documents) if returned else None,
        curation=CurationOut(
            drawn_from=curation.drawn_from,
            available=curation.available,
            condensed=curation.condensed,
            history_tokens=curation.history_tokens,
            context_tokens=curation.context_tokens,
            budget_tokens=curation.budget_tokens,
            seconds=curation.seconds,
        )
        if curation
        else None,
        model=step.model,
        tool=step.tool,
        started_at=step.started_at,
        revision=step.revision,
        previous_model=step.previous_model,
        previous_revision=step.previous_revision,
        outcome=step.outcome.value if step.outcome is not None else None,
        structured=_structured(step.told) if step.told is not None else None,
    )


def _blocks(tally: Tally) -> BlocksOut:
    return BlocksOut(
        presented_in_full=tally.covered,
        presented_in_part=tally.partial,
        not_presented=tally.uncovered,
        unavailable=tally.unavailable,
    )


def _presented(document: DocumentPresented) -> DocumentPresentedOut:
    return DocumentPresentedOut(
        document_id=document.document_id,
        document_name=document.name,
        document_file_type=document.file_type,
        blocks=_blocks(document.tally) if document.tally is not None else None,
        sections=[
            SectionPresentedOut(
                heading=s.heading, pages=list(s.pages) if s.pages is not None else None, blocks=_blocks(s.tally)
            )
            for s in document.sections
        ],
    )


def _source_detail(detail: SourceDetail) -> SourceDetailOut:
    return SourceDetailOut(
        **_source(detail.source).model_dump(),
        presented_in_turn=detail.presented_in_turn,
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
        document_file_type=source.document_file_type,
        section_path=_path(source.section_path),
    )


def _activity(activity: Activity) -> ActivityOut:
    return ActivityOut(
        position=activity.position,
        kind=activity.kind,
        text=activity.text,
        failed=activity.failed,
        structured=_structured(activity),
    )


def _structured(activity: Activity) -> StructuredActivityOut | None:
    if activity.action is None or activity.recorded_tool is None:
        return None
    return StructuredActivityOut(
        action=activity.action,
        tool=activity.recorded_tool,
        query=activity.query,
        page=activity.page,
        targets=[_target(target) for target in activity.targets],
        newly_presented=[
            NewlyPresentedOut(
                document_id=p.document_id, blocks_in_full=p.blocks_in_full, blocks_in_part=p.blocks_in_part
            )
            for p in activity.newly_presented
        ]
        if activity.newly_presented is not None
        else None,
    )


KINDS = {RefKind.DOCUMENT: "document", RefKind.SECTION: "section", RefKind.PASSAGE: "passage"}


def _target(target: Target) -> ActionTargetOut:
    return ActionTargetOut(
        role=target.role,
        key=target.key,
        resolved=target.resolved,
        kind=KINDS[target.kind] if target.kind is not None else None,
        entity=target.entity.value if target.entity is not None else None,
        id=target.id,
        available=target.available,
        document_id=target.document_id,
        document_name=target.document_name,
        document_file_type=target.document_file_type,
        section_path=_path(target.section_path),
        pages=list(target.pages),
    )


def _path(path: tuple[PathSection, ...] | None) -> list[SectionRefOut] | None:
    if path is None:
        return None
    return [SectionRefOut(block_id=section.block_id, heading=section.heading) for section in path]
