"""Turn one charter's English translation into attestation, grant and donee rows.

Corpus modules supply the inscription's identity and dates; this module
applies the place and donee rules and links their results through IDs.
One grant row is made per charter that grants something to someone. A
charter recording several separate gifts, or sub-grants, gets only the
first for now: splitting them is a later rule.
"""

import re
from dataclasses import dataclass

from extract.dharma_tei import Edition, Paragraph
from extract.donees import (
    GRANT_SENTENCE,
    TO_HIM,
    Collective,
    DoneeMention,
    antecedent,
    collectives,
    donees,
)
from extract.places import LAND, Mention, mentions
from extract.schema import Attestation, Donee, Grant, name_search, stable_id

# "fee of all taxes" is the edition's typo for "free" (00095).
EXEMPT = re.compile(
    r"\b(?:remission of all (?:taxes|burdens)"
    r"|exempt(?:ed|ion)?(?: \[[^\]]+\])? (?:from|of) all (?:taxes|burdens|revenue)"
    r"|(?:free|fee) of (?:all )?taxes|all exemptions)\b"
)
EXTENT = re.compile(
    r"\[?\b(?:sufficient\]? for sowing\]?|sowable with) [^,.;]*?"
    r"\b(?:khaṇḍik[aā]s?|nivartanas?|puṭṭis?|tūmus?|maṟuntrus?)\b"
    r"(?: of [a-z]+(?: seed)?)?"
)
COUNTS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "twenty": 20,
    "twenty-four": 24,
    "thirty": 30,
    "thirty-two": 32,
    "forty": 40,
    "fifty": 50,
    "hundred": 100,
    "a hundred": 100,
}


@dataclass(frozen=True)
class Rows:
    attestations: tuple[Attestation, ...]
    grants: tuple[Grant, ...]
    donees: tuple[Donee, ...]


@dataclass(frozen=True)
class Placed:
    """A mention with the row it became, so donees can point at it."""

    paragraph: int
    mention: Mention
    row: Attestation


def rows(ins_id: str, edition: Edition, dates: tuple[str, str]) -> Rows:
    placed = [
        Placed(i, m, _attestation(ins_id, p, m, dates))
        for i, p in enumerate(edition.translation)
        for m in mentions(p.text)
    ]
    grant = _grant(ins_id, edition, placed)
    people = _donees(ins_id, edition, placed, grant.grant_id)
    gives = bool(grant.land_att_id or people)
    return Rows(
        attestations=tuple(p.row for p in placed),
        grants=(grant,) if gives else (),
        donees=people if gives else (),
    )


def tax_status(text: str) -> str:
    """ "exempt" where the charter remits all taxes, else unknown."""
    return "exempt" if EXEMPT.search(text) else ""


def donee_key(name_raw: str) -> str:
    """The donee's name as his ID sees it: the capitalised words as written.

    Not the shortened `name`, which moves whenever the title list does, and
    not the leading "the" or "that", which move with the list of words a
    donee may follow. Titles and glosses stay, so the key changes only with
    the text.
    """
    words = name_raw.split()
    first = next(i for i, w in enumerate(words) if w[0].isupper())
    return " ".join(words[first:])


def locus(paragraph: Paragraph) -> str:
    return f"translation {paragraph.lines}"


def _attestation(
    ins_id: str, p: Paragraph, m: Mention, dates: tuple[str, str]
) -> Attestation:
    where = locus(p)
    return Attestation(
        att_id=stable_id(
            ins_id, "a", where, m.name, p.text.count(m.name, 0, m.start) + 1
        ),
        ins_id=ins_id,
        name_raw=m.name,
        name_search=name_search(m.name),
        name_role=m.role,
        container_raw=m.container,
        neighbours_raw="",
        water_raw="",
        date_ce_min=dates[0],
        date_ce_max=dates[1],
        locus=where,
        rule=m.rule,
    )


def _grant(ins_id: str, edition: Edition, placed: list[Placed]) -> Grant:
    read = next(
        (p for p in placed if p.mention.role in ("granted", "grant locality")), None
    )
    referred = None if read else _land_referred(edition, placed)
    land, object_granted, rule = (
        (read, _object(read), read.mention.rule)
        if read
        else (*referred, "land-anaphora")
        if referred
        else (None, "", "")
    )
    text = " ".join(p.text for p in edition.translation)
    extent = EXTENT.search(text)
    return Grant(
        grant_id=f"{ins_id}-g1",
        ins_id=ins_id,
        parent_grant_id="",
        grant_type="",
        object_granted=object_granted,
        extent_raw=extent.group() if extent else "",
        extent_nivartanas="",
        tax_status=tax_status(text),
        land_att_id=land.row.att_id if land else "",
        locus=land.row.locus if land else "",
        rule=rule,
    )


# "this village" as what is given, or as where the given field lies (ask
# 2026-12-13-anaphora, owner 2026-12-14). Not "the headmanship of this village",
# an office, and not "this village Varppoṁgu", which names it.
VERB = r"(?:given|granted|donated|presented|converted)"
THIS_VILLAGE = r"this (?:very )?village\b(?! [A-ZĀĪŪŚṢṆḌṬḶṚ])"
THIS_GIVEN = re.compile(
    rf"\b{VERB} (?:\w+ ){{0,2}}?{THIS_VILLAGE}"
    rf"|(?<!of ){THIS_VILLAGE}[^.;]{{0,60}}?\b(?:has|have) been {VERB}"
    rf"|\b(?P<field>fields?|plots?|land)\b[^.;]{{0,80}}?\bof {THIS_VILLAGE}"
)
# A donee's residence is no antecedent: "a resident of the village Ceṟupūra".
DONEES_HOME = re.compile(
    r"\b(?:residents?|natives?|inhabitants?) of (?:the (?:village|monastery) (?:named |of )?)?$"
)


def _land_referred(edition: Edition, placed: list[Placed]) -> tuple[Placed, str] | None:
    """The village "this village" refers back to, and what of it was given.

    The last village named before it, usually the one whose householders the
    charter addresses. The grant's `rule` says `land-anaphora`.
    """
    paragraphs = edition.translation
    text = " ".join(p.text for p in paragraphs)
    given = THIS_GIVEN.search(text)
    if not given:
        return None
    starts = _offsets(paragraphs)
    before = [
        x
        for x in placed
        if x.mention.kind == "settlement"
        and starts[x.paragraph] + x.mention.start < given.start()
        and not DONEES_HOME.search(
            paragraphs[x.paragraph].text[: x.mention.start][-60:]
        )
    ]
    if not before:
        return None
    field = given.group("field") or LAND.search(text[given.end() : given.end() + 60])
    return before[-1], "field" if field else "village"


def _offsets(paragraphs: tuple[Paragraph, ...]) -> list[int]:
    """Where each paragraph starts in the paragraphs joined by single spaces."""
    return [
        sum(len(q.text) + 1 for q in paragraphs[:i]) for i in range(len(paragraphs))
    ]


def _object(land: Placed) -> str:
    # A village that only locates the gift was not itself given: the gift is land in it.
    if land.mention.role == "grant locality":
        return "field"
    return {"settlement": "village", "field": "field"}.get(land.mention.kind, "")


def _donees(
    ins_id: str, edition: Edition, placed: list[Placed], grant_id: str
) -> tuple[Donee, ...]:
    people = [
        _person(ins_id, i, p, d, placed, grant_id)
        for i, p in enumerate(edition.translation)
        for d in donees(p.text)
    ]
    if people:
        return tuple(people)
    referred = _referred(ins_id, edition, grant_id)
    if referred:
        return referred
    groups = [(p, c) for p in edition.translation for c in collectives(p.text)]
    counted = [(p, c) for p, c in groups if c.count_raw]
    # "to be donated to Brahmins" recurs through a charter; one group is one donee.
    return tuple(_group(ins_id, p, c, grant_id) for p, c in (counted or groups[:1]))


def _person(
    ins_id: str,
    i: int,
    p: Paragraph,
    d: DoneeMention,
    placed: list[Placed],
    grant_id: str,
) -> Donee:
    origin = next(
        (
            x.row.att_id
            for x in placed
            if x.paragraph == i and x.mention.start == d.residence_start
        ),
        "",
    )
    where = locus(p)
    return Donee(
        donee_id=stable_id(
            ins_id,
            "d",
            where,
            (key := donee_key(d.name_raw)),
            p.text.count(key, 0, d.start) + 1,
        ),
        grant_id=grant_id,
        name=d.name,
        name_raw=d.name_raw,
        father=d.father,
        father_raw=d.father_raw,
        grandfather=d.grandfather,
        grandfather_raw=d.grandfather_raw,
        gotra=d.gotra_raw,
        pravara="",
        vedic_school=d.school_raw,
        vedas_studied="",
        origin_att_id=origin,
        relation_to=d.relation,
        role="",
        is_collective="false",
        collective_count="",
        locus=where,
        rule="donee",
    )


def _referred(ins_id: str, edition: Edition, grant_id: str) -> tuple[Donee, ...]:
    """The donee of "To him we have granted …", named earlier in his praise.

    Marked `donee-anaphora`, so a reader can count, drop or correct every row
    the rule resolved rather than read. Its locus is where the name stands.
    """
    paragraphs = edition.translation
    text = " ".join(p.text for p in paragraphs)
    starts = _offsets(paragraphs)
    back = next(
        (
            s.start() + m.start()
            for s in GRANT_SENTENCE.finditer(text)
            if (m := TO_HIM.search(s.group()))
        ),
        None,
    )
    found = antecedent(text, back) if back is not None else None
    if not found:
        return ()
    name, at = found
    i = max(k for k, start in enumerate(starts) if start <= at)
    p, local = paragraphs[i], at - starts[i]
    where = locus(p)
    return (
        Donee(
            donee_id=stable_id(
                ins_id, "d", where, name, p.text.count(name, 0, local) + 1
            ),
            grant_id=grant_id,
            name=name,
            name_raw=name,
            father="",
            father_raw="",
            grandfather="",
            grandfather_raw="",
            gotra="",
            pravara="",
            vedic_school="",
            vedas_studied="",
            origin_att_id="",
            relation_to="",
            role="",
            is_collective="false",
            collective_count="",
            locus=where,
            rule="donee-anaphora",
        ),
    )


def _group(ins_id: str, p: Paragraph, c: Collective, grant_id: str) -> Donee:
    where = locus(p)
    count = (
        COUNTS.get(c.count_raw.casefold(), "")
        if not c.count_raw.isdigit()
        else int(c.count_raw)
    )
    return Donee(
        donee_id=stable_id(
            ins_id, "d", where, "Brahmins", p.text.count("Brahmins", 0, c.start) + 1
        ),
        grant_id=grant_id,
        name="",
        name_raw="",
        father="",
        father_raw="",
        grandfather="",
        grandfather_raw="",
        gotra=c.gotra_raw,
        pravara="",
        vedic_school=c.school_raw,
        vedas_studied="",
        origin_att_id="",
        relation_to="",
        role="",
        is_collective="true",
        collective_count=str(count),
        locus=where,
        rule="collective",
    )
