"""Find place-name mentions in an English translation of a charter.

Two passes. The first finds every mention by its cue words ("the village
named X", "X district", "resident of X"), whatever the place's part in the
charter. The second gives each mention a role from the words before it in
its clause, and leaves the role empty when no rule decides. A mention no
rule can place is still kept: losing it would hide what the parser missed.

The rules read the editor's translation, never the Sanskrit, so they take
the editor's reading and make none of their own.
"""

import re
from dataclasses import dataclass

TOKEN = r"[\w\u0300-\u036f]+(?:[-’'][\w\u0300-\u036f]+)*(?:\(\?\))?"
LIST = rf"{TOKEN}(?:, {TOKEN})*(?:,? and {TOKEN})?"
UNIT = r"district|territory|province|region|township|division"
DIRECTION = r"(?:north|south|east|west)(?:-?(?:east|west))?(?:ern)?"


@dataclass(frozen=True)
class Cue:
    rule: str
    pattern: re.Pattern[str]
    kind: str


def _cue(rule: str, pattern: str, kind: str) -> Cue:
    return Cue(rule, re.compile(pattern), kind)


CUES: tuple[Cue, ...] = (
    _cue(
        "named",
        rf"\b(?:village|town)s? (?:named|called) (?P<names>{LIST})",
        "settlement",
    ),
    _cue(
        "hamlets-named", rf"\bhamlets? (?:named|called) (?P<names>{LIST})", "settlement"
    ),
    _cue("the-village", rf"\bthe village (?P<names>{TOKEN})", "settlement"),
    _cue("field-named", rf"\bfield (?:named|called) (?P<names>{TOKEN})", "field"),
    _cue("unit-after", rf"\b(?P<names>{TOKEN}) (?P<unit>{UNIT})\b", "unit"),
    _cue("unit-before", rf"\b(?:{UNIT}) (?:\[[^\]]+\] )?(?P<names>{TOKEN})", "unit"),
    _cue(
        "resident-of",
        rf"\b(?:resident|inhabitant|native)s? of (?:the village (?:named )?)?(?P<names>{TOKEN})",
        "settlement",
    ),
    _cue(
        "residing-in",
        rf"\b(?:residing|who resides?|living|dwelling) in (?:the village (?:named )?)?(?P<names>{TOKEN})",
        "settlement",
    ),
    _cue(
        "border-of",
        rf"\bborder of (?:the village (?:named )?)?(?P<names>{TOKEN})",
        "settlement",
    ),
    _cue("river-after", rf"\b(?P<names>{TOKEN}) river\b", "river"),
    _cue("river-before", rf"\b(?:the )?\[?river\]? (?P<names>{TOKEN})", "river"),
)

BOUNDARY = re.compile(
    rf"\b(?:to the {DIRECTION}|{DIRECTION} (?:boundary|border|demarcation)|boundaries)\b",
    re.IGNORECASE,
)
RESIDENCE = re.compile(
    r"\b(?:resident|residents|residing|reside|resides|inhabitant|native|dwelling|living)\b[^,]*$"
)
GRANT = re.compile(r"\b(?:given|granted|donated|bestowed|gave|give|grant)\b")
CLAUSE_BREAK = re.compile(r"[.;:—]")


@dataclass(frozen=True)
class Mention:
    name: str
    start: int
    kind: str
    rule: str
    role: str
    container: str


def mentions(text: str) -> tuple[Mention, ...]:
    """Every place mention in `text`, in order, one per position."""
    # Earlier cues are more specific, so they win a position two cues share.
    found = {m.start: m for cue in reversed(CUES) for m in _matches(cue, text)}
    return tuple(found[k] for k in sorted(found))


def _matches(cue: Cue, text: str) -> list[Mention]:
    return [
        mention
        for match in cue.pattern.finditer(text)
        for mention in _split(cue, match, text)
    ]


def _split(cue: Cue, match: re.Match[str], text: str) -> list[Mention]:
    offset = match.start("names")
    names = [
        (m.group(), offset + m.start())
        for m in re.finditer(TOKEN, match.group("names"))
    ]
    return [
        Mention(
            name=name,
            start=start,
            kind=cue.kind,
            rule=cue.rule,
            role=_role(cue, text, start),
            container=_container(text, start + len(name))
            if cue.kind == "settlement"
            else "",
        )
        for name, start in names
        if name[0].isupper()
        and name not in {"To", "The", "This", "That", "His", "Her", "Its"}
    ]


def _clause_before(text: str, start: int) -> str:
    breaks = [m.end() for m in CLAUSE_BREAK.finditer(text, 0, start)]
    return text[breaks[-1] if breaks else 0 : start]


def _role(cue: Cue, text: str, start: int) -> str:
    if cue.kind == "unit":
        return "administrative unit"
    if cue.kind == "river":
        return "river"
    before = _clause_before(text, start)
    if cue.rule == "border-of" or BOUNDARY.search(before):
        return "boundary"
    if cue.rule in ("resident-of", "residing-in") or RESIDENCE.search(before):
        return "residence"
    if GRANT.search(before) or GRANT.search(text[start : start + 200].split(".")[0]):
        return "granted" if cue.kind in ("settlement", "field") else ""
    return ""


CONTAINER = re.compile(
    rf"^,? (?:\[located\] |located )?(?:with)?in (?:the )?(?P<raw>{TOKEN} (?:{UNIT})(?: \[[^\]]+\])?)"
)


def _container(text: str, end: int) -> str:
    # "your district" refers back to the addressees and names no place.
    match = CONTAINER.match(text[end:])
    return match.group("raw") if match and match.group("raw")[0].isupper() else ""
