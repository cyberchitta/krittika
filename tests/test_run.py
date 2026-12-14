"""What the runner gives a reader and what it accepts back, without calling one."""

import json
from pathlib import Path

import pytest

from readings.reading import Refused
from readings.run import AGENTS, judge, load, prompt, source

K2 = source("k2")
READING: dict[str, list[dict[str, object]]] = {
    "observations": [
        {
            "id": "o1",
            "kind": "place",
            "raw": "Allivāka",
            "paragraph": 1,
            "attributes": {},
        }
    ],
    "relations": [],
}


def record(**change: object) -> dict[str, object]:
    return {
        "is_error": False,
        "subtype": "success",
        "num_turns": 1,
        "result": json.dumps(READING),
        **change,
    }


def test_the_prompt_is_the_numbered_text_and_nothing_else() -> None:
    lines = prompt(K2.text).splitlines()
    assert lines[0] == "<text>"
    assert lines[1].startswith("1. [lines 1-8] The dear son")
    assert lines[-1] == "</text>"
    assert "k2" not in prompt(K2.text)


def test_a_clean_single_turn_run_is_accepted() -> None:
    assert judge(record(), K2.text) == READING


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"num_turns": 2}, "2 turns: a tool was called"),
        ({"is_error": True, "subtype": "error_max_turns"}, "the run failed: error_max_turns"),
        ({"result": None}, "no result"),
        ({"result": "```json\n" + json.dumps(READING) + "\n```"}, "not JSON"),
        ({"result": json.dumps({**READING, "observations": [{**READING["observations"][0], "raw": "Alivaka"}]})}, "o1: 'Alivaka' is not in paragraph 1"),
    ],
)  # fmt: skip
def test_a_run_that_fails_any_check_is_refused(
    change: dict[str, object], problem: str
) -> None:
    verdict = judge(record(**change), K2.text)
    assert isinstance(verdict, list)
    assert any(p.startswith(problem) for p in verdict), verdict


def test_every_agent_is_run_with_no_tools_and_the_instructions_as_system_prompt() -> (
    None
):
    claude = AGENTS["claude"].command("opus", "SYSTEM", "PROMPT")
    grok = AGENTS["grok"].command("grok-4.7", "SYSTEM", "PROMPT")
    assert claude[claude.index("--tools") + 1] == ""
    assert claude[claude.index("--system-prompt") + 1] == "SYSTEM"
    assert "write" in grok[grok.index("--disallowed-tools") + 1].split(",")
    assert grok[grok.index("--system-prompt-override") + 1] == "SYSTEM"
    assert grok[-2:] == ["--", "PROMPT"]


def test_a_stored_reading_is_checked_again_when_loaded(tmp_path: Path) -> None:
    path = tmp_path / "k2.json"
    path.write_text(
        json.dumps({"format": "reading/1", "header": {}, "reading": READING})
    )
    assert load(path, K2.text)["reading"] == READING
    misquoted = {
        **READING,
        "observations": [{**READING["observations"][0], "paragraph": 2}],
    }
    path.write_text(json.dumps({"format": "reading/1", "reading": misquoted}))
    with pytest.raises(Refused, match="is not in paragraph 2"):
        load(path, K2.text)
    path.write_text(json.dumps({"format": "reading/0", "reading": READING}))
    with pytest.raises(Refused, match="not a reading/1 file"):
        load(path, K2.text)


def test_a_corpus_text_is_its_translation_at_the_pin() -> None:
    s = source("INSVengiCalukya00029")
    assert s.origin.startswith("tfb-vengicalukya-epigraphy@06a61a7")
    labels = [p.label for p in s.text.paragraphs]
    assert labels.count("1") == 2
