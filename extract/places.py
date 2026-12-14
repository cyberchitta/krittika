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
# "district [viṣaya] Kanṟeṟuvāṭi", "[the district] Kammarāṣṭra", "[the region
# called] Vāgaṟu", "district [viṣaya] called the Veṅgī-thousand", "township
# [mahā-grāma] of Mannakeda".
UNIT_BEFORE = (
    rf"(?:{UNIT})(?: called)?\]? (?:\[[^\]]+\] )?(?:(?:called|named)(?: the)? |of )?"
)
DIRECTION = r"(?:north|south|east|west)(?:-?(?:east|west))?(?:ern)?"
WATER = r"pond|tank|reservoir|lake|channel|stream"
# "To the east,", "On the northwest," and "To the east and to the south,";
# "Tot he" is a typo in 00063.
TO_THE = (
    rf"\b(?:[Tt]o the|[Oo]n the|Tot he) {DIRECTION}(?: and (?:to the )?{DIRECTION})*"
)


@dataclass(frozen=True)
class Cue:
    rule: str
    pattern: re.Pattern[str]
    kind: str
    # Take in the capitalised words either side: "the Kavi Alambu field".
    multiword: bool


def _cue(rule: str, pattern: str, kind: str, *, multiword: bool = False) -> Cue:
    return Cue(rule, re.compile(pattern), kind, multiword)


CUES: tuple[Cue, ...] = (
    # "Greetings from the majestic residence at X", "while stationed at X".
    # A bare "From X" opens a line of the genealogy, so it needs "residence at".
    _cue(
        "issued-from",
        r"(?:\bGreetings from (?:the )?|\b[Ff]rom the (?=(?:majestic )?(?:residence|encampment) at)"
        r"|\bstationed at |\bat the court in )"
        rf"(?:majestic )?(?:(?:residence|encampment) at )?(?:majestic )?(?P<names>{TOKEN})",
        "settlement",
    ),
    _cue(
        "named",
        rf"\b(?:village|town)s? (?:named|called(?: by the name)?) (?P<names>{LIST})",
        "settlement",
    ),
    _cue(
        "hamlets-named", rf"\bhamlets? (?:named|called) (?P<names>{LIST})", "settlement"
    ),
    _cue(
        "the-village",
        rf"(?:\bthe village (?:of )?|\[the villages?\] )(?P<names>{LIST})",
        "settlement",
    ),
    _cue("field-named", rf"\bfield (?:named|called) (?P<names>{TOKEN})", "field"),
    _cue("unit-after", rf"\b(?P<names>{TOKEN}) (?P<unit>{UNIT})\b", "unit"),
    _cue("unit-before", rf"(?:\[the |\b){UNIT_BEFORE}(?P<names>{TOKEN})", "unit"),
    # Only "in X country": "the country of Veṅgī" is the eulogy's, which is not read.
    _cue("country-in", rf"\bin (?P<names>{TOKEN}) country\b", "unit"),
    _cue(
        "resident-of",
        rf"\b(?:resident|inhabitant|native)s? of (?:the village (?:named )?)?(?P<names>{TOKEN})",
        "settlement",
    ),
    # Not the first word of a district's name: "who reside in Velanāṇṭi Palliya
    # district" addresses the district's householders.
    _cue(
        "residing-in",
        rf"\b(?:residing|who resides?|living|dwelling) in (?:the village (?:named )?)?"
        rf"(?P<names>(?>{TOKEN}))(?! {TOKEN} (?:{UNIT})\b)",
        "settlement",
    ),
    _cue(
        "border-of",
        rf"\bborder of (?:the village (?:named )?)?(?P<names>{TOKEN})",
        "settlement",
    ),
    _cue(
        "fields-of",
        rf"\b(?:perimeter of|fields(?: \[[^\]]+\])? (?:of|in)|juncture of) "
        rf"(?:this settlement,? (?:and )?)?(?:\[the villages?\] )?(?P<names>{LIST})",
        "settlement",
    ),
    _cue("between", rf"\bbetween (?P<names>{TOKEN} and {TOKEN})", "settlement"),
    _cue("road-to", rf"\broad to (?P<names>{TOKEN})", "settlement"),
    _cue("field-in", rf"\bfield in (?P<names>{TOKEN})", "settlement"),
    _cue(
        "boundary-bare",
        rf"{TO_THE}(?:,| is| are)(?: the (?:border|boundary) is)?(?: it is)?(?: up to)? "
        rf"(?P<names>{LIST})",
        "boundary",
        multiword=True,
    ),
    _cue(
        "border-is",
        rf"\b(?:border|boundary) is (?:up to )?(?P<names>{LIST})",
        "boundary",
    ),
    _cue(
        "water-named", rf"\b(?:{WATER})s? (?:named|called) (?P<names>{LIST})", "water"
    ),
    _cue(
        "water-after", rf"\b(?P<names>{TOKEN}) (?:{WATER})\b", "water", multiword=True
    ),
    _cue("field-after", rf"\b(?P<names>{TOKEN}) field\b", "field", multiword=True),
    _cue("river-named", rf"\briver (?:named|called) (?P<names>{TOKEN})", "river"),
    _cue("river-after", rf"\b(?P<names>{TOKEN}) river\b", "river"),
    _cue("river-before", rf"\b(?:the )?\[?river\]? (?P<names>{TOKEN})", "river"),
)

BOUNDARY = re.compile(
    # "on the northern bank" and "to the east of the village" locate land rather
    # than list its neighbours, so neither counts.
    rf"\b(?:(?:to the|tot he) {DIRECTION}\b(?! of (?:the|that|this) village\b(?! is\b))"
    rf"|on the {DIRECTION},"
    rf"|(?:{DIRECTION} (?:boundary|border|demarcation)"
    rf"|(?:boundary|border) on the {DIRECTION}|boundaries)\b)",
    re.IGNORECASE,
)
RESIDENCE = re.compile(
    r"\b(?:resident|residents|residing|reside|resides|inhabitant|native|dwelling|living)\b[^,]*$"
)
GRANT = re.compile(r"\b(?:given|granted|donated|bestowed|gave|give|grant|presented)\b")
CLAUSE_BREAK = re.compile(r"[.;:—]")
LAND = re.compile(r"\b(?:fields?|plots?|homesteads?|land|orchard)\b")
# The land comes first and the village is where it lies: "a field … at the
# village named X", "a plot … to the south of the village named X", "the hamlet
# named Y of the village X" (00046). Not in LAND: a village given "with its
# hamlets" is still given whole.
LAND_THEN_VILLAGE = re.compile(
    r"\b(?:fields?|plots?|homesteads?|land|orchard|hamlet)\b"
    rf"[^.]*?(?:\bat|\bin|\bof|(?:to the|in the) {DIRECTION}(?: direction)? of)"
    r" (?:\[?the village\]? |the village (?:named |called )?|\[the village\] )?$"
)


# Capitalised words a cue can catch that name no place: sentence openers, and
# "Brahmin" in "the Kuduti Brahmin field".
NOT_NAMES = frozenset(
    {"A", "An", "To", "The", "This", "That", "His", "Her", "Its"}
    | {"Brahmin", "Brahmins", "Brahmin’s"}
)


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
        _widen(text, offset + m.start(), offset + m.end())
        if cue.multiword
        else (m.group(), offset + m.start())
        for m in re.finditer(TOKEN, match.group("names"))
        if _is_name(m.group())
    ]
    return [
        Mention(
            name=name,
            start=start,
            kind=cue.kind,
            rule=cue.rule,
            role=_role(cue, text, start),
            container=_container(text, start, start + len(name))
            if cue.kind == "settlement"
            else "",
        )
        for name, start in names
    ]


def _is_name(word: str) -> bool:
    return word[0].isupper() and word not in NOT_NAMES


LEFT_WORD = re.compile(rf"(?<![\ẁ-ͯ])({TOKEN}) $")
RIGHT_WORD = re.compile(rf" ({TOKEN})")


def _widen(text: str, start: int, end: int) -> tuple[str, int]:
    """Grow a one-word name over the capitalised words beside it."""
    while (left := LEFT_WORD.search(text, 0, start)) and _is_name(left.group(1)):
        start = left.start(1)
    while (right := RIGHT_WORD.match(text, end)) and _is_name(right.group(1)):
        end = right.end(1)
    return text[start:end], start


def _clause_before(text: str, start: int) -> str:
    breaks = [m.end() for m in CLAUSE_BREAK.finditer(text, 0, start)]
    return text[breaks[-1] if breaks else 0 : start]


def _role(cue: Cue, text: str, start: int) -> str:
    if cue.kind == "unit":
        return "administrative unit"
    if cue.kind == "river":
        return "river"
    if cue.rule == "issued-from":
        return "place of issue"
    before = _clause_before(text, start)
    if cue.rule in ("resident-of", "residing-in") or RESIDENCE.search(before):
        return "residence"
    if cue.kind == "boundary" or cue.rule == "border-of" or BOUNDARY.search(before):
        return "boundary"
    if cue.kind == "settlement" and _locates_a_gift(text, start):
        return "grant locality"
    if GRANT.search(before) or GRANT.search(text[start : start + 200].split(".")[0]):
        return "granted" if cue.kind in ("settlement", "field") else ""
    return ""


def _locates_a_gift(text: str, start: int) -> bool:
    """A village named as where a given field or plot lies, not as the gift.

    "has given a padanta field in the southern direction of the village
    Nutulapaṟu"; "at the village named Jaḷayūru, …, a field".
    """
    sentence = text[text.rfind(".", 0, start) + 1 : start]
    rest = text[start:].split(".")[0]
    clause_after = CLAUSE_BREAK.split(rest)[0]
    gift = GRANT.search(sentence) or GRANT.search(rest)
    return bool(gift) and (
        bool(LAND_THEN_VILLAGE.search(sentence))
        or bool(LAND.search(clause_after))
        or bool(AT_VILLAGE.search(sentence) and SIDE_OF_IT.search(clause_after))
    )


# "given, at the village named X …, in the southeastern direction of the village".
AT_VILLAGE = re.compile(r"\bat (?:the village (?:named |called )?|\[the village\] )$")
SIDE_OF_IT = re.compile(rf"\bin the {DIRECTION} direction\b")


# A unit as written, gloss and all: "Guddavādi district [viṣaya]", "Paḷḷi
# country [rāṣṭra]", "[the district] Kammarāṣṭra".
UNIT_PHRASE = (
    rf"{TOKEN} (?:{UNIT}|country)(?: \[[^\]]+\])?|(?:\[the )?{UNIT_BEFORE}{TOKEN}"
)
# After the village: "X in Y district", "X [which lies] in [the district] Y".
CONTAINER_AFTER = re.compile(
    r"^,? (?:\[which lies\] |\[located\] |located )?(?:with)?in (?:the )?"
    rf"(?:prosperous )?(?P<raw>{UNIT_PHRASE})"
)
# Before it: "In the Y district [viṣaya], at the village named X",
# "namely Y district, at the village named X".
CONTAINER_BEFORE = re.compile(
    rf"\b(?:[Ii]n|namely) (?:the )?(?P<raw>{UNIT_PHRASE}),? (?:at |there is )?"
    r"(?:a |the )?(?:village|hamlet)s? (?:named |called |of )?$"
)


def _container(text: str, start: int, end: int) -> str:
    match = CONTAINER_AFTER.match(text[end:]) or CONTAINER_BEFORE.search(
        text, max(0, start - 150), start
    )
    raw = match.group("raw") if match else ""
    return raw if _names_a_place(raw) else ""


def _names_a_place(raw: str) -> bool:
    # "your district" refers back to the addressees and names no place.
    return any(w[0].isupper() for w in re.sub(r"\[[^\]]+\]", "", raw).split())
