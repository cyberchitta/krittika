"""Scoring a reading against the known answers, by the rules in `readings/known/README.md`."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from readings.reading import Observation, Reading, Relation
from readings.score import Answers, score
from readings.text import Text

KNOWN = Path(__file__).resolve().parent.parent / "readings" / "known"
RAW: dict[str, dict[str, list[dict[str, object]]]] = json.loads(
    (KNOWN / "answers.json").read_text(encoding="utf-8")
)


def known(name: str) -> tuple[Text, Answers]:
    text = Text.parse((KNOWN / f"{name}.txt").read_text(encoding="utf-8"))
    return text, Answers.create(RAW[name])


def perfect(text: Text, answers: Answers) -> Reading:
    """A reading holding exactly what the answers expect, endpoints found by their words."""
    observations = [
        Observation(f"o{i}", w.kind, w.raw, w.paragraph, w.attributes)
        for i, w in enumerate(answers.observations, start=1)
    ]
    ends = {o.raw for o in observations}
    extra = [
        Observation(f"x{i}", "other", raw, _where(text, raw), ())
        for i, raw in enumerate(
            sorted({e for r in answers.relations for e in (r.source, r.target)} - ends)
        )
    ]
    by_raw = {o.raw: o for o in observations + extra}
    relations = [
        Relation(
            r.kind,
            by_raw[r.source].id,
            by_raw[r.target].id,
            by_raw[r.source].raw,
            by_raw[r.source].paragraph,
            r.resolved,
            "",
        )
        for r in answers.relations
    ]
    return Reading(tuple(observations + extra), tuple(relations))


def _where(text: Text, raw: str) -> int:
    return next(p.number for p in text.paragraphs if raw in p.body)


@pytest.mark.parametrize("name", sorted(RAW))
def test_a_reading_with_every_answer_finds_them_all(name: str) -> None:
    text, answers = known(name)
    result = score(text, answers, perfect(text, answers))
    assert result.missed == ()


def test_the_checklist_has_132_items() -> None:
    assert (
        sum(len(known(n)[1].observations) + len(known(n)[1].relations) for n in RAW)
        == 132
    )


def test_an_empty_reading_finds_nothing() -> None:
    text, answers = known("k1")
    result = score(text, answers, Reading((), ()))
    assert (result.found, result.total) == (
        0,
        len(answers.observations) + len(answers.relations),
    )


def k1_with(change: dict[str, object], at: int = 0) -> list[str]:
    """What a perfect k1 reading misses once one of its observations is changed."""
    text, answers = known("k1")
    reading = perfect(text, answers)
    changed = replace(reading.observations[at], **change)  # pyright: ignore[reportArgumentType] -- fields named by the test
    observations = (
        *reading.observations[:at],
        changed,
        *reading.observations[at + 1 :],
    )
    return list(score(text, answers, Reading(observations, reading.relations)).missed)


def test_another_kind_is_a_miss() -> None:
    assert "place 'Koḍalūru' ¶2" in k1_with({"kind": "other"}, at=1)


def test_another_paragraph_is_a_miss() -> None:
    assert "place 'Koḍalūru' ¶2" in k1_with({"paragraph": 3}, at=1)


def test_overlapping_words_are_enough() -> None:
    assert k1_with({"raw": "village named Koḍalūru"}, at=1) == []


def test_an_attribute_counts_when_one_value_contains_the_other_ignoring_case() -> None:
    assert k1_with({"attributes": (("type", "the VILLAGE"),)}, at=1) == []


def test_an_attribute_counts_when_any_of_its_values_agrees() -> None:
    assert (
        k1_with({"attributes": (("type", "hamlet"), ("type", "village"))}, at=1) == []
    )


def test_a_wrong_or_missing_attribute_is_a_miss() -> None:
    assert "place 'Koḍalūru' ¶2" in k1_with({"attributes": (("type", "hamlet"),)}, at=1)
    assert "place 'Koḍalūru' ¶2" in k1_with({"attributes": ()}, at=1)


def test_a_relation_expected_resolved_must_be_marked_resolved() -> None:
    text, answers = known("k1")
    reading = perfect(text, answers)
    unresolved = tuple(replace(r, resolved=False) for r in reading.relations)
    missed = score(text, answers, Reading(reading.observations, unresolved)).missed
    assert missed == (
        "granted_land 'Koḍalūru' → 'given this village'",
        "bounds 'Tummalapūḍi' → 'Koḍalūru'",
        "executor_of 'Bhīmaya' → 'given this village'",
    )


def test_any_grant_meets_an_expected_grant_endpoint() -> None:
    text, answers = known("k1")
    reading = perfect(text, answers)
    grant = Observation("g", "grant", "we have given", 3, ())
    to_grant = tuple(
        replace(r, target="g") if r.kind in ("receives", "granted_land") else r
        for r in reading.relations
    )
    assert (
        score(text, answers, Reading((*reading.observations, grant), to_grant)).missed
        == ()
    )


def test_a_relation_between_other_words_is_a_miss() -> None:
    text, answers = known("k1")
    reading = perfect(text, answers)
    elsewhere = Observation("e", "person", "Bhīmaya", 5, ())
    moved = tuple(
        replace(r, target="e") if r.kind == "child_of" else r for r in reading.relations
    )
    missed = score(
        text, answers, Reading((*reading.observations, elsewhere), moved)
    ).missed
    assert missed == ("child_of 'Nārāyaṇaśarman' → 'Keśavaśarman'",)


def test_other_words_in_the_same_paragraph_are_a_miss() -> None:
    assert "place 'Koḍalūru' ¶2" in k1_with({"raw": "Pāṁbuḻu"}, at=1)


def relations_changed(which: str, **change: object) -> tuple[str, ...]:
    text, answers = known("k1")
    reading = perfect(text, answers)
    extra = Observation("p", "person", "Nārāyaṇaśarman", 3, ())
    changed = tuple(
        replace(r, **change) if r.kind == which else r  # pyright: ignore[reportArgumentType] -- fields named by the test
        for r in reading.relations
    )
    return score(text, answers, Reading((*reading.observations, extra), changed)).missed


def test_a_relation_of_another_kind_is_a_miss() -> None:
    assert relations_changed("child_of", kind="kin_of") == (
        "child_of 'Nārāyaṇaśarman' → 'Keśavaśarman'",
    )


def test_an_expected_grant_endpoint_needs_a_grant() -> None:
    assert relations_changed("receives", target="p") == (
        "receives 'Nārāyaṇaśarman' → 'given this village'",
    )


def test_a_relation_through_a_pronoun_is_scored_on_the_name() -> None:
    text, answers = known("k3")
    reading = perfect(text, answers)
    he = Observation("he", "person", "He", 3, ())
    via = tuple(
        replace(r, target="he", resolved=False) if r.kind == "child_of" else r
        for r in reading.relations
    )
    peddaya = next(o.id for o in reading.observations if o.raw == "Peddaya")
    refers = Relation("refers_to", "he", peddaya, "He", 3, True, "")
    result = score(text, answers, Reading((*reading.observations, he), (*via, refers)))
    assert result.missed == ()
