"""Split the handbook Markdown into sections and into small answerable units (sentences, list items, table rows)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SECTION_RE = re.compile(r"^###\s+([A-Z]\.\d+|\d+\.\d+)\s+(.*)$")
CHAPTER_RE = re.compile(r"^##\s+(.*)$")


@dataclass
class Unit:
    """One piece of a section that can be returned as an answer."""
    text: str
    kind: str                 # "sentence", "item", "row"
    headers: list[str] = field(default_factory=list)   # table column names, for rows
    cells: list[str] = field(default_factory=list)


@dataclass
class Section:
    sid: str                  # "4.2"
    title: str                # "Earned leave"
    chapter: str              # "4. Kinds of leave"
    body: str
    superseded: bool = False  # Appendix A: kept for reference, never used as an answer
    units: list[Unit] = field(default_factory=list)

    @property
    def label(self) -> str:
        return f"{self.sid} {self.title}"


def _split_sentences(paragraph: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9₹\"(])", paragraph.strip())
    return [p.strip() for p in parts if p.strip()]


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?", line.strip()))


def _table_units(lines: list[str]) -> list[Unit]:
    headers = _cells(lines[0])
    units = []
    for line in lines[2:]:
        cells = _cells(line)
        pairs = "; ".join(f"{h}: {c}" for h, c in zip(headers[1:], cells[1:]))
        units.append(Unit(f"{cells[0]} - {pairs}" if pairs else cells[0], "row", headers, cells))
    return units


def _block_units(block: list[str]) -> list[Unit]:
    if len(block) >= 2 and block[0].lstrip().startswith("|") and _is_separator(block[1]):
        return _table_units(block)
    if all(re.match(r"^\s*(?:[-*]|\d+\.)\s+", ln) for ln in block):
        return [Unit(re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", ln).strip(), "item") for ln in block]
    return [Unit(s, "sentence") for s in _split_sentences(" ".join(ln.strip() for ln in block))]


def units_of(body: str) -> list[Unit]:
    """Break a section body into sentences, list items and table rows."""
    units: list[Unit] = []
    for block in re.split(r"\n\s*\n", body.strip()):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if lines:
            units += _block_units(lines)
    return units


def parse(markdown: str) -> list[Section]:
    """All `### X.Y Title` sections, in order. Sections whose chapter is the superseded appendix are flagged."""
    sections: list[Section] = []
    chapter, current, buf = "", None, []

    def close() -> None:
        if current is not None:
            current.body = "\n".join(buf).strip()
            current.units = units_of(current.body)
            sections.append(current)

    for line in markdown.splitlines():
        sec, chap = SECTION_RE.match(line), CHAPTER_RE.match(line)
        if chap and not line.startswith("###"):
            close()
            current, buf, chapter = None, [], chap.group(1).strip()
        elif sec:
            close()
            current, buf = Section(sec.group(1), sec.group(2).strip(), chapter, "", "superseded" in chapter.lower()), []
        elif current is not None:
            buf.append(line)
    close()
    return sections
