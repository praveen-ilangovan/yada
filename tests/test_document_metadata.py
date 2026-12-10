"""What YADA keeps of a document's own metadata (ADR 0015): JSON values only, within the limit, never an error."""

import json
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

import yaml

from yada.document_metadata import METADATA_LIMIT, retained


def front_matter(source: str) -> Any:
    return yaml.safe_load(source)


def test_json_values_are_kept_as_they_are_names_and_structure_included() -> None:
    metadata = {"title": "Notes", "Pages": "3", "count": 3, "ratio": 0.5, "draft": False, "none": None,
                "dc:creator": "A. Author", "nested": {"tags": ["a", {"b": [1, 2]}]}}  # fmt: skip

    assert retained(metadata) == metadata


def test_yaml_values_json_has_no_type_for_are_written_in_their_yaml_text_form() -> None:
    loaded = front_matter(
        "day: 2024-01-05\n"
        "at: 2024-01-05T10:00:00+02:00\n"
        "utc: 2024-01-05T10:00:00Z\n"
        "naive: 2024-01-05 10:00:00\n"
        "blob: !!binary aGVsbG8=\n"
        "tags: !!set {b, a, c}\n"
        "nan: .nan\n"
        "inf: .inf\n"
        "minus_inf: -.inf\n"
    )

    assert retained(loaded) == {
        "day": "2024-01-05",
        "at": "2024-01-05T10:00:00+02:00",
        "utc": "2024-01-05T10:00:00+00:00",
        "naive": "2024-01-05T10:00:00",  # no offset is invented
        "blob": "aGVsbG8=",
        "tags": ["a", "b", "c"],  # a set has no order: a fixed one
        "nan": ".nan",
        "inf": ".inf",
        "minus_inf": "-.inf",
    }


def test_keys_that_are_not_text_are_written_as_text() -> None:
    loaded = front_matter("1: one\nnull: nothing\n2024-01-05: day\n1.5: half\n")

    assert retained(loaded) == {"1": "one", "null": "nothing", "2024-01-05": "day", "1.5": "half"}
    assert retained({True: "yes"}) == {"true": "yes"}  # not with 1 in YAML: there, true and 1 are one key


def test_keys_written_the_same_are_ambiguous_and_all_are_dropped() -> None:
    loaded = front_matter("1: number\n'1': text\ntitle: Notes\nnested: {2: a, '2': b, c: d}\n")

    assert retained(loaded) == {"title": "Notes", "nested": {"c": "d"}}


def test_values_that_cannot_be_represented_are_dropped_and_the_rest_kept() -> None:
    metadata = {"title": "Notes", "object": object(), "list": ["a", object()], "nested": {"x": object(), "y": 1}}

    # a list with an item that cannot be kept is dropped whole: dropping the item would shift the others
    assert retained(metadata) == {"title": "Notes", "nested": {"y": 1}}


def test_a_value_that_contains_itself_is_dropped() -> None:
    loaded = front_matter("title: Notes\nloop: &x [1, *x]\n")

    assert retained(loaded) == {"title": "Notes"}


def test_a_value_nested_too_deep_is_dropped() -> None:
    deep: Any = "bottom"
    for _ in range(100):
        deep = [deep]

    assert retained({"title": "Notes", "deep": deep}) == {"title": "Notes"}


def test_shared_values_are_kept_where_each_is_named() -> None:
    loaded = front_matter("base: &b {a: 1}\ncopy: *b\n")

    assert retained(loaded) == {"base": {"a": 1}, "copy": {"a": 1}}


def test_entries_past_the_limit_are_dropped_and_smaller_later_ones_still_kept() -> None:
    metadata = {"first": "x" * (METADATA_LIMIT // 2), "large": "y" * METADATA_LIMIT, "last": "z"}

    kept = retained(metadata)

    assert kept == {"first": metadata["first"], "last": "z"}


def test_what_is_kept_is_within_the_limit_as_json_writes_it() -> None:
    metadata = {f"key{i}": ["v" * 100, {"n": i, "at": date(2024, 1, 5)}] for i in range(2000)}

    kept = retained(metadata)

    assert 0 < len(kept) < len(metadata)
    assert len(json.dumps(kept)) <= METADATA_LIMIT
    assert len(json.dumps(kept)) > METADATA_LIMIT - 200  # filled up to the limit, not cut short


def test_alias_expansion_is_bounded_and_what_fits_is_kept() -> None:
    # ten levels of ten aliases each: 10^10 strings once expanded, from a few hundred bytes of YAML
    lines = ["a0: &a0 [" + ", ".join(["xxxxxxxxxx"] * 10) + "]"]
    lines += [f"a{n}: &a{n} [" + ", ".join([f"*a{n - 1}"] * 10) + "]" for n in range(1, 10)]

    kept = retained(front_matter("\n".join(lines)))

    assert list(kept) == ["a0", "a1", "a2"]  # a3 alone is past the limit; so is each after it
    assert len(json.dumps(kept)) <= METADATA_LIMIT


def test_anything_else_gives_no_metadata_rather_than_an_error() -> None:
    class Hostile(dict[str, Any]):
        def items(self) -> Any:
            raise RuntimeError("cannot be read")

    assert retained(Hostile(title="x")) == {}
    assert retained(["not", "a", "mapping"]) == {}
    assert retained(None) == {}
    assert retained({}) == {}


def test_aware_datetimes_keep_their_offset() -> None:
    at = datetime(2024, 1, 5, 10, tzinfo=timezone(timedelta(hours=-5)))

    assert retained({"at": at, "utc": at.astimezone(UTC)}) == {
        "at": "2024-01-05T10:00:00-05:00",
        "utc": "2024-01-05T15:00:00+00:00",
    }
