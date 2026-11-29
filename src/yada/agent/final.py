"""The final answer: the model's reply without tool calls, and how its citations are validated.

The model investigates with its tools; a reply with no tool calls that has text and was not cut off at the output
limit is the turn's final answer. There is no submission tool and no structured answer: the harness takes the reply
as it is and, deterministically, without asking the model anything more:

- **extracts its citations** (``citations``): the FEU or block keys (``S#``) written in square brackets or in
  parentheses, alone, grouped or as ranges: ``[S3]``, ``[S3, S7]``, ``[S3-S5]``, ``(S3; S5-S7)`` (``【S3】`` is read
  the same way), in order of first citation. Only ``S#`` keys are citations. A range (``S3-S5``, or ``S3-5``; with a
  hyphen or an en or em dash) cites every key from its first to its last, however many; it is kept as one citation,
  as written (``S3-S5``). Members of a group are apart by commas or semicolons and are read one by one, so a member
  that is not a citation never costs the group its others. A group is a citation when one of its members starts like
  an ``S#`` key (``S3``, ``S3-S5``, ``S2a``); its other members are then:

  - malformed: a member starting like an ``S#`` key that is not one or a range (``S2a``, ``S5-S3``), or with an
    ``S#`` key among words (``see S9``): reported;
  - anything else, other kinds of keys included (``D2``, ``H4``): ignored.

  Any other bracket pair (``(see S3)``, ``(D2)``), and a key in running text, are not citations, and nothing is
  reported;
- **validates them** (``check``): a key resolves when it names an FEU or a block shown in the session and what it
  names can be resolved (document, section, pages). A range is checked against the keys shown: those it covers are
  resolved one by one, and those it covers that were never shown are one warning, with their number. The answer is:

  - ``valid``: it cites, and every citation resolves;
  - ``partially_valid``: some citations resolve, some do not;
  - ``unverifiable``: none resolves, or it cites nothing.

  Each key that does not resolve, a range covering keys never shown, each malformed member, and an answer that cites
  nothing, is a warning, stated as a fact; a malformed member counts as a citation that does not resolve.

Validation never discards, changes or suppresses the answer: the answer is kept exactly as the model gave it, with
the citations that resolved (its sources) and the warnings. It checks that the cited evidence exists and was shown,
not that it supports the answer.
"""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Iterable, Sequence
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


_GROUP = re.compile(r"\[(?P<square>[^\[\]\n]*)\]|\((?P<round>[^()\n]*)\)|【(?P<lenticular>[^【】\n]*)】")
"""A pair of square brackets, parentheses or lenticular brackets on one line, and what it holds."""
_KEY = re.compile(r"S(?P<number>\d+)")
_RANGE = re.compile(r"S(?P<first>\d+)\s*[-\u2010\u2011\u2013\u2014\u2212]\s*S?(?P<last>\d+)")
_KEYLIKE = re.compile(r"S\d")
"""How a member starts when it is meant as an ``S#`` key or range."""
_KEY_IN_WORDS = re.compile(r"\bS\d+\b")
_PAIRS = {("[", "]"), ("(", ")"), ("【", "】")}
NO_CITATIONS = "the answer cites no FEU or block keys (S#)"


@dataclass(frozen=True, slots=True)
class Cited:
    """What an answer cites, in order of first citation: ``S#`` keys and ranges (``S3-S5``, as one citation); and the
    malformed members reported, each stated as a fact."""

    citations: tuple[str, ...]
    reported: tuple[str, ...] = ()


def citations(answer: str) -> Cited:
    """The ``S#`` keys and ranges ``answer`` cites in square brackets or parentheses, in order of first citation; and
    the malformed members reported."""
    cited: list[str] = []
    reported: list[str] = []
    for match in _GROUP.finditer(answer):
        group = next(g for g in match.groups() if g is not None)
        members = [_unwrapped(member) for member in re.split(r"[,;]", group)]
        if not any(_KEYLIKE.match(m) for m in members):
            continue  # not a citation: words, other keys, or a key among words (``(see S3)``)
        for member in members:
            citation, problem = _member(member)
            if citation is not None:
                cited.append(citation)
            if problem is not None:
                reported.append(problem)
    return Cited(tuple(dict.fromkeys(cited)), tuple(dict.fromkeys(reported)))


def _unwrapped(member: str) -> str:
    """A member without the space around it, or a matched pair of brackets around it (``[S1, 【S2】]``)."""
    member = member.strip()
    while len(member) > 1 and (member[0], member[-1]) in _PAIRS:
        member = member[1:-1].strip()
    return member


def _member(member: str) -> tuple[str | None, str | None]:
    """One member of a citation group: the citation it is (a key, or a range as ``S<first>-S<last>``), and what is
    reported about it."""
    if _KEY.fullmatch(member):
        return member, None
    if (span := _RANGE.fullmatch(member)) is not None:
        first, last = int(span["first"]), int(span["last"])
        if last <= first:
            return None, f"{member} is not a range: it must run from a lower key to a higher one"
        return f"S{first}-S{last}", None
    if _KEYLIKE.match(member) or _KEY_IN_WORDS.search(member):
        return None, f"{member!r} is not a citation key or range"
    return None, None  # anything else, other kinds of keys included


def _span(citation: str) -> tuple[int, int] | None:
    """A range citation's first and last numbers; ``None`` for a key."""
    if (span := _RANGE.fullmatch(citation)) is None:
        return None
    return int(span["first"]), int(span["last"])


@dataclass(frozen=True, slots=True)
class Checked:
    """The citations' validation: which resolved (``sources``, in order of first citation), the status, and why any
    did not."""

    sources: tuple[str, ...]
    validation: Validation
    warnings: tuple[str, ...]


def check(
    citations: Sequence[str],
    resolve: Callable[[str], str | None],
    reported: Sequence[str] = (),
    shown: Iterable[str] = (),
) -> Checked:
    """Validate ``citations`` (keys, and ranges ``S<first>-S<last>``). ``resolve`` resolves one key: ``None`` when it
    does, else why it does not. ``shown``: the ``S#`` keys shown in the session, against which a range is checked (in
    time proportional to their number, not the range's size). ``reported``: the extraction's malformed members
    (``Cited.reported``), each a warning and a citation that does not resolve."""
    numbers = sorted({int(m["number"]) for key in shown if (m := _KEY.fullmatch(key)) is not None})
    resolved: dict[str, None] = {}
    warnings: dict[str, None] = {}
    for citation in dict.fromkeys(citations):
        span = _span(citation)
        if span is None:
            keys: Sequence[str] = (citation,)
        else:
            first, last = span
            covered = numbers[bisect_left(numbers, first) : bisect_right(numbers, last)]
            keys = [f"S{n}" for n in covered]
            unshown = last - first + 1 - len(covered)
            if unshown:
                warnings[
                    f"{citation}: {unshown:,} of its {last - first + 1:,} keys were never shown in this session"
                ] = None
        for key in keys:
            problem = resolve(key)
            if problem is None:
                resolved[key] = None
            else:
                warnings[problem] = None
    warnings.update(dict.fromkeys(reported))
    if not citations:
        warnings[NO_CITATIONS] = None
    sources = tuple(resolved)
    if sources and not warnings:
        validation = Validation.VALID
    elif sources:
        validation = Validation.PARTIALLY_VALID
    else:
        validation = Validation.UNVERIFIABLE
    return Checked(sources, validation, tuple(warnings))
