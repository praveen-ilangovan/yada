"""The pagination mechanism (ADR 0008): page requests are checked, not adjusted, and a page and its total are read
from one snapshot of the database."""

from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from yada.database import read_transaction
from yada.pagination import DEFAULT_LIMIT, MAX_LIMIT, InvalidPageError, Page, PageRequest


def test_a_page_request_defaults_to_the_first_page_of_50() -> None:
    assert (PageRequest().offset, PageRequest().limit) == (0, DEFAULT_LIMIT) == (0, 50)
    assert MAX_LIMIT == 200 and PageRequest(10, MAX_LIMIT).limit == 200


@pytest.mark.parametrize(("offset", "limit"), [(-1, 10), (0, 0), (0, MAX_LIMIT + 1)])
def test_a_page_request_out_of_range_is_refused(offset: int, limit: int) -> None:
    with pytest.raises(InvalidPageError):
        PageRequest(offset, limit)


def test_a_page_converts_its_items_all_at_once() -> None:
    converted: list[list[int]] = []

    def double(items: list[int]) -> list[int]:
        converted.append(items)
        return [item * 2 for item in items]

    assert Page.of([1, 2], 7, PageRequest(2, 2)).map(double) == Page([2, 4], 7, 2, 2)
    assert converted == [[1, 2]]


def test_reads_in_a_read_transaction_see_one_snapshot(engine: Engine, tmp_path: Path) -> None:
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE counted (x INTEGER)"))
        connection.execute(text("INSERT INTO counted VALUES (1)"))

    def write() -> None:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO counted VALUES (2)"))

    with read_transaction(engine) as session:
        before = session.exec(text("SELECT COUNT(*) FROM counted")).one()[0]  # type: ignore[call-overload]
        write()  # committed by another connection between the two reads
        after = session.exec(text("SELECT COUNT(*) FROM counted")).one()[0]  # type: ignore[call-overload]

    assert before == after == 1
    with engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM counted")).scalar() == 2
