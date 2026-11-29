"""The final answer: the model's reply without tool calls, and how its citations are validated.

The model investigates with its tools; a reply with no tool calls that has text and was not cut off at the output
limit is the turn's final answer. There is no submission tool and no structured answer: the harness takes the reply
as it is and, deterministically, without asking the model anything more:

- **extracts its citations** (``citations``): the FEU or block keys (``S#``) written in square brackets or in
  parentheses, alone or grouped: ``[S3]``, ``[S3, S7]``, ``(S3)``, ``(S3, S7)`` (``【S3】`` is read the same way), in
  order of first citation. A group may also name other keys (``[D2, S3]``): only its ``S#`` keys are citations. A
  group holds keys only, apart by commas or semicolons: ``(see S3)`` or a key in running text is not a citation;
- **validates them** (``check``): a citation resolves when its key names an FEU or a block shown in the session and
  what it names can be resolved (document, section, pages). The answer is:

  - ``valid``: it cites, and every citation resolves;
  - ``partially_valid``: some citations resolve, some do not;
  - ``unverifiable``: none resolves, or it cites nothing.

  Each citation that does not resolve, and an answer that cites nothing, is a warning, stated as a fact.

Validation never discards, changes or suppresses the answer: the answer is kept exactly as the model gave it, with
the citations that resolved (its sources) and the warnings. It checks that the cited evidence exists and was shown,
not that it supports the answer.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum


class Validation(StrEnum):
    """How the final answer's citations check out (apart from how the run ended)."""

    VALID = "valid"
    """It cites, and every citation resolves."""
    PARTIALLY_VALID = "partially_valid"
    """Some citations resolve, some do not."""
    UNVERIFIABLE = "unverifiable"
    """No citation resolves, or it cites nothing."""


_GROUP = re.compile(
    r"\[\s*(?P<square>{keys})\s*\]|\(\s*(?P<round>{keys})\s*\)|【\s*(?P<lenticular>{keys})\s*】".format(
        keys=r"[A-Z]\d+(?:\s*[,;]\s*[A-Z]\d+)*"
    )
)
"""Keys in square brackets, parentheses or lenticular brackets, each pair matched: one, or several apart by commas (or
semicolons)."""
_CITATION = re.compile(r"S\d+")
NO_CITATIONS = "the answer cites no FEU or block keys (S#)"


def citations(answer: str) -> tuple[str, ...]:
    """The FEU or block keys ``answer`` cites in square brackets or parentheses, in order of first citation."""
    groups = (next(g for g in match.groups() if g is not None) for match in _GROUP.finditer(answer))
    keys = (key.strip() for group in groups for key in re.split(r"[,;]", group))
    return tuple(dict.fromkeys(key for key in keys if _CITATION.fullmatch(key)))


@dataclass(frozen=True, slots=True)
class Checked:
    """The citations' validation: which resolved (``sources``, in order of first citation), the status, and why any
    did not."""

    sources: tuple[str, ...]
    validation: Validation
    warnings: tuple[str, ...]


def check(keys: Sequence[str], resolve: Callable[[str], str | None]) -> Checked:
    """Validate the citations ``keys``. ``resolve`` resolves one: ``None`` when it does, else why it does not."""
    sources: list[str] = []
    warnings: list[str] = []
    for key in dict.fromkeys(keys):
        problem = resolve(key)
        if problem is None:
            sources.append(key)
        else:
            warnings.append(problem)
    if not keys:
        warnings.append(NO_CITATIONS)
    if sources and not warnings:
        validation = Validation.VALID
    elif sources:
        validation = Validation.PARTIALLY_VALID
    else:
        validation = Validation.UNVERIFIABLE
    return Checked(tuple(sources), validation, tuple(warnings))
