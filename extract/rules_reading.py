"""The rules' extraction of one text, written as a reading: the rules as one more reader.

Each row `charter.rows` makes becomes an observation at the words it was read
from, found again through its ID, and the links between rows become
relations. A grant row records no words of its own, so its observation
quotes the words that give "this village" where the rule read them, else the
land it gives, else its first donee. What the rules never
record (praise, dates, formulas, most relations) is absent, so a comparison
shows what the rules find that the agents miss, and not the reverse.

    uv run python -m extract.rules_reading OUT k1 INSVengiCalukya00029 …

Writes OUT/rules/<text>.json, each checked by `readings.reading.parse`.
"""

import argparse
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from extract.charter import THIS_GIVEN, Rows, donee_key, locus, rows
from extract.dharma_tei import Edition, Paragraph
from extract.schema import Attestation, Donee, Grant, stable_id
from readings.reading import parse
from readings.run import FORMAT, prompt, sha256, source
from readings.text import Text

ROOT = Path(__file__).resolve().parent.parent
READER = "rules"

type Json = dict[str, object]


@dataclass(frozen=True)
class Spot:
    """An observation's words, where they stand."""

    id: str
    raw: str
    paragraph: int
    start: int


def project(name: str, text: Text) -> Json:
    """The rules' reading of `text`, as `readings/schema.json` lays it out."""
    edition = Edition(
        file=name,
        title="",
        licence="",
        translation=tuple(Paragraph(p.label, p.body) for p in text.paragraphs),
    )
    found = rows(name, edition, ("", ""))
    places = [
        (a, _find(name, "a", a.att_id, a.name_raw, text)) for a in found.attestations
    ]
    people = [(d, _find(name, "d", d.donee_id, _key(d), text)) for d in found.donees]
    builder = _Builder()
    spots = {a.att_id: builder.place(a, at) for a, at in places}
    builder.within(places, spots, text)
    grant = _grant(builder, found, spots, people, text)
    for d, at in people:
        builder.donee(d, at, grant, spots, text)
    if grant:
        builder.issue_and_bounds(found.grants[0], places, spots, grant)
    return {"observations": builder.observations, "relations": builder.relations}


def _key(d: Donee) -> str:
    """The words a donee's ID was made from, which stand in the text."""
    if d.rule == "collective":
        return "Brahmins"
    if d.rule == "donee-anaphora":
        return d.name
    return donee_key(d.name_raw)


def _find(ins_id: str, kind: str, row_id: str, key: str, text: Text) -> tuple[int, int]:
    """The paragraph and offset of the occurrence of `key` whose ID is `row_id`."""
    hits = (
        (p.number, m.start())
        for p in text.paragraphs
        for k, m in enumerate(re.finditer(re.escape(key), p.body), start=1)
        if stable_id(ins_id, kind, locus(Paragraph(p.label, p.body)), key, k) == row_id
    )
    at = next(hits, None)
    if at is None:
        raise ValueError(f"{row_id}: no occurrence of its words makes its ID")
    return at


def _grant(
    builder: _Builder,
    found: Rows,
    spots: dict[str, Spot],
    people: list[tuple[Donee, tuple[int, int]]],
    text: Text,
) -> Spot | None:
    """The grant at the words that give it where the rule saw them, else at its land or donee."""
    if not found.grants:
        return None
    g = found.grants[0]
    given = next(
        (
            (m.group(), p.number, m.start())
            for p in text.paragraphs
            if g.rule == "land-anaphora" and (m := THIS_GIVEN.search(p.body))
        ),
        None,
    )
    if given:
        return builder.grant(g, *given)
    land = spots.get(g.land_att_id)
    if land:
        return builder.grant(g, land.raw, land.paragraph, land.start)
    d, (paragraph, start) = people[0]
    return builder.grant(g, _key(d), paragraph, start)


class _Builder:
    """Observations and relations, numbered in the order they are added."""

    def __init__(self) -> None:
        self.observations: list[Json] = []
        self.relations: list[Json] = []

    def add(
        self, kind: str, raw: str, paragraph: int, start: int, attributes: Json
    ) -> Spot:
        spot = Spot(f"o{len(self.observations) + 1}", raw, paragraph, start)
        self.observations.append(
            {
                "id": spot.id,
                "kind": kind,
                "raw": raw,
                "paragraph": paragraph,
                "attributes": {k: v for k, v in attributes.items() if v},
            }
        )
        return spot

    def relate(
        self, kind: str, source: Spot, target: Spot, words: Spot, resolved: bool
    ) -> None:
        self.relations.append(
            {
                "kind": kind,
                "from": source.id,
                "to": target.id,
                "raw": words.raw,
                "paragraph": words.paragraph,
                "resolved": resolved,
            }
        )

    def place(self, a: Attestation, at: tuple[int, int]) -> Spot:
        return self.add(
            "place",
            a.name_raw,
            *at,
            {"name": a.name_raw, "role": a.name_role, "rule": a.rule},
        )

    def within(
        self,
        places: list[tuple[Attestation, tuple[int, int]]],
        spots: dict[str, Spot],
        text: Text,
    ) -> None:
        """A village `within` the unit its container names, where that unit is a place row too."""
        for a, (paragraph, start) in places:
            if not a.container_raw:
                continue
            body = text.body(paragraph) or ""
            near = _nearest(body, a.container_raw, start)
            unit = next(
                (
                    s
                    for s in spots.values()
                    if s.paragraph == paragraph
                    and near <= s.start < near + len(a.container_raw)
                ),
                None,
            )
            if unit:
                self.relate("within", spots[a.att_id], unit, unit, False)

    def grant(self, g: Grant, raw: str, paragraph: int, start: int) -> Spot:
        return self.add(
            "grant",
            raw,
            paragraph,
            start,
            {
                "object": g.object_granted,
                "extent": g.extent_raw,
                "tax_status": g.tax_status,
                "rule": g.rule,
            },
        )

    def donee(
        self,
        d: Donee,
        at: tuple[int, int],
        grant: Spot | None,
        spots: dict[str, Spot],
        text: Text,
    ) -> None:
        paragraph, start = at
        kind = "group" if d.is_collective == "true" else "person"
        attributes: Json = {
            "name": d.name,
            "gotra": d.gotra,
            "school": d.vedic_school,
            "count": d.collective_count,
            "kin": d.relation_to,
            "rule": d.rule,
        }
        me = self.add(kind, _key(d), paragraph, start, attributes)
        if grant:
            self.relate("receives", me, grant, me, d.rule == "donee-anaphora")
        body = text.body(paragraph) or ""
        for raw, relation in (
            (d.father_raw, "child_of"),
            (d.grandfather_raw, "grandchild_of"),
        ):
            if raw and (here := _nearest(body, raw, start)) >= 0:
                elder = self.add("person", raw, paragraph, here, {"name": raw})
                self.relate(relation, me, elder, elder, False)
        home = spots.get(d.origin_att_id)
        if home:
            self.relate("resident_of", me, home, home, False)

    def issue_and_bounds(
        self,
        g: Grant,
        places: list[tuple[Attestation, tuple[int, int]]],
        spots: dict[str, Spot],
        grant: Spot,
    ) -> None:
        land = spots.get(g.land_att_id)
        if land:
            self.relate("granted_land", land, grant, land, g.rule == "land-anaphora")
        for a, _ in places:
            here = spots[a.att_id]
            if a.name_role == "place of issue":
                self.relate("issued_at", grant, here, here, False)
            if a.name_role == "boundary" and land:
                self.relate("bounds", here, land, here, False)


def _nearest(body: str, raw: str, start: int) -> int:
    """The occurrence of `raw` in `body` closest to `start`."""
    hits = [m.start() for m in re.finditer(re.escape(raw), body)]
    return min(hits, key=lambda h: abs(h - start), default=-1)


def _code() -> str:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.strip()

    dirty = "+dirty" if git("status", "--porcelain", "--", "extract") else ""
    return f"krittika {git('rev-parse', 'HEAD')[:12]}{dirty}"


def write(name: str, out: Path, code: str) -> None:
    s = source(name)
    reading = project(name, s.text)
    parse(json.dumps(reading), s.text)
    head: Json = {
        "reader": READER,
        "code": code,
        "input_sha256": sha256(prompt(s.text)),
        "source": s.origin,
        "text": name,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    doc = {"format": FORMAT, "header": head, "reading": reading}
    (out / f"{name}.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def main() -> None:
    args = argparse.ArgumentParser(description="Write the rules' readings of texts.")
    args.add_argument("out", type=Path)
    args.add_argument("texts", nargs="+")
    ns = args.parse_args()
    out = cast(Path, ns.out) / READER
    out.mkdir(parents=True, exist_ok=True)
    code = _code()
    for name in cast(list[str], ns.texts):
        write(name, out, code)


if __name__ == "__main__":
    main()
