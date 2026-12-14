"""Have an agent reader read texts in isolation, and store what it returns.

Each run gets `instructions.md` as its system prompt and one text as its
prompt, from an empty directory, with every tool taken away. A run that
called a tool, failed, or returned a reading that fails `reading.parse` is
stored as refused, beside the CLI's own record, and never repaired. A refused
text is read once more from scratch; both attempts are kept, numbered.

    uv run python -m readings.run claude OUT k1 INSVengiCalukya00029 …

A text is a known-answer text (`k1`…`k8`) or a Vengi inscription ID. An
accepted reading already in OUT is not read again, nor is a text refused twice.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from extract.dharma_tei import Edition
from readings.reading import Refused, parse
from readings.text import Text

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INSTRUCTIONS = HERE / "instructions.md"
CORPUS = "tfb-vengicalukya-epigraphy"
FORMAT = "reading/1"
TIMEOUT = 3600
ATTEMPTS = 2  # one retry: a refused text is read once more, from scratch

GROK_TOOLS = ",".join(
    [
        "run_terminal_command", "read_file", "search_replace", "list_dir", "grep",
        "kill_command_or_subagent", "todo_write", "get_command_or_subagent_output",
        "spawn_subagent", "scheduler_create", "scheduler_delete", "scheduler_list",
        "monitor", "search_tool", "use_tool", "workflow", "enter_plan_mode",
        "exit_plan_mode", "ask_user_question", "send_feedback", "image_gen",
        "image_edit", "image_to_video", "reference_to_video", "write",
    ]
)  # fmt: skip


@dataclass(frozen=True)
class Agent:
    reader: str
    model: str
    command: Callable[[str, str, str], list[str]]
    version: tuple[str, ...]


AGENTS = {
    a.reader: a
    for a in [
        Agent(
            "claude",
            "claude-opus-5-5",
            lambda model, system, prompt: [
                "claude", "-p", "--output-format", "json", "--tools", "",
                "--strict-mcp-config", "--setting-sources", "", "--model", model,
                "--system-prompt", system, prompt,
            ],
            ("claude", "--version"),
        ),
        Agent(
            "grok",
            "grok-4.7",
            lambda model, system, prompt: [
                "grok", "-p", "--output-format", "json", "--permission-mode", "dontAsk",
                "--sandbox", "read-only", "--disable-web-search",
                "--disallowed-tools", GROK_TOOLS, "--model", model,
                "--system-prompt-override", system, "--", prompt,
            ],
            ("grok", "--version"),
        ),
    ]
}  # fmt: skip


@dataclass(frozen=True)
class Source:
    """A text to read, and where it came from."""

    name: str
    text: Text
    origin: str


def prompt(text: Text) -> str:
    return f"<text>\n{text.render()}\n</text>"


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def judge(record: dict[str, object], text: Text) -> list[str] | dict[str, object]:
    """The reading in a CLI's record, or every reason it is refused."""
    problems = [
        p
        for p, bad in [
            (f"the run failed: {record.get('subtype')}", record.get("is_error") is not False),
            (f"{record.get('num_turns')} turns: a tool was called", record.get("num_turns") != 1),
            ("no result", not isinstance(record.get("result"), str)),
        ]
        if bad
    ]  # fmt: skip
    if problems:
        return problems
    result = cast(str, record["result"])
    try:
        parse(result, text)
    except Refused as e:
        return e.problems
    return cast(dict[str, object], json.loads(result))


def header(
    agent: Agent,
    version: str,
    system: str,
    record: dict[str, object],
    source: Source,
    at: datetime,
) -> dict[str, object]:
    usage = record.get("modelUsage")
    return {
        "reader": agent.reader,
        "model": agent.model,
        "model_ids": sorted(cast(dict[str, object], usage)) if isinstance(usage, dict) else [],
        "cli": version,
        "instructions_sha256": sha256(system),
        "input_sha256": sha256(prompt(source.text)),
        "source": source.origin,
        "text": source.name,
        "date": at.isoformat(timespec="seconds"),
        "duration_ms": record.get("duration_ms"),
        "output_tokens": cast(dict[str, object], record.get("usage") or {}).get("output_tokens"),
    }  # fmt: skip


def load(path: Path, text: Text) -> dict[str, object]:
    """A stored reading, checked again against its text."""
    stored = cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))
    if stored.get("format") != FORMAT:
        raise Refused([f"{path}: not a {FORMAT} file"])
    parse(json.dumps(stored["reading"]), text)
    return stored


# The shell: sources, subprocesses, files.


def source(name: str) -> Source:
    if name.startswith("k"):
        path = HERE / "known" / f"{name}.txt"
        return Source(
            name, Text.parse(path.read_text(encoding="utf-8")), "readings/known"
        )
    path = ROOT / "sources" / "dharma" / CORPUS / "xml" / f"DHARMA_{name}.xml"
    paragraphs = Edition.parse(path).translation
    if not paragraphs:
        raise ValueError(f"{name}: no English translation")
    text = Text.create([(p.lines, p.text) for p in paragraphs])
    return Source(name, text, f"{CORPUS}@{_pin()}")


def _pin() -> str:
    with (ROOT / "sources.toml").open("rb") as f:
        entries = [e for e in tomllib.load(f)["git"] if e["name"] == CORPUS]
    commit = str(entries[0]["commit"])
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT / "sources" / "dharma" / CORPUS,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != commit:
        raise RuntimeError(
            f"{CORPUS} is at {head[:7]}, not its pin {commit[:7]}: run `uv run build/fetch_sources.py`"
        )
    return commit


def read(agent: Agent, version: str, system: str, s: Source, out: Path) -> str:
    """Read `s`, retrying once if refused; every attempt's record and verdict is kept."""
    if (out / f"{s.name}.json").exists():
        return f"{s.name}: already read"
    done = sum(
        (out / f"{s.name}.{n}.refused.json").exists() for n in range(1, ATTEMPTS + 1)
    )
    for n in range(done + 1, ATTEMPTS + 1):
        problems = _attempt(agent, version, system, s, out, n)
        if not problems:
            return f"{s.name}: accepted at attempt {n}"
    return f"{s.name}: refused {ATTEMPTS} times"


def _attempt(
    agent: Agent, version: str, system: str, s: Source, out: Path, n: int
) -> list[str]:
    """One reading of `s`, stored as accepted or refused; the problems, if refused."""
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            agent.command(agent.model, system, prompt(s.text)),
            cwd=empty,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    at = datetime.now(UTC)
    (out / f"{s.name}.{n}.record.json").write_text(done.stdout, encoding="utf-8")
    record: dict[str, object]
    try:
        record = cast(dict[str, object], json.loads(done.stdout))
    except json.JSONDecodeError:
        record = {
            "is_error": True,
            "subtype": f"exit {done.returncode}: {done.stderr[-500:]}",
        }
    verdict = judge(record, s.text)
    head = {**header(agent, version, system, record, s, at), "attempt": n}
    if isinstance(verdict, list):
        _write(
            out / f"{s.name}.{n}.refused.json",
            {"format": FORMAT, "header": head, "problems": verdict},
        )
        return verdict
    _write(
        out / f"{s.name}.json", {"format": FORMAT, "header": head, "reading": verdict}
    )
    return []


def _write(path: Path, doc: dict[str, object]) -> None:
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def main() -> None:
    args = argparse.ArgumentParser(
        description="Have an agent reader read texts in isolation."
    )
    args.add_argument("agent", choices=sorted(AGENTS))
    args.add_argument("out", type=Path)
    args.add_argument("texts", nargs="+")
    args.add_argument("--jobs", type=int, default=1)
    ns = args.parse_args()
    agent = AGENTS[cast(str, ns.agent)]
    out = cast(Path, ns.out) / agent.reader
    out.mkdir(parents=True, exist_ok=True)
    sources = [source(n) for n in cast(list[str], ns.texts)]
    version = subprocess.run(
        agent.version, capture_output=True, text=True, check=True
    ).stdout.strip()
    # Read once, so every text in the batch gets, and records, the same instructions.
    system = INSTRUCTIONS.read_text(encoding="utf-8")

    def one(s: Source) -> str:
        return read(agent, version, system, s, out)

    with ThreadPoolExecutor(cast(int, ns.jobs)) as pool:
        for line in pool.map(one, sources):
            print(line, file=sys.stderr)


if __name__ == "__main__":
    main()
