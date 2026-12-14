"""A translation as a reader is given it: paragraphs numbered from 1, each with its edition line label."""

import re
from dataclasses import dataclass

_BLOCK = re.compile(r"\[(?P<label>[^\]]*)\] (?P<body>.+)", re.DOTALL)


@dataclass(frozen=True)
class Paragraph:
    number: int
    label: str
    body: str


@dataclass(frozen=True)
class Text:
    paragraphs: tuple[Paragraph, ...]

    @staticmethod
    def create(blocks: list[tuple[str, str]]) -> Text:
        """A text from (label, body) pairs in document order."""
        return Text(
            tuple(
                Paragraph(n, label, body)
                for n, (label, body) in enumerate(blocks, start=1)
            )
        )

    @staticmethod
    def parse(source: str) -> Text:
        """A text written as blocks of `[label] body`, separated by blank lines."""
        blocks = [b.strip() for b in source.split("\n\n") if b.strip()]
        matches = [(b, _BLOCK.fullmatch(b)) for b in blocks]
        bad = [b[:40] for b, m in matches if m is None]
        if bad:
            raise ValueError(f"blocks without a `[label] ` opening: {bad}")
        return Text.create(
            [(m["label"], " ".join(m["body"].split())) for _, m in matches if m]
        )

    def body(self, number: int) -> str | None:
        if not 1 <= number <= len(self.paragraphs):
            return None
        return self.paragraphs[number - 1].body

    def render(self) -> str:
        """The text as a reader's prompt gives it."""
        return "\n\n".join(f"{p.number}. [{p.label}] {p.body}" for p in self.paragraphs)
