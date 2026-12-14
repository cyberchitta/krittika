"""Score readings of the known-answer texts against `known/answers.json`.

The rules are those of `known/README.md`. An observation is found when the
reading has one of the same kind, in the same paragraph, whose words overlap
the expected words, with every expected attribute present and its value
containing, or contained in, the expected one, ignoring case. A relation is
found when one of the same kind joins observations whose words overlap the
expected endpoints; an expected grant endpoint is met by any grant.

    uv run python -m readings.score OUT/claude
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from readings.reading import Observation, Reading, Relation, collapse, parse
from readings.run import load
from readings.text import Text

KNOWN = Path(__file__).resolve().parent / "known"


@dataclass(frozen=True)
class Expected:
    kind: str
    raw: str
    paragraph: int
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ExpectedRelation:
    kind: str
    source: str
    target: str
    resolved: bool


@dataclass(frozen=True)
class Answers:
    observations: tuple[Expected, ...]
    relations: tuple[ExpectedRelation, ...]

    @staticmethod
    def create(doc: dict[str, list[dict[str, object]]]) -> Answers:
        return Answers(
            tuple(
                Expected(
                    kind=str(o["kind"]),
                    raw=str(o["raw"]),
                    paragraph=cast(int, o["paragraph"]),
                    attributes=tuple(cast(dict[str, str], o["attributes"]).items()),
                )
                for o in doc["observations"]
            ),
            tuple(
                ExpectedRelation(
                    kind=str(r["kind"]),
                    source=str(r["from_raw"]),
                    target=str(r["to_raw"]),
                    resolved=cast(bool, r["resolved"]),
                )
                for r in doc["relations"]
            ),
        )

    @property
    def grants(self) -> frozenset[str]:
        return frozenset(o.raw for o in self.observations if o.kind == "grant")


@dataclass(frozen=True)
class Score:
    found: int
    missed: tuple[str, ...]

    @property
    def total(self) -> int:
        return self.found + len(self.missed)


def _intervals(body: str, raw: str) -> list[tuple[int, int]]:
    return [(i, i + len(raw)) for i in range(len(body)) if body.startswith(raw, i)]


def overlaps(text: Text, paragraph: int, a: str, b: str) -> bool:
    """Whether some occurrence of `a` and some occurrence of `b` share a character in the paragraph."""
    body = text.body(paragraph) or ""
    return any(
        max(s1, s2) < min(e1, e2)
        for s1, e1 in _intervals(body, a)
        for s2, e2 in _intervals(body, b)
    )


def _agrees(got: str, want: str) -> bool:
    g, w = got.casefold(), want.casefold()
    return g in w or w in g


def _finds(text: Text, want: Expected, got: Observation) -> bool:
    attributes = dict(got.attributes)
    return (
        got.kind == want.kind
        and got.paragraph == want.paragraph
        and overlaps(text, want.paragraph, got.raw, want.raw)
        and all(
            k in attributes and _agrees(attributes[k], v) for k, v in want.attributes
        )
    )


def _meets(text: Text, answers: Answers, raw: str, got: Observation) -> bool:
    if raw in answers.grants:
        return got.kind == "grant"
    return overlaps(text, got.paragraph, got.raw, raw)


def _joins(
    text: Text,
    answers: Answers,
    want: ExpectedRelation,
    got: Relation,
    by_id: dict[str, Observation],
) -> bool:
    return (
        got.kind == want.kind
        and (got.resolved or not want.resolved)
        and _meets(text, answers, want.source, by_id[got.source])
        and _meets(text, answers, want.target, by_id[got.target])
    )


def score(text: Text, answers: Answers, given: Reading) -> Score:
    """Relations are scored once references are collapsed onto the names they stand for."""
    reading = collapse(given)
    by_id = {o.id: o for o in reading.observations}
    observations = [
        (
            f"{w.kind} {w.raw!r} ¶{w.paragraph}",
            any(_finds(text, w, g) for g in reading.observations),
        )
        for w in answers.observations
    ]
    relations = [
        (
            f"{w.kind} {w.source!r} → {w.target!r}",
            any(_joins(text, answers, w, g, by_id) for g in reading.relations),
        )
        for w in answers.relations
    ]
    results = observations + relations
    return Score(
        sum(ok for _, ok in results), tuple(label for label, ok in results if not ok)
    )


def main() -> None:
    folder = Path(sys.argv[1])
    answers = json.loads((KNOWN / "answers.json").read_text(encoding="utf-8"))
    scores = {name: _score(folder, name, answers[name]) for name in sorted(answers)}
    for name, s in scores.items():
        print(f"{name}: {s.found}/{s.total}")
        print("".join(f"  missed: {m}\n" for m in s.missed), end="")
    found, total = (
        sum(s.found for s in scores.values()),
        sum(s.total for s in scores.values()),
    )
    print(f"all: {found}/{total} ({found / total:.1%})")


def _score(folder: Path, name: str, doc: dict[str, list[dict[str, object]]]) -> Score:
    """A text with no accepted reading scores nothing."""
    text = Text.parse((KNOWN / f"{name}.txt").read_text(encoding="utf-8"))
    path = folder / f"{name}.json"
    if not path.exists():
        print(f"{name}: no accepted reading", file=sys.stderr)
        return score(text, Answers.create(doc), Reading((), ()))
    return score(
        text, Answers.create(doc), parse(json.dumps(load(path, text)["reading"]), text)
    )


if __name__ == "__main__":
    main()
