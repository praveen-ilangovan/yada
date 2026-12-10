"""The services the routers use, made once per application from YADA's settings (each owns a database engine)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from yada.agent import check_agent_settings
from yada.database import create_db_engine
from yada.executor import IngestionRequests, Investigations
from yada.jobs.queue import JobQueue
from yada.model_catalogue import ModelCatalogue
from yada.processing_status import ProcessingStatuses
from yada.run_configuration import resolve_resume, resolve_selection
from yada.services.collection_service import CollectionService, create_collection_service
from yada.services.document_service import DocumentService, create_document_service
from yada.services.ingestion_service import IngestionService, create_ingestion_service
from yada.services.session_service import SessionService, create_session_service
from yada.settings import Settings


@dataclass(frozen=True, slots=True)
class Services:
    documents: DocumentService
    collections: CollectionService
    ingestion: IngestionService
    jobs: JobQueue
    statuses: ProcessingStatuses
    ingestion_requests: IngestionRequests
    sessions: SessionService
    investigations: Investigations
    models: ModelCatalogue


def create_services(settings: Settings) -> Services:
    return Services(
        create_document_service(settings),
        create_collection_service(settings),
        create_ingestion_service(settings),
        JobQueue(create_db_engine(settings)),
        ProcessingStatuses(create_db_engine(settings)),
        IngestionRequests(create_db_engine(settings)),
        create_session_service(settings),
        Investigations(
            create_db_engine(settings),
            lambda: check_agent_settings(settings),
            check_selection=lambda selection: resolve_selection(selection, settings),
            check_resume=lambda recorded, substitution: resolve_resume(recorded, substitution, settings),
        ),
        ModelCatalogue(settings, create_db_engine(settings)),
    )


def get_services(request: Request) -> Services:
    services: Services = request.app.state.services
    return services


ServicesDep = Annotated[Services, Depends(get_services)]
