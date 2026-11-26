"""Embed the Markdown, DOCX and PDF corpora's FEUs with the configured embedding provider, end to end.

Every document is ingested and parsed into a fresh temporary database (PDF from the research's
stored region predictions unless ``--model``), then embedded with ``EmbeddingService`` built
from YADA's settings (provider, model, dimensions, budget, ...: e.g. ``YADA_EMBEDDING_MODEL``).
The provider must be running and have the model; nothing is downloaded.

Checks (failures make the script exit 1):

1. every document's units are embedded, in order, one vector each: the units are exactly those
   ``UnitService`` builds;
2. every vector has the model's dimensions and finite numbers;
3. all documents were embedded under one spec, naming the model's revision;
4. the vectors are stored: read back without the provider they are the same, and embedding the
   document again reuses them instead of embedding anything.

Reports vector norms (for information: whether a model normalizes is its own business) and
throughput.

    uv run python eval/embed_corpus.py [--model]
"""

import argparse
import math
import os
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from alembic import command
from alembic.config import Config
from inspect_units import documents

from yada.database import create_db_engine
from yada.embeddings import Embedder, EmbeddingModel, create_embedder
from yada.models import SourceType
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import DocumentService
from yada.services.embedding_service import EmbeddingService
from yada.services.unit_service import UnitService
from yada.settings import PROJECT_ROOT, Settings


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--model", action="store_true", help="run PP-DocLayoutV3 instead of the stored regions")
    options = arguments.parse_args()

    settings = Settings()
    data = Path(tempfile.mkdtemp(prefix="yada-embed-"))
    url = f"sqlite:///{data / 'yada.db'}"
    os.environ["YADA_DATABASE_URL"] = url  # the migrations read YADA's settings
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=url, data_dir=data))
    repository, blocks = DocumentRepository(engine), BlockRepository(engine)
    storage = LocalDocumentStorage(data / "documents")
    embedder = create_embedder(settings)
    vectors = EmbeddingRepository(engine)
    model = embedder.model()
    print(f"{model.provider} {model.name} @ {model.revision[:12]}: {model.dimensions} dimensions, {model.properties}")

    failures: list[str] = []
    specs: Counter[str] = Counter()
    norms: list[float] = []
    total_units = total_seconds = 0.0
    for key, path, _, parser in documents(options.model):
        service = DocumentService(repository, blocks, storage, lambda _, p=parser: p)
        document_id = service.ingest(str(path), SourceType.FILE)
        service.parse(document_id)
        units = UnitService(service, UnitRepository(engine), settings.unit_token_budget)
        units.generate(document_id)
        embedding = EmbeddingService(
            units,
            embedder,
            vectors,
            document_instruction=settings.embedding_document_instruction,
        )
        start = time.perf_counter()
        embedded = embedding.embed_document(document_id)
        seconds = time.perf_counter() - start

        expected = units.build(document_id)  # what the rules give: the stored units must be exactly these
        if [(entry.unit_id, entry.position) for entry in embedded.units] != [(u.id, u.position) for u in expected]:
            failures.append(f"{key}: the embedded units are not the document's units, in order")
        for entry in embedded.units:
            vector = entry.vector
            if len(vector) != embedded.spec.model.dimensions or not all(math.isfinite(x) for x in vector):
                failures.append(f"{key} unit {entry.position}: a bad vector")
            norms.append(math.sqrt(sum(x * x for x in vector)))
        if embedded.spec.model.revision != model.revision:
            failures.append(f"{key}: embedded with revision {embedded.spec.model.revision[:12]}")
        if embedding.get_embeddings(document_id, embedded.spec.id) != embedded:
            failures.append(f"{key}: the stored vectors are not the ones embedded")
        counting = _Counting(embedder)
        again = EmbeddingService(
            units,
            counting,
            vectors,
            document_instruction=settings.embedding_document_instruction,
        )
        if again.embed_document(document_id) != embedded or counting.texts:
            failures.append(f"{key}: embedding again did not reuse the stored vectors")
        specs[embedded.spec.id] += 1
        total_units += len(embedded.units)
        total_seconds += seconds
        print(f"{key}: {len(embedded.units):,} units in {seconds:.1f} s; spec {embedded.spec.id}", flush=True)

    if len(specs) != 1:
        failures.append(f"documents were embedded under {len(specs)} specs: {dict(specs)}")
    print(
        f"\n{int(total_units):,} units in {total_seconds:.0f} s ({total_units / total_seconds:.1f} units/s); "
        f"vector norms {min(norms):.4f} to {max(norms):.4f}"
    )
    print("\n".join(failures) if failures else "all checks passed")
    return 1 if failures else 0


class _Counting:
    """An embedder that counts the texts it is asked to embed."""

    def __init__(self, embedder: Embedder) -> None:
        self._embedder = embedder
        self.texts = 0

    def model(self) -> EmbeddingModel:
        return self._embedder.model()

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        self.texts += len(texts)
        return self._embedder.embed(texts)


if __name__ == "__main__":
    sys.exit(main())
