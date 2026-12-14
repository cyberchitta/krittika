"""The rows of the generated tables. Field order is column order.

Empty string means unknown, never a guessed value. `locus` says where in the
edition a row was read, and `rule` which parser rule read it, so every row
can be checked against the clause it came from.
"""

import hashlib
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Inscription:
    ins_id: str
    corpus: str
    edition: str
    licence: str
    source_ref: str
    title: str
    language: str
    script: str
    dynasty: str
    ruler: str
    regnal_year: str
    date_ce_min: str
    date_ce_max: str
    date_basis: str
    date_confidence: str
    date_evidence_raw: str
    date_certainty_raw: str
    object_type: str
    findspot_att_id: str
    authenticity: str


@dataclass(frozen=True)
class Grant:
    grant_id: str
    ins_id: str
    parent_grant_id: str
    grant_type: str
    object_granted: str
    extent_raw: str
    extent_nivartanas: str
    tax_status: str
    land_att_id: str
    locus: str
    rule: str


@dataclass(frozen=True)
class Donee:
    donee_id: str
    grant_id: str
    name: str
    name_raw: str
    father: str
    father_raw: str
    grandfather: str
    grandfather_raw: str
    gotra: str
    pravara: str
    vedic_school: str
    vedas_studied: str
    origin_att_id: str
    relation_to: str
    role: str
    is_collective: str
    collective_count: str
    locus: str
    rule: str


@dataclass(frozen=True)
class Attestation:
    att_id: str
    ins_id: str
    name_raw: str
    name_search: str
    name_role: str
    container_raw: str
    neighbours_raw: str
    water_raw: str
    date_ce_min: str
    date_ce_max: str
    locus: str
    rule: str


def stable_id(ins_id: str, kind: str, locus: str, name: str, occurrence: int) -> str:
    """A key that survives rebuilds and any change to the parser's rules.

    Human judgments in `review/` point at it. `occurrence` counts the name's
    appearances in the text at `locus`, not the rule matches, so a rule that
    finds or reclassifies a mention moves no other key. It changes only when
    the edition's own text does, which calls for the judgment to be looked
    at again anyway.
    """
    key = f"{ins_id}\x1f{kind}\x1f{locus}\x1f{name}\x1f{occurrence}"
    return f"{ins_id}-{kind}{hashlib.sha256(key.encode()).hexdigest()[:8]}"


def name_search(name_raw: str) -> str:
    """Lower case, diacritics and punctuation removed. For finding candidates only."""
    decomposed = unicodedata.normalize("NFKD", name_raw.casefold())
    return "".join(c for c in decomposed if c.isalnum() and c.isascii())
