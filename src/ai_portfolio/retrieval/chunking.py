from __future__ import annotations

import re
from dataclasses import dataclass

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
SEPARATORS = ["\n## ", "\n### ", "\n\n", "\n", ". ", " "]


@dataclass(frozen=True)
class Chunk:
    source: str
    content: str
    start_char: int
    end_char: int
    section: str | None = None


def build_heading_index(text: str) -> list[dict]:
    """Build a sorted list of heading positions from markdown text."""
    headings: list[dict] = []

    for match in re.finditer(r"^(#{1,6})\s+(.+)$", text, re.MULTILINE):
        headings.append(
            {"position": match.start(), "level": len(match.group(1)), "title": match.group(2).strip()}
        )

    md_titles = {h["title"] for h in headings}

    for match in re.finditer(r"(?:^|\n\n)([^\n]{1,80})\n(?=[A-Za-z\"'\[(])", text):
        title = match.group(1).strip()
        if not title or title == "Conclusion:" or title in md_titles:
            continue
        offset = 2 if match.group(0).startswith("\n") else 0
        headings.append({"position": match.start() + offset, "level": 1, "title": title})

    headings.sort(key=lambda h: h["position"])
    return headings


def find_section(headings: list[dict], position: int) -> str | None:
    """Return the heading that covers *position* in document coordinates."""
    if not headings:
        return None

    current = None
    for heading in headings:
        if heading["position"] <= position:
            current = heading
        else:
            break

    if current is None:
        return None
    return "#" * current["level"] + " " + current["title"]


def _part_ranges(text: str, start: int, end: int, sep: str) -> list[tuple[int, int]]:
    """Map str.split(sep) parts of text[start:end] back to original offsets."""
    region = text[start:end]
    parts = region.split(sep)
    ranges: list[tuple[int, int]] = []
    pos = start
    for part in parts:
        ranges.append((pos, pos + len(part)))
        pos += len(part) + len(sep)
    return ranges


def _overlap_start(text: str, chunk_start: int, chunk_end: int, overlap: int, sep: str) -> int | None:
    """Start offset of overlap suffix, or None when overlap is empty."""
    if overlap <= 0:
        return None

    rel_start = max(0, (chunk_end - chunk_start) - overlap)
    abs_start = chunk_start + rel_start
    tail = text[abs_start:chunk_end]

    idx = tail.find("\n")
    if idx == -1:
        match = re.search(r"\s", tail)
        idx = match.start() if match else -1

    if idx == -1:
        return None

    overlap_start = abs_start + idx + 1
    overlap_text = text[overlap_start:chunk_end]
    if sep and overlap_text.startswith(sep):
        overlap_start += len(sep)

    if overlap_start >= chunk_end:
        return None
    return overlap_start


def _split_ranges(
    text: str,
    start: int,
    end: int,
    size: int,
    overlap: int,
    separators: list[str],
) -> list[tuple[int, int]]:
    """Recursively split text[start:end] using the separator hierarchy."""
    if end - start <= size:
        return [(start, end)]

    region = text[start:end]
    sep = next((candidate for candidate in separators if candidate in region), None)
    if sep is None:
        return [(start, end)]

    chunks: list[tuple[int, int]] = []
    current_start: int | None = None
    current_end: int | None = None

    for part_start, part_end in _part_ranges(text, start, end, sep):
        if current_start is None or current_end - current_start == 0:
            current_start, current_end = part_start, part_end
            continue

        candidate_end = part_end
        candidate_len = candidate_end - current_start
        current_len = current_end - current_start
        if candidate_len > size and current_len > 0:
            chunks.append((current_start, current_end))
            overlap_at = _overlap_start(text, current_start, current_end, overlap, sep)
            if overlap_at is None:
                current_start, current_end = part_start, part_end
            else:
                current_start, current_end = overlap_at, part_end
        else:
            current_end = candidate_end

    if current_start is not None and current_end is not None and current_end > current_start:
        chunks.append((current_start, current_end))

    remaining = separators[separators.index(sep) + 1 :]
    result: list[tuple[int, int]] = []
    for chunk_start, chunk_end in chunks:
        if chunk_end - chunk_start > size and remaining:
            result.extend(_split_ranges(text, chunk_start, chunk_end, size, overlap, remaining))
        else:
            result.append((chunk_start, chunk_end))
    return result


def chunk_document(
    text: str,
    source: str,
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    """Split *text* into overlapping windows with document character offsets."""
    if not text:
        return [Chunk(source=source, content="", start_char=0, end_char=0, section=None)]

    ranges = _split_ranges(text, 0, len(text), size, overlap, SEPARATORS)
    headings = build_heading_index(text)
    chunks: list[Chunk] = []
    for start_char, end_char in ranges:
        content = text[start_char:end_char]
        sample_at = start_char + int(len(content) * 0.4)
        chunks.append(
            Chunk(
                source=source,
                content=content,
                start_char=start_char,
                end_char=end_char,
                section=find_section(headings, sample_at),
            )
        )
    return chunks
