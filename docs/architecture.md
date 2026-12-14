# Architecture Overview

```mermaid
flowchart LR
    Doc[Raw Markdown] --> Parser[Layout-Aware Section Parser]
    Doc -->|Empty/Invalid| DLQ[Dead-Letter Queue]
    Parser --> Cache[(SQLite Section Hash Cache)]
    Cache -->|Miss| Chunker[Semantic Token-Bounded Chunker]
    Cache -->|Hit| Out[Chunks]
    Chunker --> Out
```
