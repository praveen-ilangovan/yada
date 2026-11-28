"""Tool results (AL-02): views within a share, and stubs."""

import math

import pytest

from yada.agent.events import EventRead
from yada.agent.results import fit, read_stub, stub, view

TEXT = "".join(f"line {n} [S{n}] " + "word " * 10 + "\n" for n in range(100))  # 6,000-odd characters


def test_a_result_within_its_share_is_shown_whole_with_its_key() -> None:
    assert fit(3, "small", 256) is None
    assert view(3, "small", None) == "[E3] small"  # the key of a result: its event's reference


@pytest.mark.parametrize("calibration", [1.0, 1.3])
def test_a_larger_result_is_cut_at_a_line_end_within_its_share_and_says_where_it_continues(calibration: float) -> None:
    shown = fit(7, TEXT, 500, calibration)

    assert shown is not None and TEXT[shown] == "\n"  # at a line end
    text = view(7, TEXT, shown)
    assert round(math.ceil(len(text) / 4) * calibration) <= 500  # within the share, as the context estimates it
    assert text.startswith("[E7] line 0 [S0] ") and TEXT[:shown] in text
    assert text.endswith(f"\n([E7] continues at character {shown} of {len(TEXT)})")  # a fact, no instruction


def test_a_left_out_result_is_replaced_by_its_key_and_a_short_description() -> None:
    assert stub(4, TEXT) == "[E4 left out: line 0 [S0] word word word word word word word word word word ]"
    assert stub(5, "x" * 500) == f"[E5 left out: {'x' * 159}…]"  # the start of its first line, no more


def test_a_left_out_read_is_replaced_by_which_event_and_characters_it_read() -> None:
    assert read_stub(EventRead("E5", 0, 900)) == "[read_event of E5, characters 0-900, left out]"
