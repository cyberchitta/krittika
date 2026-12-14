"""The known-answer texts read as a reader is given them, and their checklist quotes them."""

import json
from pathlib import Path

import pytest

from readings.text import Text

KNOWN = Path(__file__).resolve().parent.parent / "readings" / "known"
ANSWERS: dict[str, dict[str, list[dict[str, object]]]] = json.loads(
    (KNOWN / "answers.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("name", sorted(ANSWERS))
def test_every_expected_observation_quotes_its_paragraph(name: str) -> None:
    text = Text.parse((KNOWN / f"{name}.txt").read_text(encoding="utf-8"))
    missing = [
        (o["paragraph"], o["raw"])
        for o in ANSWERS[name]["observations"]
        if str(o["raw"]) not in (text.body(int(str(o["paragraph"]))) or "")
    ]
    assert missing == []


def test_a_block_without_a_label_is_refused() -> None:
    with pytest.raises(ValueError, match="without a"):
        Text.parse("[lines 1] Let it be well.\n\nGreetings to all.")


def test_paragraphs_are_numbered_in_order_and_rendered_with_their_labels() -> None:
    text = Text.parse("[lines 1] Let it be well.\n\n[lines 1] Greetings,\nto all.")
    assert (
        text.render()
        == "1. [lines 1] Let it be well.\n\n2. [lines 1] Greetings, to all."
    )
