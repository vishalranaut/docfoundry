"""CLI for DocFoundry."""
from __future__ import annotations

import argparse
import json
import sys

from .pipeline import DocPipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="docfoundry")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("health")
    sub.add_parser("demo")
    args = parser.parse_args(argv)
    if args.cmd == "health":
        print(json.dumps({"status": "ok", "service": "docfoundry"}))
        return 0
    if args.cmd == "demo":
        md = "# Engine\n\nOverview paragraph.\n\n## Code\n\n```python\nprint('hi')\n```\n"
        pipe = DocPipeline(max_tokens=50)
        c1 = pipe.process("doc-1", md)
        c2 = pipe.process("doc-1", md)
        print(json.dumps({
            "chunks": len(c1),
            "first_run_hits": sum(1 for c in c1 if c.cache_hit),
            "second_run_hits": sum(1 for c in c2 if c.cache_hit),
        }, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
