"""Safe SQLite FTS5 query tokenization and sanitization helpers."""

import re

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "this",
        "to",
        "use",
        "what",
        "when",
        "where",
        "with",
        "you",
    }
)
_FTS_RESERVED = frozenset({"and", "or", "not", "near"})


def extract_query_terms(raw_query: str, *, max_terms: int = 12) -> list[str]:
    """Extract deduplicated alphanumeric/underscore tokens safe for FTS5 MATCH."""
    raw_tokens = _TOKEN_RE.findall(raw_query)
    if not raw_tokens:
        return []

    filtered: list[str] = []
    seen: set[str] = set()
    for token in raw_tokens:
        lower = token.lower()
        if len(lower) < 2 and not lower.isdigit():
            continue
        if lower in _STOP_WORDS or lower in _FTS_RESERVED:
            continue
        if lower not in seen:
            seen.add(lower)
            filtered.append(lower)
        if len(filtered) >= max_terms:
            break

    # Fall back to non-reserved tokens if the entire query was stop words.
    if not filtered:
        for token in raw_tokens:
            lower = token.lower()
            if lower in _FTS_RESERVED or not lower:
                continue
            if lower not in seen:
                seen.add(lower)
                filtered.append(lower)
            if len(filtered) >= max_terms:
                break

    return filtered


def build_fts5_query(raw_query: str, *, max_terms: int = 12) -> str:
    """Build a syntax-safe FTS5 MATCH expression using quoted OR-joined terms.

    Quoting every token guarantees special characters (`--!strict`, `:`, quotes,
    parentheses, `*`) can never trigger SQLite FTS5 syntax errors.
    """
    terms = extract_query_terms(raw_query, max_terms=max_terms)
    if not terms:
        return ""
    return " OR ".join(f'"{term}"' for term in terms)
