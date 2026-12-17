"""Aligning readers by where their words stand, and the groups that sorts them into."""

import json
import sys
from pathlib import Path

import pytest

from readings.compare import Comparison, Group, Reader, compare, main
from readings.reading import parse
from readings.run import FORMAT
from readings.text import Text

TEXT = Text.create(
    [
        ("lines 1-4", "To Droṇaśarman of the Kāśyapa gotra and to Droṇaśarman of the Bhāradvāja gotra."),
        ("lines 4-6", "The village Koḍalūru is given. Its boundary on the east is Velpūru."),
        ("lines 7", "Droṇaśarman wrote this."),
    ]
)  # fmt: skip

type Obs = tuple[str, str, int, dict[str, str | list[str]]]
type Rel = tuple[str, str, str, str, int, bool]


def reader(
    name: str, obs: list[Obs], rels: tuple[Rel, ...] = (), agent: bool = True
) -> Reader:
    doc = {
        "observations": [
            {"id": f"o{i}", "kind": kind, "raw": raw, "paragraph": p, "attributes": a}
            for i, (kind, raw, p, a) in enumerate(obs, start=1)
        ],
        "relations": [
            {"kind": k, "from": f, "to": t, "raw": raw, "paragraph": p, "resolved": res}
            for k, f, t, raw, p, res in rels
        ],
    }
    return Reader(name, parse(json.dumps(doc), TEXT), agent)


def groups(c: Comparison) -> list[tuple[int, str, str, Group]]:
    return sorted((*i.key, i.group) for i in c.items)


DRONA_K: Obs = ("person", "Droṇaśarman", 1, {"gotra": "Kāśyapa"})
DRONA_B: Obs = ("person", "Droṇaśarman", 1, {"gotra": "Bhāradvāja"})
DRONA_SCRIBE: Obs = ("person", "Droṇaśarman", 3, {})
VILLAGE: Obs = ("place", "Koḍalūru", 2, {"type": "village"})


def test_readers_who_say_the_same_agree() -> None:
    a = reader("a", [DRONA_K, DRONA_B, VILLAGE])
    b = reader("b", [VILLAGE, DRONA_K, DRONA_B])
    assert {i.group for i in compare(TEXT, [a, b]).items} == {Group.AGREED}


def test_the_same_name_in_another_place_is_another_observation() -> None:
    a = reader("a", [DRONA_K, DRONA_B, DRONA_SCRIBE])
    b = reader("b", [DRONA_SCRIBE])
    assert groups(compare(TEXT, [a, b])) == [
        (1, "Droṇaśarman", "person", Group.SOME_AGENTS),
        (1, "Droṇaśarman", "person", Group.SOME_AGENTS),
        (3, "Droṇaśarman", "person", Group.AGREED),
    ]


def test_a_repeated_name_aligns_occurrence_by_occurrence() -> None:
    a = reader("a", [DRONA_K, DRONA_B])
    b = reader(
        "b",
        [
            ("person", "Droṇaśarman", 1, {"gotra": "Kāśyapa"}),
            ("person", "Droṇaśarman", 1, {"gotra": "Vatsa"}),
        ],
    )
    items = compare(TEXT, [a, b]).items
    assert [(i.group, i.conflicts) for i in items] == [(Group.AGREED, ()), (Group.DISAGREED, ("gotra",))]  # fmt: skip


def test_overlapping_words_align_and_an_attribute_one_reader_omits_is_a_disagreement() -> (
    None
):
    a = reader("a", [("place", "The village Koḍalūru", 2, {"type": "village"})])
    b = reader("b", [("place", "Koḍalūru", 2, {})])
    [item] = compare(TEXT, [a, b]).items
    assert (item.group, item.one_sided, item.conflicts) == (
        Group.DISAGREED,
        ("type",),
        (),
    )


def test_values_agree_when_one_contains_the_other() -> None:
    a = reader("a", [("person", "Droṇaśarman", 1, {"gotra": "the Kāśyapa gotra"})])
    b = reader("b", [("person", "Droṇaśarman", 1, {"gotra": "kāśyapa"})])
    assert [i.group for i in compare(TEXT, [a, b]).items] == [Group.AGREED]


def test_several_values_agree_only_when_each_matches_one_of_the_others() -> None:
    def item_with(given: list[str]) -> tuple[Group, tuple[str, ...]]:
        a = reader(
            "a", [("person", "Droṇaśarman", 1, {"epithet": ["learned", "pious"]})]
        )
        b = reader("b", [("person", "Droṇaśarman", 1, {"epithet": given})])
        [item, *_] = compare(TEXT, [a, b]).items
        return item.group, item.conflicts

    assert item_with(["the pious", "learned"]) == (Group.AGREED, ())
    assert item_with(["learned"]) == (Group.DISAGREED, ("epithet",))


def test_the_same_words_align_before_words_that_merely_contain_them() -> None:
    a = reader("a", [("place", "Koḍalūru", 2, {})])
    b = reader(
        "b", [("place", "The village Koḍalūru", 2, {}), ("place", "Koḍalūru", 2, {})]
    )
    items = compare(TEXT, [a, b]).items
    together = [i for i in items if len(i.members) == 2]
    assert [m.observation.raw for m in together[0].members] == ["Koḍalūru", "Koḍalūru"]


def test_different_kinds_on_the_same_words_do_not_align() -> None:
    a = reader("a", [("place", "Koḍalūru", 2, {})])
    b = reader("b", [("other", "Koḍalūru", 2, {})])
    assert [i.group for i in compare(TEXT, [a, b]).items] == [Group.SOME_AGENTS] * 2


def test_what_only_the_rules_find_is_its_own_group() -> None:
    a = reader("a", [VILLAGE])
    b = reader("b", [VILLAGE])
    rules = reader("rules", [VILLAGE, ("place", "Velpūru", 2, {})], agent=False)
    assert groups(compare(TEXT, [a, b, rules])) == [
        (2, "Koḍalūru", "place", Group.AGREED),
        (2, "Velpūru", "place", Group.RULES_ONLY),
    ]


def test_relations_align_through_their_observations() -> None:
    east: Obs = ("place", "Velpūru", 2, {})
    both: Rel = ("bounds", "o2", "o1", "boundary on the east is Velpūru", 2, False)
    a = reader("a", [VILLAGE, east], (both,))
    b = reader(
        "b", [east, VILLAGE], (("bounds", "o1", "o2", "east is Velpūru", 2, False),)
    )
    c = reader("c", [VILLAGE, east], (("bounds", "o2", "o1", "Velpūru", 2, True),))
    assert [r.group for r in compare(TEXT, [a, b]).relations] == [Group.AGREED]
    assert [r.group for r in compare(TEXT, [a, c]).relations] == [Group.DISAGREED]
    assert [
        r.group for r in compare(TEXT, [a, reader("d", [VILLAGE, east])]).relations
    ] == [Group.SOME_AGENTS]


def test_words_at_the_same_offset_in_another_paragraph_do_not_align() -> None:
    a = reader("a", [DRONA_K])
    b = reader("b", [DRONA_SCRIBE])
    assert [i.group for i in compare(TEXT, [a, b]).items] == [Group.SOME_AGENTS] * 2


def test_the_second_mention_of_a_name_aligns_with_words_quoted_around_it() -> None:
    a = reader("a", [DRONA_K, DRONA_B])
    b = reader(
        "b",
        [("person", "Droṇaśarman of the Bhāradvāja gotra", 1, {"gotra": "Bhāradvāja"})],
    )
    assert [i.group for i in compare(TEXT, [a, b]).items] == [
        Group.SOME_AGENTS,
        Group.AGREED,
    ]


def test_one_reader_never_puts_two_observations_in_one_item() -> None:
    a = reader("a", [VILLAGE])
    b = reader(
        "b",
        [
            ("place", "Koḍalūru", 2, {"type": "village"}),
            ("place", "The village Koḍalūru", 2, {"type": "village"}),
        ],
    )
    assert sorted(len(i.members) for i in compare(TEXT, [a, b]).items) == [1, 2]


def test_a_reader_who_relates_a_pronoun_agrees_with_one_who_relates_the_name() -> None:
    text = Text.create([("verse 1", "Peddaya was learned. He had a son named Pōtana.")])
    obs: list[Obs] = [("person", "Peddaya", 1, {}), ("person", "Pōtana", 1, {})]
    a = Reader(
        "a",
        parse(
            json.dumps(
                {
                    "observations": [
                        {
                            "id": f"o{i}",
                            "kind": k,
                            "raw": r,
                            "paragraph": p,
                            "attributes": at,
                        }
                        for i, (k, r, p, at) in enumerate(obs, 1)
                    ]
                    + [
                        {
                            "id": "o3",
                            "kind": "person",
                            "raw": "He",
                            "paragraph": 1,
                            "attributes": {},
                        }
                    ],
                    "relations": [
                        {
                            "kind": "child_of",
                            "from": "o2",
                            "to": "o3",
                            "raw": "He had a son",
                            "paragraph": 1,
                            "resolved": False,
                        },
                        {
                            "kind": "refers_to",
                            "from": "o3",
                            "to": "o1",
                            "raw": "He",
                            "paragraph": 1,
                            "resolved": True,
                        },
                    ],
                }
            ),
            text,
        ),
        True,
    )
    b = Reader(
        "b",
        parse(
            json.dumps(
                {
                    "observations": [
                        {
                            "id": f"o{i}",
                            "kind": k,
                            "raw": r,
                            "paragraph": p,
                            "attributes": at,
                        }
                        for i, (k, r, p, at) in enumerate(obs, 1)
                    ],
                    "relations": [
                        {
                            "kind": "child_of",
                            "from": "o2",
                            "to": "o1",
                            "raw": "He had a son named Pōtana",
                            "paragraph": 1,
                            "resolved": True,
                        },
                    ],
                }
            ),
            text,
        ),
        True,
    )
    groups = {(r.kind, r.group) for r in compare(text, [a, b]).relations}
    assert ("child_of", Group.AGREED) in groups


def stored(folder: Path, name: str, obs: list[Obs], attempt: int = 1) -> None:
    folder.mkdir(exist_ok=True)
    reading = {
        "observations": [
            {"id": f"o{i}", "kind": k, "raw": r, "paragraph": p, "attributes": a}
            for i, (k, r, p, a) in enumerate(obs, start=1)
        ],
        "relations": [],
    }
    doc = {"format": FORMAT, "header": {"attempt": attempt}, "reading": reading}
    (folder / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")


def test_a_batch_is_compared_where_two_agents_read_a_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    village: Obs = ("place", "Koḍalūru", 2, {})
    stored(tmp_path / "claude", "k1", [village])
    stored(tmp_path / "claude", "k2", [("person", "Raṇamalla", 1, {})])
    stored(tmp_path / "grok", "k1", [village], attempt=2)
    (tmp_path / "grok" / "k2.2.refused.json").write_text("{}", encoding="utf-8")
    stored(tmp_path / "rules", "k1", [village, ("place", "Velpūru", 4, {})])
    stored(tmp_path / "rules", "k2", [("place", "Allivāka", 1, {})])
    monkeypatch.setattr(sys, "argv", ["compare", str(tmp_path)])
    main()
    assert capsys.readouterr().out.splitlines() == [
        "claude: 2 accepted, 0 of them at a retry; 0 refused twice",
        "grok: 1 accepted, 1 of them at a retry; 1 refused twice",
        "rules: 2 accepted, 0 of them at a retry; 0 refused twice",
        "groups: agreed / disagreed / some agents only / rules only (agreement)",
        "k1 [claude, grok, rules]: observations 1 0 0 1 (100%); relations 0 0 0 0 (-)",
        "all: observations 1 0 0 1 (100%); relations 0 0 0 0 (-)",
        "not compared: 1 texts with fewer than two agent readings",
    ]
