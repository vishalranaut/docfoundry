# ADR 0001: Section-Level Content-Addressed Caching

## Status
Accepted

## Context
Re-chunking entire 100-page documents when a single paragraph changes wastes compute and downstream embedding quota.

## Decision
Hash each parsed `(heading_path, kind, content)` section with SHA-256 and cache resulting chunks in SQLite.

## Consequences
Unchanged sections are served directly from cache on re-ingestion while preserving heading-path lineage.
