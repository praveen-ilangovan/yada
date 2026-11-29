"""Tool results: shown whole with their key, and stubs when compaction leaves them out."""

from yada.agent.events import EventRead
from yada.agent.results import read_stub, stub, view

TEXT = "".join(f"line {n} [S{n}] " + "word " * 10 + "\n" for n in range(100))  # 6,000-odd characters


def test_a_result_is_shown_whole_with_its_key() -> None:
    assert view(3, "small") == "[E3] small"  # the key of a result: its event's reference
    assert view(7, TEXT) == f"[E7] {TEXT}"  # however long: whole


def test_a_left_out_result_is_replaced_by_its_key_and_a_short_description() -> None:
    assert stub(4, TEXT) == "[E4 left out: line 0 [S0] word word word word word word word word word word ]"
    assert stub(5, "x" * 500) == f"[E5 left out: {'x' * 159}…]"  # the start of its first line, no more


def test_a_left_out_read_is_replaced_by_which_event_and_characters_it_read() -> None:
    assert read_stub(EventRead("E5", 0, 900)) == "[read_event of E5, characters 0-900, left out]"
