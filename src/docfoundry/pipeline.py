"""Layout-aware hierarchical parser, semantic chunker, and content-addressed DAG cache."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Section:
    heading_path: tuple[str, ...]
    kind: str  # paragraph | code | table
    content: str
    content_hash: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    heading_path: tuple[str, ...]
    kind: str
    text: str
    token_estimate: int
    cache_hit: bool = False


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def parse_sections(markdown: str) -> list[Section]:
    """Parse Markdown into layout-aware sections preserving headings, code fences, and tables."""
    if not isinstance(markdown, str):
        raise ValueError("Document must be a string")
    lines = markdown.splitlines()
    sections: list[Section] = []
    heading_stack: list[tuple[int, str]] = []
    buf: list[str] = []
    in_code = False
    code_buf: list[str] = []

    def flush_para() -> None:
        nonlocal buf
        text = "\n".join(buf).strip()
        buf = []
        if not text:
            return
        kind = "table" if all("|" in ln for ln in text.splitlines()) and len(text.splitlines()) >= 2 else "paragraph"
        path = tuple(h for _, h in heading_stack)
        sections.append(Section(path, kind, text, _hash_text(f"{path}:{kind}:{text}")))

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                code_buf.append(line)
                text = "\n".join(code_buf)
                code_buf = []
                in_code = False
                path = tuple(h for _, h in heading_stack)
                sections.append(Section(path, "code", text, _hash_text(f"{path}:code:{text}")))
            else:
                flush_para()
                in_code = True
                code_buf = [line]
            continue

        if in_code:
            code_buf.append(line)
            continue

        if stripped.startswith("#"):
            flush_para()
            level = len(stripped) - len(stripped.lstrip("#"))
            title = stripped[level:].strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            continue

        if stripped == "":
            flush_para()
        else:
            buf.append(line)

    if in_code and code_buf:
        text = "\n".join(code_buf)
        path = tuple(h for _, h in heading_stack)
        sections.append(Section(path, "code", text, _hash_text(f"{path}:code:{text}")))
    flush_para()
    return sections


class StageCache:
    """Content-addressed SQLite memoization cache for processed sections."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS section_cache (section_hash TEXT PRIMARY KEY, chunks_json TEXT NOT NULL)"
        )
        self._conn.commit()

    def get(self, section_hash: str) -> list[dict] | None:
        row = self._conn.execute(
            "SELECT chunks_json FROM section_cache WHERE section_hash = ?", (section_hash,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, section_hash: str, chunks: list[dict]) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO section_cache VALUES (?, ?)",
            (section_hash, json.dumps(chunks)),
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


class DocPipeline:
    """Incremental layout-aware document processing pipeline with DLQ."""

    def __init__(self, cache: StageCache | None = None, *, max_tokens: int = 120) -> None:
        if not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        self.cache = cache or StageCache(":memory:")
        self.max_tokens = max_tokens
        self.dlq: list[tuple[str, str]] = []

    def process(self, doc_id: str, raw_markdown: str) -> list[Chunk]:
        if not raw_markdown or not raw_markdown.strip():
            self.dlq.append((doc_id, "empty document"))
            return []

        sections = parse_sections(raw_markdown)
        out: list[Chunk] = []
        for sec in sections:
            cache_key = f"{sec.content_hash}:{self.max_tokens}"
            cached = self.cache.get(cache_key)
            if cached is not None:
                for item in cached:
                    out.append(Chunk(
                        chunk_id=item["chunk_id"],
                        heading_path=tuple(item["heading_path"]),
                        kind=item["kind"],
                        text=item["text"],
                        token_estimate=item["token_estimate"],
                        cache_hit=True,
                    ))
                continue

            sub_chunks = self._split_section(sec)
            self.cache.put(
                cache_key,
                [
                    {
                        "chunk_id": c.chunk_id,
                        "heading_path": list(c.heading_path),
                        "kind": c.kind,
                        "text": c.text,
                        "token_estimate": c.token_estimate,
                    }
                    for c in sub_chunks
                ],
            )
            out.extend(sub_chunks)
        return out

    def _split_section(self, sec: Section) -> list[Chunk]:
        words = sec.content.split()
        # Keep code blocks and tables intact unless massively over budget
        if sec.kind in ("code", "table") or len(words) <= self.max_tokens:
            return [
                Chunk(
                    chunk_id=_hash_text(f"{sec.content_hash}:0"),
                    heading_path=sec.heading_path,
                    kind=sec.kind,
                    text=sec.content,
                    token_estimate=len(words),
                    cache_hit=False,
                )
            ]

        chunks: list[Chunk] = []
        for idx, start in enumerate(range(0, len(words), self.max_tokens)):
            part = " ".join(words[start : start + self.max_tokens])
            chunks.append(
                Chunk(
                    chunk_id=_hash_text(f"{sec.content_hash}:{self.max_tokens}:{idx}"),
                    heading_path=sec.heading_path,
                    kind=sec.kind,
                    text=part,
                    token_estimate=len(part.split()),
                    cache_hit=False,
                )
            )
        return chunks
