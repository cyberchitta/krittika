"""The mechanical checks every reading must pass, on a known-answer text."""

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from readings.reading import Observation, Reading, Refused, Relation, collapse, parse
from readings.text import Text

ROOT = Path(__file__).resolve().parent.parent
K1 = Text.parse((ROOT / "readings" / "known" / "k1.txt").read_text(encoding="utf-8"))

type Doc = dict[str, list[dict[str, object]]]


def valid() -> Doc:
    return {
        "observations": [
            {"id": "o1", "kind": "place", "raw": "Koḍalūru", "paragraph": 2, "attributes": {"type": "village"}},
            {"id": "o2", "kind": "place", "raw": "Pāṁbuḻu", "paragraph": 2, "attributes": {"type": "district"}},
            {"id": "o3", "kind": "person", "raw": "Nārāyaṇaśarman", "paragraph": 3, "attributes": {"gotra": "Kāśyapa"}},
            {"id": "o4", "kind": "place", "raw": "this village", "paragraph": 3, "attributes": {}},
        ],
        "relations": [
            {"kind": "within", "from": "o1", "to": "o2", "raw": "Koḍalūru in Pāṁbuḻu district", "paragraph": 2, "resolved": False},
            {"kind": "refers_to", "from": "o4", "to": "o1", "raw": "this village", "paragraph": 3, "resolved": True},
        ],
    }  # fmt: skip


def refused(doc: object) -> list[str]:
    with pytest.raises(Refused) as caught:
        parse(json.dumps(doc), K1)
    return caught.value.problems


def test_a_correct_reading_is_parsed() -> None:
    reading = parse(json.dumps(valid()), K1)
    assert [o.id for o in reading.observations] == ["o1", "o2", "o3", "o4"]
    assert reading.relations[1].resolved
    assert reading.observations[2].attributes == (("gotra", "Kāśyapa"),)


def test_an_attribute_given_several_times_keeps_every_value() -> None:
    reading = parse(
        json.dumps(with_observation(attributes={"type": ["village", "hamlet"]})), K1
    )
    assert reading.observations[0].values("type") == ("hamlet", "village")


def test_text_that_is_not_json_is_refused() -> None:
    with pytest.raises(Refused, match="not JSON"):
        parse("Here is the reading: {", K1)


def with_observation(**change: object) -> Doc:
    doc = valid()
    doc["observations"][0] = {**doc["observations"][0], **change}
    return doc


def with_relation(**change: object) -> Doc:
    doc = valid()
    doc["relations"][0] = {**doc["relations"][0], **change}
    return doc


@pytest.mark.parametrize(
    ("doc", "problem"),
    [
        (with_observation(kind="village"), "schema: observations/0/kind"),
        (with_observation(lines="1-9"), "schema: observations/0"),
        (with_observation(paragraph="2"), "schema: observations/0/paragraph"),
        (with_observation(attributes={"type": ""}), "schema: observations/0/attributes/type"),
        (with_observation(attributes={"type": []}), "schema: observations/0/attributes/type"),
        (with_observation(attributes={"type": ["village", ""]}), "schema: observations/0/attributes/type"),
        (with_relation(kind="other"), "schema: relations/0"),
        (with_relation(resolved="no"), "schema: relations/0/resolved"),
        ({"observations": []}, "schema: (root)"),
        (with_observation(id="o2"), "observation id o2 used 2 times"),
        (with_relation(to="o9"), "relation 1 (within): to o9 names no observation"),
        (with_observation(paragraph=3), "o1: 'Koḍalūru' is not in paragraph 3"),
        (with_observation(paragraph=9), "o1: paragraph 9 does not exist"),
        (with_observation(raw="Kodaluru"), "o1: 'Kodaluru' is not in paragraph 2"),
        (with_relation(raw="Koḍalūru of Pāṁbuḻu"), "relation 1: 'Koḍalūru of Pāṁbuḻu' is not in paragraph 2"),
    ],
)  # fmt: skip
def test_a_faulty_reading_is_refused(doc: Doc, problem: str) -> None:
    assert any(p.startswith(problem) for p in refused(doc)), refused(doc)


def quotes(text: Text) -> st.SearchStrategy[tuple[int, str]]:
    def cut(n: int) -> st.SearchStrategy[tuple[int, str]]:
        body = text.paragraphs[n - 1].body
        return st.tuples(st.integers(0, len(body) - 1), st.integers(1, 40)).map(
            lambda ab: (n, body[ab[0] : ab[0] + ab[1]])
        )

    return st.integers(1, len(text.paragraphs)).flatmap(cut)


def reading_of(cited: list[tuple[int, str]]) -> Doc:
    return {
        "observations": [
            {
                "id": f"o{i}",
                "kind": "other",
                "raw": raw,
                "paragraph": n,
                "attributes": {},
            }
            for i, (n, raw) in enumerate(cited, start=1)
        ],
        "relations": [],
    }


@settings(derandomize=True, print_blob=True)
@given(st.lists(quotes(K1), min_size=1, max_size=20))
def test_any_quotation_of_its_paragraph_is_accepted(
    cited: list[tuple[int, str]],
) -> None:
    assert len(parse(json.dumps(reading_of(cited)), K1).observations) == len(cited)


@settings(derandomize=True, print_blob=True)
@given(st.lists(quotes(K1), min_size=1, max_size=20), st.data())
def test_any_altered_quotation_is_refused(
    cited: list[tuple[int, str]], data: st.DataObject
) -> None:
    n = data.draw(st.integers(0, len(cited) - 1))
    altered = [(p, raw + "§" if i == n else raw) for i, (p, raw) in enumerate(cited)]
    assert any(" is not in paragraph " in p for p in refused(reading_of(altered)))


def chain(*rels: tuple[str, str, str]) -> Reading:
    observations = tuple(
        Observation(i, "person", i, 1, ())
        for i in sorted({e for _, s, t in rels for e in (s, t)})
    )
    return Reading(
        observations,
        tuple(Relation(k, s, t, "x", 1, k == "refers_to", "") for k, s, t in rels),
    )


def ends(reading: Reading) -> list[tuple[str, str, str, bool]]:
    return [
        (r.kind, r.source, r.target, r.resolved) for r in collapse(reading).relations
    ]


def test_a_relation_follows_a_chain_of_references_to_the_name() -> None:
    reading = chain(
        ("child_of", "son", "he"),
        ("refers_to", "he", "minister"),
        ("refers_to", "minister", "Peddaya"),
    )
    assert ends(reading) == [
        ("child_of", "son", "Peddaya", True),
        ("refers_to", "he", "minister", True),
        ("refers_to", "minister", "Peddaya", True),
    ]  # fmt: skip


def test_a_reference_to_several_fans_out_and_a_named_end_stays() -> None:
    reading = chain(
        ("receives", "these two", "grant"),
        ("refers_to", "these two", "X"),
        ("refers_to", "these two", "Y"),
    )
    assert ends(reading)[:2] == [("receives", "X", "grant", True), ("receives", "Y", "grant", True)]  # fmt: skip


def test_a_relation_with_no_reference_is_unchanged() -> None:
    assert ends(chain(("child_of", "X", "Y"))) == [("child_of", "X", "Y", False)]


def test_a_cycle_of_references_leaves_the_relation_where_it_was() -> None:
    reading = chain(
        ("child_of", "X", "a"), ("refers_to", "a", "b"), ("refers_to", "b", "a")
    )
    assert ends(reading)[0] == ("child_of", "X", "a", False)


def test_two_references_to_one_name_move_a_relation_there_once() -> None:
    reading = chain(
        ("child_of", "X", "he"),
        ("refers_to", "he", "the minister"),
        ("refers_to", "he", "the learned one"),
        ("refers_to", "the minister", "Peddaya"),
        ("refers_to", "the learned one", "Peddaya"),
    )
    assert [e for e in ends(reading) if e[0] == "child_of"] == [
        ("child_of", "X", "Peddaya", True)
    ]
