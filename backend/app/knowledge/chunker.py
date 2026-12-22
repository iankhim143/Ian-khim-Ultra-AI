"""Pure-stdlib Markdown frontmatter parser and heading-aware chunker."""

from dataclasses import dataclass
import math
import re

_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")
_FENCE_RE = re.compile(r"^\s*```")


@dataclass(frozen=True)
class ParsedDocument:
    """Normalized metadata and body extracted from a Markdown knowledge file."""

    title: str
    domain: str
    tags: list[str]
    summary: str
    body: str


@dataclass(frozen=True)
class DocumentChunk:
    """Single searchable section chunk sized for small CPU-friendly LLM contexts."""

    chunk_index: int
    heading: str
    content: str
    token_estimate: int


def estimate_tokens(text: str) -> int:
    """Return a conservative rough token estimate (~4 chars per token)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def parse_frontmatter(raw_text: str, fallback_title: str) -> ParsedDocument:
    """Parse lightweight `---` key: value frontmatter without external YAML packages."""
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    meta: dict[str, str] = {}
    body = normalized

    if normalized.startswith("---\n"):
        end_idx = normalized.find("\n---\n", 4)
        if end_idx != -1:
            header = normalized[4:end_idx]
            body = normalized[end_idx + 5 :]
            for line in header.split("\n"):
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or ":" not in stripped:
                    continue
                key, val = stripped.split(":", 1)
                meta[key.strip().lower()] = val.strip()

    body = body.strip()
    title = meta.get("title", "").strip()
    if not title:
        for line in body.split("\n"):
            match = _HEADING_RE.match(line)
            if match and len(match.group(1)) == 1:
                title = match.group(2).strip()
                break
    if not title:
        title = fallback_title

    domain = meta.get("domain", "general").strip().lower() or "general"
    tags_raw = meta.get("tags", "")
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
    summary = meta.get("summary", "").strip()
    if not summary:
        for block in body.split("\n\n"):
            cleaned = " ".join(block.strip().split())
            if cleaned and not cleaned.startswith("#") and not cleaned.startswith("```"):
                summary = cleaned[:220]
                break

    return ParsedDocument(
        title=title,
        domain=domain,
        tags=tags,
        summary=summary,
        body=body,
    )


def _split_oversized_section(text: str, max_chars: int) -> list[str]:
    """Split a long section on blank lines while keeping fenced code blocks intact."""
    if len(text) <= max_chars:
        return [text]

    blocks: list[str] = []
    current: list[str] = []
    in_fence = False

    for line in text.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
        if not in_fence and not line.strip() and current:
            blocks.append("\n".join(current).strip())
            current.clear()
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    pieces: list[str] = []
    acc: list[str] = []
    acc_len = 0
    for block in blocks:
        if not block:
            continue
        added = len(block) + (2 if acc else 0)
        if acc and acc_len + added > max_chars:
            pieces.append("\n\n".join(acc))
            acc = [block]
            acc_len = len(block)
        else:
            acc.append(block)
            acc_len += added
    if acc:
        pieces.append("\n\n".join(acc))
    return pieces


def chunk_markdown(body: str, *, max_chars: int = 1400) -> list[DocumentChunk]:
    """Split Markdown content into heading-anchored chunks suitable for FTS5 BM25 RAG."""
    cleaned_body = body.strip()
    if not cleaned_body:
        return []

    sections: list[tuple[str, list[str]]] = []
    current_heading = "Overview"
    current_lines: list[str] = []
    in_fence = False

    for line in cleaned_body.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            current_lines.append(line)
            continue

        if not in_fence:
            heading_match = _HEADING_RE.match(line)
            if heading_match:
                section_text = "\n".join(current_lines).strip()
                if section_text:
                    sections.append((current_heading, [section_text]))
                current_heading = heading_match.group(2).strip().strip("`")
                current_lines = []
                continue

        current_lines.append(line)

    trailing = "\n".join(current_lines).strip()
    if trailing:
        sections.append((current_heading, [trailing]))

    chunks: list[DocumentChunk] = []
    idx = 0
    for heading, parts in sections:
        joined = "\n\n".join(parts).strip()
        if not joined:
            continue
        for piece in _split_oversized_section(joined, max_chars):
            chunks.append(
                DocumentChunk(
                    chunk_index=idx,
                    heading=heading,
                    content=piece,
                    token_estimate=estimate_tokens(piece),
                )
            )
            idx += 1

    return chunks
