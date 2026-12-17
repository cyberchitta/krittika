"""The rules written as a reading: valid for every text, and faithful to the rows."""

import json
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

from extract import vengi
from extract.rules_reading import project
from readings.reading import Reading, parse
from readings.run import Source, source

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "sources" / "dharma" / vengi.CORPUS
KNOWN = [f"k{n}" for n in range(1, 9)]


@cache
def texts() -> list[Source]:
    if not CORPUS.is_dir():
        pytest.fail(f"{CORPUS} is missing: run `uv run build/fetch_sources.py`")
    names = sorted(p.stem.removeprefix("DHARMA_") for p in (CORPUS / "xml").glob("DHARMA_INSVengiCalukya*.xml"))  # fmt: skip
    translated = [n for n in names if _translated(n)]
    return [source(n) for n in KNOWN + translated]


def _translated(name: str) -> bool:
    try:
        source(name)
    except ValueError:
        return False
    return True


def read(s: Source) -> Reading:
    return parse(json.dumps(project(s.name, s.text)), s.text)


def test_every_text_projects_to_a_reading_the_validator_accepts() -> None:
    for s in texts():
        read(s)


def test_the_relations_carry_every_link_the_rows_make() -> None:
    """Counted over the corpus, against the rows `data/` was built from."""
    built = vengi.extract(CORPUS)
    kinds = Counter(
        r.kind for s in texts() if s.name not in KNOWN for r in read(s).relations
    )
    assert kinds["receives"] == len(built.donees)
    assert kinds["child_of"] == sum(bool(d.father_raw) for d in built.donees)
    assert kinds["grandchild_of"] == sum(bool(d.grandfather_raw) for d in built.donees)
    assert kinds["resident_of"] == sum(bool(d.origin_att_id) for d in built.donees)
    assert kinds["granted_land"] == sum(bool(g.land_att_id) for g in built.grants)
    places = [a for a in built.attestations if a.locus.startswith("translation")]
    assert kinds["within"] == sum(bool(a.container_raw) for a in places)
    assert kinds["issued_at"] == sum(a.name_role == "place of issue" for a in places)


def test_a_grant_quotes_its_land_unless_the_rule_read_this_village() -> None:
    for s in texts():
        reading = read(s)
        raw = {o.id: o.raw for o in reading.observations}
        for r in reading.relations:
            if r.kind == "granted_land" and not r.resolved:
                assert raw[r.target] == raw[r.source], s.name


def test_a_charter_reads_as_its_rows_link_it() -> None:
    reading = read(source("k1"))
    raw = {o.id: o.raw for o in reading.observations}
    relations = sorted(
        (r.kind, raw[r.source], raw[r.target], r.resolved) for r in reading.relations
    )
    assert relations == [
        ("bounds", "Kaṭṭavāḍi", "Koḍalūru", False),
        ("bounds", "Tummalapūḍi", "Koḍalūru", False),
        ("bounds", "Velpūru", "Koḍalūru", False),
        ("child_of", "Nārāyaṇaśarman", "Keśavaśarman", False),
        ("grandchild_of", "Nārāyaṇaśarman", "Mādhavaśarman", False),
        ("granted_land", "Koḍalūru", "given this village", True),
        ("receives", "Nārāyaṇaśarman", "given this village", False),
        ("within", "Koḍalūru", "Pāṁbuḻu", False),
    ]
