"""YADA IDs: the format other components rely on."""

import re

from yada.ids import new_id


def test_new_ids_are_distinct_lowercase_alphanumeric_strings() -> None:
    ids = [new_id() for _ in range(1000)]

    assert all(re.fullmatch(r"[0-9a-z]{21}", value) for value in ids)
    assert len(set(ids)) == len(ids)
