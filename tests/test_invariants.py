"""The repository's invariants, checked over the extraction and the code."""

import ast
from functools import cache
from pathlib import Path

import pytest

from extract import vengi
from extract.vengi import Extract

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "sources" / "dharma" / vengi.CORPUS
CODE = [
    *sorted((ROOT / "extract").glob("*.py")),
    *sorted((ROOT / "build").glob("*.py")),
    *sorted((ROOT / "readings").glob("*.py")),
]
NAME_FIELDS = frozenset(
    {"name", "name_raw", "name_search", "container_raw", "neighbours_raw", "water_raw"}
)
PLACEHOLDERS = frozenset({"n/a", "na", "none", "null", "unknown", "?", "-"})


@cache
def built() -> Extract:
    if not CORPUS.is_dir():
        pytest.fail(f"{CORPUS} is missing: run `uv run build/fetch_sources.py`")
    return vengi.extract(CORPUS)


def name_joins(source: str) -> list[int]:
    """Lines that compare, look up or key on a name field.

    Identity by name belongs to the identification layer, which does not
    exist in code: no comparison, dictionary key or subscript may use one.
    """

    def is_name(node: ast.expr) -> bool:
        return isinstance(node, ast.Attribute) and node.attr in NAME_FIELDS

    def flagged(node: ast.AST) -> bool:
        match node:
            case ast.Compare(left=left, comparators=rights):
                return any(is_name(n) for n in (left, *rights))
            case ast.DictComp(key=key):
                return is_name(key)
            case ast.Subscript(slice=index):
                return is_name(index)
            case _:
                return False

    return [getattr(n, "lineno", 0) for n in ast.walk(ast.parse(source)) if flagged(n)]


def test_the_name_join_check_finds_a_join() -> None:
    bad = "by_name = {a.name_raw: a for a in rows}\nsame = x.name_search == y.name_search\n"
    assert name_joins(bad) == [1, 2]


@pytest.mark.parametrize("path", CODE, ids=lambda p: p.name)
def test_no_join_keyed_on_a_name(path: Path) -> None:
    assert name_joins(path.read_text(encoding="utf-8")) == []


def test_ids_are_unique() -> None:
    x = built()
    ids = [
        *(i.ins_id for i in x.inscriptions),
        *(a.att_id for a in x.attestations),
        *(g.grant_id for g in x.grants),
        *(d.donee_id for d in x.donees),
    ]
    assert len(ids) == len(set(ids))


def test_every_reference_resolves() -> None:
    x = built()
    inscriptions = {i.ins_id for i in x.inscriptions}
    attestations = {a.att_id for a in x.attestations}
    grants = {g.grant_id for g in x.grants}
    refs = [
        *((a.ins_id, inscriptions) for a in x.attestations),
        *((g.ins_id, inscriptions) for g in x.grants),
        *((d.grant_id, grants) for d in x.donees),
        *((i.findspot_att_id, attestations) for i in x.inscriptions),
        *((g.land_att_id, attestations) for g in x.grants),
        *((d.origin_att_id, attestations) for d in x.donees),
    ]
    assert [ref for ref, keys in refs if ref and ref not in keys] == []


def test_date_ranges_are_ordered() -> None:
    rows = [*built().inscriptions, *built().attestations]
    assert [
        r for r in rows if r.date_ce_min and int(r.date_ce_min) > int(r.date_ce_max)
    ] == []


def test_empty_means_unknown() -> None:
    x = built()
    values = [
        v
        for rows in (x.inscriptions, x.attestations, x.grants, x.donees)
        for row in rows
        for v in vars(row).values()
    ]
    assert sorted({v for v in values if v.strip().casefold() in PLACEHOLDERS}) == []


def test_granted_land_is_never_the_findspot() -> None:
    x = built()
    findspots = {i.findspot_att_id for i in x.inscriptions if i.findspot_att_id}
    assert [g.grant_id for g in x.grants if g.land_att_id in findspots] == []
