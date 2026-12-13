"""Read a DHARMA TEI/EpiDoc edition: its header and its English translation.

The translation is flattened to plain prose for the corpus parsers. Editorial
notes are dropped, because they discuss readings rather than make them. An
explanatory gloss the editor supplied, usually the Sanskrit term, is kept in
square brackets: the parsers read `district [viṣaya]` as a marker.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

TEI = "{http://www.tei-c.org/ns/1.0}"
XML = "{http://www.w3.org/XML/1998/namespace}"


@dataclass(frozen=True)
class Paragraph:
    lines: str
    text: str


@dataclass(frozen=True)
class Edition:
    file: str
    title: str
    licence: str
    translation: tuple[Paragraph, ...]

    @staticmethod
    def parse(path: Path) -> Edition:
        root = ET.parse(path).getroot()
        return Edition(
            file=path.name,
            title=_text(root, f"{TEI}teiHeader//{TEI}titleStmt/{TEI}title"),
            licence=_text(root, f"{TEI}teiHeader//{TEI}licence"),
            translation=_english_translation(root, path),
        )


def _text(root: ET.Element, path: str) -> str:
    el = root.find(path)
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def _english_translation(root: ET.Element, path: Path) -> tuple[Paragraph, ...]:
    # The DHARMA editor's own translation carries `resp`; earlier published
    # translations are reproduced beside it with `source` instead.
    divs = [
        d
        for d in root.iter(f"{TEI}div")
        if d.get("type") == "translation"
        and d.get("resp") is not None
        and d.get(f"{XML}lang") in (None, "eng")
    ]
    if len(divs) != 1:
        raise ValueError(
            f"{path.name}: expected one English translation by the DHARMA "
            f"editor, found {len(divs)}"
        )
    return tuple(
        Paragraph(lines=p.get("n") or "", text=" ".join(flatten(p).split()))
        for p in divs[0].iter(f"{TEI}p")
    )


def flatten(el: ET.Element) -> str:
    """The prose of `el` and its tail: notes dropped, glosses bracketed, list items ended with a semicolon."""
    tag = el.tag.removeprefix(TEI)
    tail = el.tail or ""
    if tag == "note":
        return tail
    if tag == "gap":
        return " … " + tail
    inner = (el.text or "") + "".join(flatten(c) for c in el)
    if tag == "supplied" and el.get("reason") == "explanation":
        return f"[{inner}]{tail}"
    if tag == "item":
        return f"{inner}; {tail}"
    return inner + tail
