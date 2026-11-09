import pickle
from pathlib import Path

import pytest

from yada.errors import YadaError
from yada.features.parser.errors import (
    BufferLimitError,
    ParseError,
    SourceDecodingError,
    SourceIdentityError,
)

EXPECTED = "sha256:" + "a" * 64
ACTUAL = "sha256:" + "b" * 64
PATH = Path("/docs/book.md")

ERRORS = [
    SourceIdentityError(EXPECTED, ACTUAL, PATH),
    SourceDecodingError("invalid continuation byte", PATH, byte_offset=11, line=2),
    BufferLimitError(1_048_576, size=1_048_600, start_line=12, path=PATH),
]


def test_hierarchy() -> None:
    assert issubclass(ParseError, YadaError)
    assert issubclass(YadaError, Exception)
    for error in ERRORS:
        assert isinstance(error, ParseError)


@pytest.mark.parametrize(
    ("error", "attributes", "fragments"),
    [
        (
            ERRORS[0],
            {"expected": EXPECTED, "actual": ACTUAL, "path": PATH},
            [ACTUAL, EXPECTED, str(PATH)],
        ),
        (
            ERRORS[1],
            {"reason": "invalid continuation byte", "path": PATH, "byte_offset": 11, "line": 2},
            ["invalid continuation byte", "line 2", "byte offset 11", str(PATH)],
        ),
        (
            ERRORS[2],
            {"limit": 1_048_576, "size": 1_048_600, "start_line": 12, "path": PATH},
            ["line 12", "1,048,576-character", "1,048,600 characters", str(PATH)],
        ),
    ],
    ids=["identity", "decoding", "buffer-limit"],
)
def test_structured_attributes_and_message(
    error: ParseError, attributes: dict[str, object], fragments: list[str]
) -> None:
    for name, value in attributes.items():
        assert getattr(error, name) == value
    for fragment in fragments:
        assert fragment in str(error)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (SourceIdentityError(EXPECTED, ACTUAL), f"Source content has identity {ACTUAL}, but {EXPECTED} was recorded"),
        (SourceDecodingError("contains a NUL character"), "Cannot decode source: contains a NUL character"),
        (SourceDecodingError("unexpected end of data", byte_offset=16), "Cannot decode source: unexpected end of data (byte offset 16)"),
        (BufferLimitError(100), "A block exceeds the 100-character buffer limit"),
    ],
    ids=["identity", "decoding-reason-only", "decoding-offset-only", "buffer-limit-only"],
)
def test_optional_context_is_omitted_not_invented(error: ParseError, message: str) -> None:
    assert str(error) == message


@pytest.mark.parametrize("error", ERRORS, ids=["identity", "decoding", "buffer-limit"])
def test_errors_survive_pickling(error: ParseError) -> None:
    """Needed if parsing ever runs in worker processes."""
    restored = pickle.loads(pickle.dumps(error))

    assert type(restored) is type(error)
    assert vars(restored) == vars(error)
    assert str(restored) == str(error)


def test_wrapped_low_level_failure_is_kept_as_cause() -> None:
    data = b"# Caf\xe9\n"
    with pytest.raises(SourceDecodingError) as caught:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SourceDecodingError(exc.reason, byte_offset=exc.start, line=1) from exc

    assert isinstance(caught.value.__cause__, UnicodeDecodeError)
    assert caught.value.byte_offset == 5
