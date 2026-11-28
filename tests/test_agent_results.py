"""Tool results (AL-02): views within a share, stubs, and ``read_result`` over the session's stored results."""

import math

import pytest

from yada.agent.events import ResultRead, ToolFinished, ToolStarted
from yada.agent.refs import RefChanges
from yada.agent.results import READ_RESULT, ResultError, fit, part, positions, read, stored, stub, view
from yada.llm import ToolCall

TEXT = "".join(f"line {n} [S{n}] " + "word " * 10 + "\n" for n in range(100))  # 6,000-odd characters


def finished(call_id: str, content: str) -> list[ToolStarted | ToolFinished]:
    return [
        ToolStarted(ToolCall(call_id, "lookup", {"passage": call_id})),
        ToolFinished(call_id, content, False, RefChanges()),
    ]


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
    unseen = len(TEXT) - shown
    assert text.endswith(
        f"\n([E7] continues: {unseen} of its {len(TEXT)} characters are not shown yet. "
        'To read on: read_result {"result": "E7", "next": true})'
    )


def test_a_left_out_result_is_replaced_by_its_key_and_a_short_description() -> None:
    assert stub(4, TEXT) == "[E4 left out: line 0 [S0] word word word word word word word word word word ]"
    assert stub(5, "x" * 500) == f"[E5 left out: {'x' * 159}…]"  # the start of its first line, no more


def test_results_are_keyed_by_their_events_across_the_sessions_turns_reads_taking_no_key() -> None:
    reading: list[ToolStarted | ToolFinished] = [
        ToolStarted(ToolCall("r", READ_RESULT, {"result": "E2"})),
        ToolFinished("r", "", False, RefChanges(), read=ResultRead("E2", 0, 5)),
    ]
    results = stored([finished("a", "first"), reading, finished("b", "second") + finished("c", "third")])

    # E1 a's call, E2 its result; E3-E4 the read (no key); E5 b's call, E6 its result; E7 c's call, E8 its result
    assert [(k, r.finished.content, r.call.name if r.call else None) for k, r in results.items()] == [
        ("E2", "first", "lookup"), ("E6", "second", "lookup"), ("E8", "third", "lookup"),
    ]  # fmt: skip


def test_read_result_reads_from_the_beginning_or_on_from_where_the_result_was_last_shown() -> None:
    results = stored([finished("a", TEXT)])

    again = read({"result": "E2"}, results, {"E2": 3000}, 400)
    first = read({"result": "E2", "next": True}, results, {"E2": 3000}, 400)
    rest = read({"result": "[E2]", "next": "true"}, results, {"E2": first.end}, 10_000)

    assert again.start == 0 and first.start == 3000  # without next: its beginning; with: on from where it was
    shown = part(results["E2"], first)
    assert shown.startswith(
        f'read_result [E2] (lookup {{"passage": "a"}}): characters 3000-{first.end} of {len(TEXT)}\n'
    )
    assert shown.endswith('To read on: read_result {"result": "E2", "next": true})') and TEXT[first.end] == "\n"
    assert math.ceil(len(shown) / 4) <= 400  # within its share
    assert rest == ResultRead("E2", first.end, len(TEXT))
    assert part(results["E2"], rest).endswith(f"{TEXT[first.end :]}\n(end of [E2])")


def test_where_a_result_was_last_shown_is_kept_by_the_log_its_own_view_then_each_part_read() -> None:
    reading: list[ToolStarted | ToolFinished] = [
        ToolStarted(ToolCall("r", READ_RESULT, {"result": "E2"})),
        ToolFinished("r", "", False, RefChanges(), read=ResultRead("E2", 0, 900)),
    ]
    cut: list[ToolStarted | ToolFinished] = [
        ToolStarted(ToolCall("b", "lookup", {})),
        ToolFinished("b", TEXT, False, RefChanges(), shown=1200),
    ]

    assert positions([finished("a", TEXT), cut]) == {"E2": len(TEXT), "E4": 1200}  # shown whole; shown in part
    assert positions([finished("a", TEXT), reading, cut]) == {"E2": 900, "E6": 1200}  # read again from the start


def test_a_read_with_no_room_reads_nothing_rather_than_more_than_there_is() -> None:
    at = {"E2": 100}
    assert read({"result": "E2", "next": True}, stored([finished("a", TEXT)]), at, 0) == ResultRead("E2", 100, 100)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"result": "E1"}, "there is no result E1: the results are E2"),  # E1: an event, but no result
        (
            {"result": "S1"},
            r"S1 is not a result: read_result reads tool results, whose keys are E# .* use read_section",
        ),
        ({"result": "x"}, r"'result' must be a result key \(E#\)"),
        ({"result": "E2", "next": True}, r"\[E2\] has nothing more: you have been shown it to its end"),
        ({"result": "E2", "next": "soon"}, "'next' must be true or false"),
        ({"result": "E2", "start": 2}, "has no argument 'start'"),
    ],
)
def test_a_mistaken_read_result_call_is_explained(arguments: dict[str, object], message: str) -> None:
    with pytest.raises(ResultError, match=message):
        read(arguments, stored([finished("a", TEXT)]), {"E2": len(TEXT)}, 400)
