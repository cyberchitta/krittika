"""Find donees in an English translation of a charter.

A donee clause is read as a run of segments, each opening at "to NAME" in a
sentence that grants something, and closing at the next such opening or the
end of the sentence. The fields of a donee (gotra, school, residence,
father, grandfather) are read only inside its own segment, so the king's
eulogy, which carries the dynasty's own gotra, is never read as a donee's.

A gotra or school named anywhere in a segment is given to its donee, even
when the clause attaches it to his father or grandfather: the gotra is
inherited in the male line, so the reading stands for the donee too.
"""

import re
from dataclasses import dataclass, replace

UPPER = "A-ZĀĪŪĒŌṚṜḶḸṢŚṆṄÑḌṬḤṀḺṞḎṮ"
LETTER = r"[\w\u0300-\u036f]"
CAP = rf"[{UPPER}]{LETTER}*(?:[-’']{LETTER}+)*(?:\(\?\))?"
GRANT_SENTENCE = re.compile(
    r"[^.]*\b(?:given|granted|donated|bestowed|gave|give|grant)\b[^.]*"
)
DETERMINER = (
    r"the|a|his|this|that|these|those|clever|worthy|celebrated|powerful|divine|"
    r"caturvedin|dvivedin"
)
START = re.compile(
    rf"\bto (?:(?:{DETERMINER}) )?(?:[a-z]+-[a-z]+ )?(?P<run>(?:{CAP}(?: \[[^\]]+\])? )*{CAP})(?P<next> [\w\u0300-\u036f]+)?"
)
# A second donee joined to the first: "to Svāmiyaśas and Viṣṇuyaśas".
AND = re.compile(rf" and (?:to )?(?:the )?(?P<run>{CAP})(?P<next> [\w\u0300-\u036f]+)?")
# Words before "to" that make it something other than the recipient of a gift.
NOT_AFTER = frozenset(
    {
        "belongs",
        "belonging",
        "devoted",
        "dedicated",
        "way",
        "came",
        "went",
        "birth",
        "comparable",
        "equal",
        "is",
        "as",
        "become",
        "known",
    }
)
# Words after the name that make it a gotra, a school or a group, not a person.
NOT_BEFORE = frozenset(
    {
        "gotra",
        "gotras",
        "school",
        "sūtra",
        "caraṇa",
        "Brahmins",
        "settlement",
        "holding",
    }
)
INSTITUTION = frozenset({"temple", "monastery"})
HONORIFIC = frozenset(
    {"Reverend", "Master", "Lord", "Venerable", "His", "Reverence", "Majesty"}
)

NUMBER = (
    r"two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|"
    r"twenty-four|thirty|thirty-two|forty|fifty|hundred|a hundred|\d+"
)
COLLECTIVE = re.compile(
    rf"\bto (?:these |the )?(?:(?P<count>{NUMBER}) )?(?:{CAP} )?Brahmins\b",
    re.IGNORECASE,
)
GOTRA = re.compile(rf"\b(?P<raw>{CAP}) gotra\b")
SCHOOL = re.compile(rf"\b(?P<raw>{CAP} (?:school|sūtra|śākhā|caraṇa))\b")
RESIDENCE = re.compile(
    rf"\b(?:resident|inhabitant|native)s? of (?:the (?:village|monastery) (?:named |of )?)?(?P<name>{CAP})"
    rf"|\bresiding in (?:the village (?:named )?)?(?P<name2>{CAP})"
)
KIN = rf"(?:the )?(?:[a-z]+ ){{0,2}}(?P<run>(?:{CAP} )*{CAP})"
FATHER = re.compile(rf"(?<!grand)\bson of {KIN}")
GRANDFATHER = re.compile(rf"\bgrandson of {KIN}")


@dataclass(frozen=True)
class DoneeMention:
    name: str
    start: int
    father: str
    grandfather: str
    gotra_raw: str
    school_raw: str
    residence: str
    residence_start: int


@dataclass(frozen=True)
class Collective:
    count_raw: str
    gotra_raw: str
    school_raw: str
    start: int


def donees(text: str) -> tuple[DoneeMention, ...]:
    return tuple(
        d
        for s in GRANT_SENTENCE.finditer(text)
        for d in _in_sentence(s.group(), s.start())
    )


def collectives(text: str) -> tuple[Collective, ...]:
    return tuple(
        _collective(m, s.group(), s.start())
        for s in GRANT_SENTENCE.finditer(text)
        for m in COLLECTIVE.finditer(s.group())
    )


def _collective(match: re.Match[str], sentence: str, offset: int) -> Collective:
    rest = sentence[match.end() :]
    return Collective(
        count_raw=match.group("count") or "",
        gotra_raw=_first(GOTRA, rest[:120], "raw"),
        school_raw=_first(SCHOOL, match.group() + rest[:120], "raw"),
        start=offset + match.start(),
    )


def _in_sentence(sentence: str, offset: int) -> list[DoneeMention]:
    firsts = [m for m in START.finditer(sentence) if _opens_donee(m, sentence)]
    seconds = [AND.match(sentence, m.end("run")) for m in firsts]
    starts = sorted(
        [*firsts, *(m for m in seconds if m and _opens_donee(m, sentence))],
        key=lambda m: m.start(),
    )
    ends = [m.start() for m in starts[1:]] + [len(sentence)] * bool(starts)
    found = [
        _donee(
            _name(m),
            offset + m.start("run"),
            sentence[m.end("run") : end],
            offset + m.end("run"),
        )
        for m, end in zip(starts, ends, strict=True)
    ]
    joined = [
        sentence[m.end("run") : end].strip(" ,") in ("", "and", "and to")
        for m, end in zip(starts, ends, strict=True)
    ]
    return [
        _shared(d, found[i + 1]) if joined[i] and i + 1 < len(found) else d
        for i, d in enumerate(found)
    ]


def _shared(first: DoneeMention, second: DoneeMention) -> DoneeMention:
    """Donees joined by "and" share what follows the second of them."""
    return replace(second, name=first.name, start=first.start)


def _opens_donee(match: re.Match[str], sentence: str) -> bool:
    before = sentence[: match.start()].split()
    after = (match.group("next") or "").strip()
    return (
        not (before and before[-1].strip(",—") in NOT_AFTER)
        and after not in NOT_BEFORE
        and bool(_name(match))
        and not _name(match).endswith("Brahmins")
    )


def _name(match: re.Match[str]) -> str:
    """The run of capitalised words, without the translator's honorifics and glosses."""
    words = [
        w
        for w in re.sub(r" ?\[[^\]]+\]", "", match.group("run")).split()
        if w not in HONORIFIC
    ]
    after = (match.group("next") or "").strip()
    return " ".join([*words, after] if after in INSTITUTION and words else words)


def _donee(name: str, start: int, segment: str, segment_start: int) -> DoneeMention:
    residence = RESIDENCE.search(segment)
    group = ("name" if residence.group("name") else "name2") if residence else ""
    return DoneeMention(
        name=name,
        start=start,
        father=_kin(FATHER, segment),
        grandfather=_kin(GRANDFATHER, segment),
        gotra_raw=_first(GOTRA, segment, "raw"),
        school_raw=_first(SCHOOL, segment, "raw"),
        residence=residence.group(group) if residence else "",
        residence_start=segment_start + residence.start(group) if residence else -1,
    )


def _kin(pattern: re.Pattern[str], segment: str) -> str:
    """The last capitalised word after "son of": the name, past any epithet."""
    run = _first(pattern, segment, "run")
    return run.split()[-1] if run else ""


def _first(pattern: re.Pattern[str], text: str, group: str) -> str:
    match = pattern.search(text)
    return match.group(group) if match else ""
