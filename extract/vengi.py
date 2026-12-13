"""The Eastern Cāḷukya corpus: `tfb-vengicalukya-epigraphy`.

Inscription rows come from DHARMA's metadata sheets. Place-names come from
the editor's English translation, because the TEI does not tag them.
"""

import re
from dataclasses import dataclass, replace
from pathlib import Path

from extract.charter import Rows, rows
from extract.dharma_mdt import Record, read_sheet
from extract.dharma_tei import Edition
from extract.schema import (
    Attestation,
    Donee,
    Grant,
    Inscription,
    name_search,
    stable_id,
)

CORPUS = "tfb-vengicalukya-epigraphy"
TEXT_SHEET = "DHARMA_mdt_VengiCalukya_v01 - Text.tsv"
ARTEFACT_SHEET = "DHARMA_mdt_VengiCalukya_v01 - conglomerateArtefact.tsv"
DATE_RANGE = re.compile(r"(\d{3,4})-(\d{3,4})")
ARTEFACT_ID = re.compile(r"(CONART\D+)0*(\d+)")


@dataclass(frozen=True)
class Extract:
    inscriptions: tuple[Inscription, ...]
    attestations: tuple[Attestation, ...]
    grants: tuple[Grant, ...]
    donees: tuple[Donee, ...]


def extract(corpus_dir: Path) -> Extract:
    texts = read_sheet(corpus_dir / TEXT_SHEET, "INS")
    artefacts = {
        _artefact_key(k): v
        for k, v in read_sheet(corpus_dir / ARTEFACT_SHEET, "CONART").items()
    }
    editions = {
        e.file.removeprefix("DHARMA_").removesuffix(".xml"): e
        for e in map(Edition.parse, sorted((corpus_dir / "xml").glob("*.xml")))
    }
    unknown = editions.keys() - texts.keys()
    if unknown:
        raise ValueError(f"{CORPUS}: editions without metadata: {sorted(unknown)}")
    parts = [
        _inscription(text, artefacts, editions.get(ins_id))
        for ins_id, text in sorted(texts.items())
    ]
    return Extract(
        inscriptions=tuple(i for i, _ in parts),
        attestations=tuple(a for _, r in parts for a in r.attestations),
        grants=tuple(g for _, r in parts for g in r.grants),
        donees=tuple(d for _, r in parts for d in r.donees),
    )


def _inscription(
    text: Record, artefacts: dict[tuple[str, int], Record], edition: Edition | None
) -> tuple[Inscription, Rows]:
    artefact = artefacts[_artefact_key(text.get("ID of the conglomerate artefact"))]
    dates = _date_range(text)
    findspot = _findspot(text.id, artefact.get("Place of discovery"), dates)
    charter = rows(text.id, edition, dates) if edition else Rows((), (), ())
    inscription = Inscription(
        ins_id=text.id,
        corpus=CORPUS,
        edition=f"xml/{edition.file}" if edition else "",
        licence=edition.licence if edition else "",
        source_ref=text.get("Bibliographic references (primary)"),
        title=text.get("Designation"),
        language="; ".join(
            v for v in (text.get("Language 1"), text.get("Language 2")) if v
        ),
        script=text.get("Script classification 1"),
        dynasty="",
        ruler="",
        regnal_year="",
        date_ce_min=dates[0],
        date_ce_max=dates[1],
        date_basis="editor's assignment" if dates[0] else "",
        date_confidence="",
        date_evidence_raw=text.get("Date evidence"),
        date_certainty_raw=text.get("Date certainty"),
        object_type=artefact.get("Artefact type 1"),
        findspot_att_id=findspot.att_id if findspot else "",
        authenticity="",
    )
    return inscription, replace(
        charter,
        attestations=(*((findspot,) if findspot else ()), *charter.attestations),
    )


def _artefact_key(raw: str) -> tuple[str, int]:
    # The sheets zero-pad artefact numbers to five digits in some rows and six
    # in others, so artefacts are matched by number.
    match = ARTEFACT_ID.fullmatch(raw)
    if not match:
        raise ValueError(f"{CORPUS}: unreadable artefact identifier {raw!r}")
    return match.group(1), int(match.group(2))


def _date_range(text: Record) -> tuple[str, str]:
    raw = text.get("Date range CE")
    if not raw:
        return "", ""
    match = DATE_RANGE.fullmatch(raw)
    if not match:
        raise ValueError(f"{text.id}: unreadable date range {raw!r}")
    return match.group(1), match.group(2)


def _findspot(ins_id: str, place: str, dates: tuple[str, str]) -> Attestation | None:
    if not place:
        return None
    where = "metadata: Place of discovery"
    return Attestation(
        att_id=stable_id(ins_id, "a", where, place, 1),
        ins_id=ins_id,
        name_raw=place,
        name_search=name_search(place),
        name_role="findspot",
        container_raw="",
        neighbours_raw="",
        water_raw="",
        date_ce_min=dates[0],
        date_ce_max=dates[1],
        locus=where,
        rule="metadata",
    )
