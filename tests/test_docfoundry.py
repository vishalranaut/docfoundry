"""Tests for DocFoundry layout parsing, Merkle stage cache, and DLQ handling."""
import unittest

from docfoundry import DocPipeline, parse_sections


class TestDocFoundry(unittest.TestCase):
    def test_preserves_headings_tables_and_code(self) -> None:
        md = """# Architecture

Intro text.

## Benchmarks

| Metric | Value |
|---|---|
| QPS | 1000 |

```python
def f():
    return 1
```
"""
        secs = parse_sections(md)
        self.assertEqual([s.kind for s in secs], ["paragraph", "table", "code"])
        self.assertEqual(secs[1].heading_path, ("Architecture", "Benchmarks"))

    def test_incremental_section_cache_hits_and_dlq(self) -> None:
        pipe = DocPipeline(max_tokens=10)
        doc1 = "# Title\n\nAlpha beta gamma.\n\n## Sub\n\nOne two three four."
        c1 = pipe.process("d1", doc1)
        self.assertTrue(all(not c.cache_hit for c in c1))

        # Modify only second section; first section must hit cache
        doc2 = "# Title\n\nAlpha beta gamma.\n\n## Sub\n\nChanged section text."
        c2 = pipe.process("d1", doc2)
        self.assertTrue(c2[0].cache_hit)
        self.assertFalse(c2[1].cache_hit)

        # Empty doc goes to DLQ
        empty = pipe.process("bad", "   ")
        self.assertEqual(empty, [])
        self.assertEqual(len(pipe.dlq), 1)


if __name__ == "__main__":
    unittest.main()
