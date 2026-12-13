"""Fetch every upstream source named in sources.toml into sources/, at its pin.

Idempotent: a source already at its pinned commit is left alone. A clone at
another commit is moved to the pin. Exits non-zero if any source cannot be
brought to its pin.
"""

import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources.toml"
SOURCES = ROOT / "sources"


@dataclass(frozen=True)
class GitSource:
    name: str
    url: str
    path: str
    commit: str

    @staticmethod
    def create(entry: dict[str, object]) -> GitSource:
        fields = {k: entry.get(k) for k in ("name", "url", "path", "commit")}
        missing = [k for k, v in fields.items() if not isinstance(v, str) or not v]
        if missing:
            raise ValueError(f"sources.toml entry {entry!r} lacks {missing}")
        return GitSource(**{k: str(v) for k, v in fields.items()})

    @property
    def target(self) -> Path:
        return SOURCES / self.path


def table(entry: object) -> dict[str, object]:
    if not isinstance(entry, dict):
        raise ValueError(f"sources.toml: [[git]] entry {entry!r} is not a table")
    return cast(dict[str, object], entry)


def load_manifest(path: Path) -> list[GitSource]:
    with path.open("rb") as f:
        manifest = tomllib.load(f)
    entries: object = manifest.get("git")
    if not isinstance(entries, list):
        raise ValueError("sources.toml: [[git]] must be an array of tables")
    # TOML arrays and tables arrive as list and dict of unknown contents;
    # each element is checked before use.
    tables = [table(e) for e in cast(list[object], entries)]
    return [GitSource.create(t) for t in tables]


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def head(repo: Path) -> str | None:
    if not (repo / ".git").exists():
        return None
    return git("rev-parse", "HEAD", cwd=repo)


def fetch(source: GitSource) -> str:
    current = head(source.target)
    if current == source.commit:
        return "at pin"
    if current is None:
        source.target.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "--quiet", "--no-checkout", source.url, str(source.target))
    else:
        git("fetch", "--quiet", "origin", cwd=source.target)
    git("checkout", "--quiet", "--detach", source.commit, cwd=source.target)
    if head(source.target) != source.commit:
        raise RuntimeError(f"{source.name}: checkout did not reach {source.commit}")
    return "cloned" if current is None else f"moved from {current[:7]}"


def main() -> int:
    failures = 0
    for source in load_manifest(MANIFEST):
        try:
            print(f"{source.name}: {fetch(source)} ({source.commit[:7]})")
        except (subprocess.CalledProcessError, RuntimeError) as e:
            failures += 1
            detail = (
                e.stderr.strip()
                if isinstance(e, subprocess.CalledProcessError)
                else str(e)
            )
            print(f"{source.name}: FAILED: {detail}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
