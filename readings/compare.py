"""Align several readings of one text and sort what they say into groups.

Observations are aligned by kind and by where their words stand: the same
paragraph and overlapping spans. Never by name: two readers' "Droṇaśarman"
in one paragraph are the same observation only if they quote the same place
in it.

    uv run python -m readings.compare OUT

compares a batch: every reader directory in OUT, each text that two or more
readers have an accepted reading of. The directory `rules` holds the rules'
readings; every other reader is an agent.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from readings.reading import Observation, Reading, Relation, collapse, parse
from readings.run import load, source
from readings.text import Text

RULES = "rules"


class Group(StrEnum):
    AGREED = "agreed"
    DISAGREED = "disagreed"
    SOME_AGENTS = "some agents only"
    RULES_ONLY = "rules only"


@dataclass(frozen=True)
class Span:
    paragraph: int
    start: int
    end: int

    def overlap(self, other: Span) -> int:
        if self.paragraph != other.paragraph:
            return 0
        return max(0, min(self.end, other.end) - max(self.start, other.start))

    def closeness(self, other: Span) -> float:
        """Shared characters over the extent the two cover: 1 for the same words, less for a span that merely contains the other."""
        shared = self.overlap(other)
        if not shared:
            return 0.0
        return shared / (max(self.end, other.end) - min(self.start, other.start))


@dataclass(frozen=True)
class Reader:
    name: str
    reading: Reading
    agent: bool


@dataclass(frozen=True)
class Member:
    reader: str
    observation: Observation
    span: Span


@dataclass(frozen=True)
class Item:
    """One observation as the readers found it, and its group."""

    kind: str
    members: tuple[Member, ...]
    group: Group
    conflicts: tuple[str, ...]
    one_sided: tuple[str, ...]

    @property
    def key(self) -> tuple[int, str, str]:
        """Paragraph, words and kind: the key a ruling on this item is filed under."""
        first = self.members[0].observation
        return (first.paragraph, first.raw, self.kind)


@dataclass(frozen=True)
class RelationItem:
    kind: str
    source: int
    target: int
    by: tuple[tuple[str, Relation], ...]
    group: Group


@dataclass(frozen=True)
class Comparison:
    items: tuple[Item, ...]
    relations: tuple[RelationItem, ...]


def compare(text: Text, readers: list[Reader]) -> Comparison:
    """Every reading must already have passed `reading.parse` against `text`.

    Relations are compared once references are collapsed onto the names they
    stand for, so a reader who relates "He" and one who relates the name agree.
    """
    readers = [replace(r, reading=collapse(r.reading)) for r in readers]
    clusters = _cluster([_spans(r.name, r.reading, text) for r in readers])
    agents = frozenset(r.name for r in readers if r.agent)
    items = tuple(_item(c, agents) for c in clusters)
    where = {(m.reader, m.observation.id): n for n, c in enumerate(clusters) for m in c}
    return Comparison(items, _relations(readers, where, agents))


def _spans(name: str, reading: Reading, text: Text) -> list[Member]:
    """Each observation at its occurrence of its words: the k-th of a kind and wording takes the k-th."""
    seen: Counter[tuple[int, str, str]] = Counter()
    members: list[Member] = []
    for o in reading.observations:
        body = text.body(o.paragraph) or ""
        starts = _occurrences(body, o.raw)
        k = seen[(o.paragraph, o.kind, o.raw)]
        seen[(o.paragraph, o.kind, o.raw)] += 1
        start = starts[min(k, len(starts) - 1)]
        members.append(Member(name, o, Span(o.paragraph, start, start + len(o.raw))))
    return members


def _occurrences(body: str, raw: str) -> list[int]:
    return [i for i in range(len(body)) if body.startswith(raw, i)]


def _cluster(readers: list[list[Member]]) -> list[list[Member]]:
    """Each reader's observations joined one-to-one to the clusters before it, closest spans first."""
    clusters: list[list[Member]] = []
    for named in readers:
        pairs = sorted(
            (
                (-score, n, c)
                for n, m in enumerate(named)
                for c, cluster in enumerate(clusters)
                if (score := _fit(m, cluster)) > 0
            )
        )
        taken: dict[int, int] = {}
        for _, n, c in pairs:
            if n not in taken and c not in taken.values():
                taken[n] = c
        for n, c in taken.items():
            clusters[c].append(named[n])
        clusters.extend([m] for n, m in enumerate(named) if n not in taken)
    return clusters


def _fit(member: Member, cluster: list[Member]) -> float:
    if cluster[0].observation.kind != member.observation.kind:
        return 0.0
    return max(member.span.closeness(m.span) for m in cluster)


def _item(cluster: list[Member], agents: frozenset[str]) -> Item:
    present = [m for m in cluster if m.reader in agents]
    keys = sorted({k for m in present for k, _ in m.observation.attributes})
    given = {k: [m.observation.values(k) for m in present] for k in keys}
    conflicts = tuple(k for k in keys if _conflict([v for v in given[k] if v]))
    one_sided = tuple(
        k for k in keys if len(present) > 1 and any(not v for v in given[k])
    )
    return Item(
        kind=cluster[0].observation.kind,
        members=tuple(cluster),
        group=_group(len(present), len(agents), bool(conflicts or one_sided)),
        conflicts=conflicts,
        one_sided=one_sided,
    )


def _conflict(readers: list[tuple[str, ...]]) -> bool:
    """Whether some reader gives a value that matches none of another reader's, by containment."""
    norm = [[" ".join(v.casefold().split()) for v in vs] for vs in readers]
    return any(
        not any(a in b or b in a for b in other)
        for mine in norm
        for other in norm
        for a in mine
    )


def _group(present: int, agents: int, differs: bool) -> Group:
    if present == 0:
        return Group.RULES_ONLY
    if present < agents:
        return Group.SOME_AGENTS
    return Group.DISAGREED if differs else Group.AGREED


def _relations(
    readers: list[Reader], where: dict[tuple[str, str], int], agents: frozenset[str]
) -> tuple[RelationItem, ...]:
    keyed: dict[tuple[str, int, int], list[tuple[str, Relation]]] = {}
    for reader in readers:
        for r in reader.reading.relations:
            key = (
                r.kind,
                where[(reader.name, r.source)],
                where[(reader.name, r.target)],
            )
            keyed.setdefault(key, []).append((reader.name, r))
    return tuple(
        RelationItem(kind, source, target, tuple(by), _relation_group(by, agents))
        for (kind, source, target), by in keyed.items()
    )


def _relation_group(by: list[tuple[str, Relation]], agents: frozenset[str]) -> Group:
    present = [r for name, r in by if name in agents]
    differs = len({r.resolved for r in present}) > 1
    return _group(len({n for n, _ in by if n in agents}), len(agents), differs)


@dataclass(frozen=True)
class Tally:
    """How many items fell into each group, for observations and for relations."""

    observations: Counter[Group]
    relations: Counter[Group]

    @staticmethod
    def create(c: Comparison) -> Tally:
        return Tally(
            Counter(i.group for i in c.items), Counter(r.group for r in c.relations)
        )

    def __add__(self, other: Tally) -> Tally:
        return Tally(
            self.observations + other.observations, self.relations + other.relations
        )


def agreement(groups: Counter[Group]) -> str:
    """Agreed over what every agent found: the share where readers who both found a thing read it alike."""
    both = groups[Group.AGREED] + groups[Group.DISAGREED]
    return f"{groups[Group.AGREED] / both:.0%}" if both else "-"


def line(label: str, t: Tally) -> str:
    def part(groups: Counter[Group]) -> str:
        counts = " ".join(f"{groups[g]}" for g in Group)
        return f"{counts} ({agreement(groups)})"

    return (
        f"{label}: observations {part(t.observations)}; relations {part(t.relations)}"
    )


# The shell: a batch on disk.


def _accepted(folder: Path) -> dict[str, Path]:
    """Accepted readings by text: `<text>.json`, not an attempt's record or refusal."""
    return {p.stem: p for p in folder.glob("*.json") if "." not in p.stem}


def _attempts(folder: Path, accepted: dict[str, Path]) -> str:
    retried = sum(
        json.loads(p.read_text(encoding="utf-8"))["header"].get("attempt", 1) > 1
        for p in accepted.values()
    )
    twice = len(list(folder.glob("*.2.refused.json")))
    return (
        f"{len(accepted)} accepted, {retried} of them at a retry; {twice} refused twice"
    )


def main() -> None:
    batch = Path(sys.argv[1])
    folders = {
        d.relative_to(batch).as_posix(): d
        for d in sorted(batch.iterdir())
        if d.is_dir()
    }
    accepted = {r: _accepted(d) for r, d in folders.items()}
    for r, d in folders.items():
        print(f"{r}: {_attempts(d, accepted[r])}")
    print(f"groups: {' / '.join(Group)} (agreement)")
    names = sorted({n for found in accepted.values() for n in found})
    total = Tally(Counter(), Counter())
    skipped = 0
    for name in names:
        present = {r: found[name] for r, found in accepted.items() if name in found}
        # Agreement needs two agents: with one, everything it found would count as agreed.
        if sum(r != RULES for r in present) < 2:
            skipped += 1
            continue
        text = source(name).text
        readers = [
            Reader(r, parse(json.dumps(load(path, text)["reading"]), text), r != RULES)
            for r, path in present.items()
        ]
        tally = Tally.create(compare(text, readers))
        total += tally
        print(line(f"{name} [{', '.join(present)}]", tally))
    print(line("all", total))
    print(f"not compared: {skipped} texts with fewer than two agent readings")


if __name__ == "__main__":
    main()
