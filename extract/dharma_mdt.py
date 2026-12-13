"""Read a DHARMA metadata spreadsheet export (`DHARMA_mdt_* - <sheet>.tsv`).

The export has two rows of field groups, then the field names, then one row
per record keyed by its identifier. A field name that repeats ("Alternative
designation") is read from its first column.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

HEADER_ROW = 2
ID_FIELD = "Identifier of the resource"
# DHARMA's ways of writing "no value"; here, empty means unknown.
MISSING = frozenset({"na", "n/a", "unknown"})


@dataclass(frozen=True)
class Record:
    fields: tuple[tuple[str, str], ...]

    def get(self, name: str) -> str:
        for key, value in self.fields:
            if key == name:
                return "" if value.strip().casefold() in MISSING else value.strip()
        raise KeyError(f"metadata has no field {name!r}")

    @property
    def id(self) -> str:
        return self.get(ID_FIELD)


def read_sheet(path: Path, prefix: str) -> dict[str, Record]:
    """Records whose identifier starts with `prefix`, keyed by identifier."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    names = rows[HEADER_ROW]
    if ID_FIELD not in names:
        raise ValueError(f"{path.name}: row {HEADER_ROW + 1} lacks {ID_FIELD!r}")
    records = [Record(tuple(zip(names, row, strict=True))) for row in rows[3:]]
    keyed = {r.id: r for r in records if r.id.startswith(prefix)}
    if len(keyed) != sum(r.id.startswith(prefix) for r in records):
        raise ValueError(f"{path.name}: duplicate identifiers")
    return keyed
