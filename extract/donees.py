"""Find donees in an English translation of a charter.

A donee clause is read as a run of segments, each opening at "to NAME" in a
sentence that grants something, and closing at the next such opening or the
end of the sentence. The fields of a donee (gotra, school, residence,
father, grandfather) are read only inside its own segment, so the king's
eulogy, which carries the dynasty's own gotra, is never read as a donee's.
Where the name follows its lineage ("to the grandson of A, son of B, namely
C"), the segment opens at that "to", and the lineage is read for kin too.

A gotra or school named anywhere in a segment is given to its donee, even
when the clause attaches it to his father or grandfather: the gotra is
inherited in the male line, so the reading stands for the donee too. A
residence is not inherited, so it is read only before the lineage starts.

Names are shortened for matching: titles and glosses leave `name`, and a
father or grandfather is his last capitalised word. Each also keeps the
words as the editor wrote them, in its `_raw` field.
"""

import re
from dataclasses import dataclass, replace

UPPER = "A-ZĀĪŪĒŌṚṜḶḸṢŚṆṄÑḌṬḤṀḺṞḎṮ"
LETTER = r"[\w\u0300-\u036f]"
CAP = rf"[{UPPER}]{LETTER}*(?:[-’']{LETTER}+)*(?:\(\?\))?"
GRANT_SENTENCE = re.compile(
    r"[^.]*\b(?:given|granted|donated|donation|bestowed|gave|give|grant|presented|shares?)\b[^.]*"
)
DETERMINER = (
    r"the|a|his|this|that|these|those|clever|worthy|celebrated|powerful|divine|"
    r"caturvedin|dvivedin|kramavid"
)
# `phrase` is the name as written, titles and glosses included.
START = re.compile(
    rf"\b[Tt]o (?P<phrase>(?:(?:{DETERMINER}) )?(?:[a-z]+-[a-z]+ )?(?P<run>(?:{CAP}(?: \[[^\]]+\])? )*{CAP}))(?P<next> [\w\u0300-\u036f]+)?"
)
# "to the grandson of A, son of B, namely C": the name comes after the lineage.
# A bare "namely" also introduces kings, so it opens a donee only after one.
NAMELY = re.compile(
    rf"\bnamely (?!to )(?P<phrase>(?:(?:{DETERMINER}) )?(?:[a-z]+-[a-z]+ )?"
    rf"(?P<run>(?:{CAP}(?: \[[^\]]+\])? )*{CAP}))(?P<next> [\w\u0300-\u036f]+)?"
)
# "To that one named Kucena", "to this one with the excellent name Kuppanayya",
# "to the woman known as Callavā": the editor's wording for a donee who is
# not introduced by his lineage, usually an officer or a general.
ONE_NAMED = r"(?:the|that|this) (?:one|person|woman|man) (?:with the excellent name|named|known as|renowned as)"
NAMED = re.compile(
    rf"\b[Tt]o {ONE_NAMED} (?P<phrase>(?P<run>(?:{CAP}(?: \[[^\]]+\])? )*{CAP}))"
    # The whole word, so a shortened one cannot slip past the epithet check.
    rf"(?![-’'\w\u0300-\u036f])(?!,? {CAP} by name)(?P<next> [\w\u0300-\u036f]+)?"
)
# An epithet first, then the name: "to a borderland soldier … of Prince
# Ballaladeva, Boddiya by name", "to the one renowned as …-Mahārāja, Aṁkaya by name".
BY_NAME = re.compile(
    rf"\b[Tt]o (?:a|an|the) [^,;]*?, (?P<phrase>(?P<run>{CAP}))(?P<next>) by name\b"
)
NAMELY_BEFORE = re.compile(
    rf"(?:\bnamely|\[namely,?\]) (?:to )?(?:(?:{DETERMINER}) )?(?:[a-z]+-[a-z]+ )?"
    rf"(?:(?:one|person|woman|man) [^,;]*, )?$"
)
LINEAGE = re.compile(r"\b[Tt]o (?:the (?:(?:great-)?grand)?sons? of|these)\b")
# A later donee in a list set off by semicolons: "; Jeṣṭhaśarman, resident of".
LISTED = re.compile(
    rf"; (?:and )?(?P<phrase>(?P<run>{CAP}))(?P<next>)(?=,? (?:a )?(?:resident of|of the) )"
)
# A donee named by his kinship to the one before: "to his son Agniśarman",
# "to the latter’s dear younger brother Dāmaśarman", "to their sister’s son,
# Viṣṇuśarman". The kin words go to `relation_to`, as written.
KIN_DONEE = re.compile(
    r"\b[Tt]o (?:his|her|their|the latter[’']s) "
    r"(?P<relation>(?:[a-z’']+ ){0,2}(?:sons?|brothers?|husband|nephew|grandsons?)),? "
    rf"(?P<phrase>(?P<run>(?:{CAP}(?: \[[^\]]+\])? )*{CAP}))(?P<next> [\w\u0300-\u036f]+)?"
)
# "to this X" after X was named: the same donee, not a second one (00054).
RESUMED = re.compile(r"(?:this|that) ")
# A second donee joined to the first: "to Svāmiyaśas and Viṣṇuyaśas".
AND = re.compile(
    rf" and (?:to )?(?P<phrase>(?:the )?(?P<run>{CAP}))(?P<next> [\w\u0300-\u036f]+)?"
)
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
        "equivalent",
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
# Titles, and the king's "I" in "To that Gaṇḍanārāyaṇa I have granted": the
# editor writes a regnal number in brackets, "[I]", so a bare "I" is never one.
HONORIFIC = frozenset(
    {"Reverend", "Master", "Lord", "Venerable", "His", "Reverence", "Majesty"}
    | {"Minister", "Kramavid", "Dvivedin", "Trivedin", "Caturvedin", "I"}
    # His Vedic branch, the White Yajurveda (00090); kept in `name_raw`.
    | {"Vājasaneyin"}
)

NUMBER = (
    r"two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|"
    r"twenty-four|thirty|thirty-two|forty|fifty|hundred|a hundred|\d+"
)
COLLECTIVE = re.compile(
    rf"\bto (?:these |the )?(?:(?P<count>{NUMBER}) )?(?:{CAP} )?Brahmins\b",
    re.IGNORECASE,
)
# "the Bhāradvāja gotra", or closed up: "the Bhāradvājagotra".
GOTRA = re.compile(
    rf"\b(?P<raw>{CAP}(?= gotra\b)|[{UPPER}][\w\u0300-\u036f\-’']+?(?=gotra\b))"
)
SCHOOL = re.compile(rf"\b(?P<raw>{CAP} (?:school|sūtra|śākhā|caraṇa))\b")
RESIDENCE = re.compile(
    rf"\b(?:resident|inhabitant|native)s? of (?:the (?:village|monastery) (?:named |of )?)?(?P<name>{CAP})"
    rf"|\bresiding in (?:the village (?:named )?)?(?P<name2>{CAP})"
)
KIN = rf"(?P<phrase>(?:the )?(?:[a-z]+ ){{0,2}}(?P<run>(?:{CAP} )*{CAP}))"
# Not "son of the lady called Pammavā": that is his mother (00044).
FATHER = re.compile(rf"(?<!grand)\bsons? of (?!the (?:lady|woman|queen) ){KIN}")
# "grandson of B", or the father's own father: "son of A who in turn is the
# son of, and as meritorious as, B", "who was in turn son of B".
GRANDFATHER = re.compile(
    rf"(?:\bgrandsons? of|\bin turn (?:is |was )?(?:the )?son of(?:,[^,]*,)?) {KIN}"
)
# Where the lineage starts in a segment; a residence after it is an ancestor's.
LINEAGE_IN_SEGMENT = re.compile(r"\b(?:grand)?sons? of\b")


# "To him we have granted …", after the donee's lineage and praise (ask
# 2026-12-13-anaphora, owner 2026-12-14: resolve by rule and mark it).
TO_HIM = re.compile(r"\b(?:[Tt]o (?:him|this man)\b|(?:granted|given) to him\b)")
# How the praise introduces the man "him" refers to: "He had a son, this one
# named Paṇḍiya", "is named Vajra", "His son in turn is the krama reciter
# Reverend Viddamayya", "this Bhaṇḍanāditya". The last before "To him" is taken.
ANTECEDENT = re.compile(
    rf"\bhad a son,? (?:this one )?(?:named |called )?(?P<a>{CAP})"
    rf"|\bis named (?P<b>{CAP})"
    rf"|\b(?:[Hh]is|[Tt]he(?: dear)?) son\b[^.;]{{0,200}}?\b(?:is|was) "
    rf"(?:the (?:(?!of\b)[a-z-]+ ){{0,3}})?(?:(?:Reverend|Master|Lord) )?(?P<c>{CAP})"
    rf"|\bthis (?P<d>{CAP})"
)
# The praise can run long: 00049 names Vajra about 3,200 characters before.
LOOKBACK = 4000


def antecedent(text: str, end: int) -> tuple[str, int] | None:
    """The man a "To him" at `end` refers back to: the last one the praise introduces."""
    found = list(ANTECEDENT.finditer(text, max(0, end - LOOKBACK), end))
    if not found:
        return None
    last = found[-1]
    group = last.lastgroup or ""
    return last.group(group), last.start(group)


@dataclass(frozen=True)
class DoneeMention:
    name: str
    name_raw: str
    relation: str
    start: int
    father: str
    father_raw: str
    grandfather: str
    grandfather_raw: str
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


@dataclass(frozen=True)
class Opening:
    """Where a donee is introduced: the name, and any lineage written before it."""

    match: re.Match[str]
    head: str
    at: int


def _in_sentence(sentence: str, offset: int) -> list[DoneeMention]:
    starts = _openings(sentence)
    ends = [o.at for o in starts[1:]] + [len(sentence)] * bool(starts)
    found = [
        _donee(
            _name(o.match),
            o.match.group("phrase"),
            o.match.groupdict().get("relation") or "",
            offset + o.match.start("run"),
            sentence[o.match.end("run") : end],
            offset + o.match.end("run"),
            o.head,
        )
        for o, end in zip(starts, ends, strict=True)
    ]
    joined = [
        sentence[o.match.end("run") : end].strip(" ,") in ("", "and", "and to")
        for o, end in zip(starts, ends, strict=True)
    ]
    return [_join(found, joined, i) for i in range(len(found))]


def _openings(sentence: str) -> list[Opening]:
    named = [m for m in NAMELY.finditer(sentence) if _opening(sentence, m, 0).head]
    openers = [
        m
        for m in [
            *START.finditer(sentence),
            *KIN_DONEE.finditer(sentence),
            *NAMED.finditer(sentence),
            *BY_NAME.finditer(sentence),
            *named,
        ]
        if _opens_donee(m, sentence)
    ]
    # A list continues only a donee already opened in the sentence.
    begun = min((m.start() for m in openers), default=len(sentence))
    listed = [m for m in LISTED.finditer(sentence, begun) if _opens_donee(m, sentence)]
    firsts = [*openers, *listed]
    seconds = [AND.match(sentence, m.end("run")) for m in firsts]
    ordered = sorted(
        [*firsts, *(m for m in seconds if m and _opens_donee(m, sentence))],
        key=lambda m: m.start("run"),
    )
    starts = [m for i, m in enumerate(ordered) if not _resumes(m, ordered[:i])]
    floors = [0, *(m.end("run") for m in starts)]
    return [_opening(sentence, m, f) for m, f in zip(starts, floors, strict=False)]


def _resumes(match: re.Match[str], earlier: list[re.Match[str]]) -> bool:
    """ "—to this Maṇḍaśarman" names again a donee opened earlier in the sentence."""
    return bool(RESUMED.match(match.group("phrase"))) and _name(match) in {
        _name(e) for e in earlier
    }


def _opening(sentence: str, match: re.Match[str], floor: int) -> Opening:
    before = sentence[floor : match.start("run")]
    lineage = LINEAGE.search(before) if NAMELY_BEFORE.search(before) else None
    if not lineage:
        return Opening(match, "", match.start())
    return Opening(match, before[lineage.start() :], floor + lineage.start())


def _join(found: list[DoneeMention], joined: list[bool], i: int) -> DoneeMention:
    """Donees joined by "and" share what follows the second and precedes the first."""
    d = found[i]
    if joined[i] and i + 1 < len(found):
        first = replace(
            found[i + 1],
            name=d.name,
            name_raw=d.name_raw,
            relation=d.relation,
            start=d.start,
        )
        return _kin_from(first, d)
    return _kin_from(d, found[i - 1]) if i and joined[i - 1] else d


def _kin_from(d: DoneeMention, other: DoneeMention) -> DoneeMention:
    return replace(
        d,
        father=d.father or other.father,
        father_raw=d.father_raw or other.father_raw,
        grandfather=d.grandfather or other.grandfather,
        grandfather_raw=d.grandfather_raw or other.grandfather_raw,
    )


def _opens_donee(match: re.Match[str], sentence: str) -> bool:
    before = sentence[: match.start()].split()
    after = (match.group("next") or "").strip()
    return (
        not (
            before
            and before[-1].strip(",—") in NOT_AFTER
            # "as well as to X" adds a donee; only a bare "as to" does not.
            and before[-3:] != ["as", "well", "as"]
        )
        and after not in NOT_BEFORE
        and bool(_name(match))
        # "to clever Brahmin pupils" names a class of people, not a person.
        and _name(match).split()[-1] not in ("Brahmin", "Brahmins")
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


def _donee(
    name: str,
    name_raw: str,
    relation: str,
    start: int,
    segment: str,
    segment_start: int,
    head: str,
) -> DoneeMention:
    lineage = LINEAGE_IN_SEGMENT.search(segment)
    residence = RESIDENCE.search(
        segment, 0, lineage.start() if lineage else len(segment)
    )
    group = ("name" if residence.group("name") else "name2") if residence else ""
    father = _first(FATHER, head, "phrase") or _first(FATHER, segment, "phrase")
    grandfather = _first(GRANDFATHER, head, "phrase") or _first(
        GRANDFATHER, segment, "phrase"
    )
    return DoneeMention(
        name=name,
        name_raw=name_raw,
        relation=relation,
        start=start,
        father=_kin(father),
        father_raw=father,
        grandfather=_kin(grandfather),
        grandfather_raw=grandfather,
        gotra_raw=_first(GOTRA, segment, "raw") or _first(GOTRA, head, "raw"),
        school_raw=_first(SCHOOL, segment, "raw") or _first(SCHOOL, head, "raw"),
        residence=residence.group(group) if residence else "",
        residence_start=segment_start + residence.start(group) if residence else -1,
    )


def _kin(phrase: str) -> str:
    """The last capitalised word of a kin phrase: the name, past any epithet."""
    run = [w for w in phrase.split() if w[0].isupper()]
    return run[-1] if run else ""


def _first(pattern: re.Pattern[str], text: str, group: str) -> str:
    match = pattern.search(text)
    return match.group(group) if match else ""
