# docfoundry

Incremental, content-addressed document parsing and hierarchical chunking pipeline.

## Problem Statement

Naive fixed-character document splitters shred Markdown tables and code blocks, lose heading hierarchy, and redundantly re-process unchanged sections on every pipeline run.

## Why This Project Exists

`docfoundry` parses documents into layout-aware sections (`paragraph`, `table`, `code`) with full heading-path lineage, caches chunk outputs by SHA-256 section hash in SQLite, and routes invalid documents to a dead-letter queue.

## Key Features

- **Layout-Aware Parser**: Preserves heading hierarchy, fenced code blocks, and Markdown tables intact.
- **Content-Addressed Stage Cache**: Unchanged sections hit SQLite cache (`cache_hit=True`) across reruns.
- **Dead-Letter Queue**: Captures empty or malformed inputs without halting batch ingestion.

## Architecture Diagram

```mermaid
flowchart LR
    Doc[Raw Markdown] --> Parser[Layout-Aware Section Parser]
    Doc -->|Empty/Invalid| DLQ[Dead-Letter Queue]
    Parser --> Cache[(SQLite Section Hash Cache)]
    Cache -->|Miss| Chunker[Semantic Token-Bounded Chunker]
    Cache -->|Hit| Out[Chunks]
    Chunker --> Out
```

## How It Works Internally

`parse_sections()` maintains a heading stack and isolates fenced code blocks and tables. `DocPipeline.process()` checks `StageCache` by each section's SHA-256 digest before invoking `_split_section()`.

## Technology Stack

- Python 3.12+ (`sqlite3`, `hashlib`)

## Quick Start

```bash
PYTHONPATH=src python -m docfoundry.cli demo
```

## Installation

```bash
pip install -e .
```

## Configuration

See [`.env.example`](.env.example).

## Usage Examples

```python
from docfoundry import DocPipeline

pipe = DocPipeline(max_tokens=120)
chunks = pipe.process("doc-1", "# Guide\n\nContent here.")
```

## API Reference

- `parse_sections(markdown) -> list[Section]`
- `DocPipeline(cache=None, max_tokens=120).process(doc_id, raw_markdown) -> list[Chunk]`
- `StageCache(db_path=":memory:")`

## Testing Instructions

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Performance Benchmarks

Measured locally on Python 3.12 (`benchmarks/bench_docfoundry.py`, 100 sections / 200 chunks):

- **Cold processing**: `3.79 ms`
- **Incremental cached rerun**: `1.59 ms` (`200/200` cache hits)

## Design Decisions & Engineering Trade-offs

- **Section-level content caching** ([ADR 0001](docs/adr/0001-section-caching.md)): Avoids re-chunking unchanged sections while preserving heading lineage.

## Known Limitations

- Built-in parser targets Markdown/text; PDF/OCR extractors require external plugins.

## Roadmap

- PDF/HTML layout adapter plugins
- S3/GCS artifact store backend

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
