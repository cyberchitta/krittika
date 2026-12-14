"""A reader's output for one text, parsed only if it passes every mechanical check.

A reading that fails is refused with every problem found, never repaired.
"""

import json
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import cast

from jsonschema import Draft202012Validator, ValidationError

from readings.text import Text

SCHEMA = Path(__file__).resolve().parent / "schema.json"

type Json = dict[str, object]


@dataclass(frozen=True)
class Observation:
    id: str
    kind: str
    raw: str
    paragraph: int
    attributes: tuple[tuple[str, str], ...]
    """Key and value pairs; a key the text gives several values for appears once per value."""

    def values(self, key: str) -> tuple[str, ...]:
        return tuple(v for k, v in self.attributes if k == key)


@dataclass(frozen=True)
class Relation:
    kind: str
    source: str
    target: str
    raw: str
    paragraph: int
    resolved: bool
    note: str


@dataclass(frozen=True)
class Reading:
    observations: tuple[Observation, ...]
    relations: tuple[Relation, ...]


class Refused(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))


def parse(source: str, text: Text) -> Reading:
    """The reading in `source`, a JSON document, checked against `text`."""
    try:
        loaded = json.loads(source)
    except json.JSONDecodeError as e:
        raise Refused([f"not JSON: {e}"]) from e
    # jsonschema types its errors as Any; each is a ValidationError.
    errors: list[ValidationError] = list(_validator().iter_errors(loaded))  # pyright: ignore[reportUnknownMemberType]
    schema = [
        f"schema: {'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
        for e in errors
    ]
    if schema:
        raise Refused(schema)
    reading = _build(cast(Json, loaded))
    problems = _identity(reading) + _verbatim(reading, text)
    if problems:
        raise Refused(problems)
    return reading


def _build(doc: Json) -> Reading:
    observations = cast(list[Json], doc["observations"])
    relations = cast(list[Json], doc["relations"])
    return Reading(
        tuple(
            Observation(
                id=cast(str, o["id"]),
                kind=cast(str, o["kind"]),
                raw=cast(str, o["raw"]),
                paragraph=cast(int, o["paragraph"]),
                attributes=_pairs(cast(dict[str, str | list[str]], o["attributes"])),
            )
            for o in observations
        ),
        tuple(
            Relation(
                kind=cast(str, r["kind"]),
                source=cast(str, r["from"]),
                target=cast(str, r["to"]),
                raw=cast(str, r["raw"]),
                paragraph=cast(int, r["paragraph"]),
                resolved=cast(bool, r["resolved"]),
                note=cast(str, r.get("note", "")),
            )
            for r in relations
        ),
    )


def _pairs(attributes: dict[str, str | list[str]]) -> tuple[tuple[str, str], ...]:
    return tuple(
        sorted(
            (k, v)
            for k, given in attributes.items()
            for v in ([given] if isinstance(given, str) else given)
        )
    )


def _identity(reading: Reading) -> list[str]:
    counts = Counter(o.id for o in reading.observations)
    ids = frozenset(counts)
    return [
        f"observation id {i} used {n} times" for i, n in counts.items() if n > 1
    ] + [
        f"relation {n} ({r.kind}): {end} {i} names no observation"
        for n, r in enumerate(reading.relations, start=1)
        for end, i in (("from", r.source), ("to", r.target))
        if i not in ids
    ]


def _verbatim(reading: Reading, text: Text) -> list[str]:
    cited = [(o.id, o.raw, o.paragraph) for o in reading.observations] + [
        (f"relation {n}", r.raw, r.paragraph)
        for n, r in enumerate(reading.relations, start=1)
    ]
    return [
        _misquote(who, raw, number, text.body(number))
        for who, raw, number in cited
        if (body := text.body(number)) is None or raw not in body
    ]


def _misquote(who: str, raw: str, number: int, body: str | None) -> str:
    if body is None:
        return f"{who}: paragraph {number} does not exist"
    return f"{who}: {raw!r} is not in paragraph {number}"


def collapse(reading: Reading) -> Reading:
    """Relations moved off pronouns and references onto the names they stand for.

    Each end of a relation follows `refers_to` to the observations that refer
    to nothing further; a reference to several fans out to each. A relation
    whose end moved is resolved. The `refers_to` relations stay as they are:
    they are the claim a reader made.
    """
    targets: dict[str, list[str]] = {}
    for r in reading.relations:
        if r.kind == "refers_to":
            targets.setdefault(r.source, []).append(r.target)
    moved = [
        replace(
            r, source=s, target=t, resolved=r.resolved or (s, t) != (r.source, r.target)
        )
        for r in reading.relations
        for s in (_ends(r.source, targets) if r.kind != "refers_to" else (r.source,))
        for t in (_ends(r.target, targets) if r.kind != "refers_to" else (r.target,))
    ]
    return replace(reading, relations=tuple(moved))


def _ends(start: str, targets: dict[str, list[str]]) -> tuple[str, ...]:
    """The observations a chain of references from `start` ends at: those that refer to nothing.

    A cycle with no such end leaves `start` where it is.
    """
    seen: set[str] = set()
    ends: list[str] = []
    stack = [start]
    while stack:
        here = stack.pop()
        if here in seen:
            continue
        seen.add(here)
        if here in targets:
            stack.extend(reversed(targets[here]))
        else:
            ends.append(here)
    return tuple(ends) or (start,)
