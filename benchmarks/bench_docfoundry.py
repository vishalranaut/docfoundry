"""Benchmark DocFoundry cold vs incremental cached processing."""
import time

from docfoundry import DocPipeline


def main() -> None:
    sections = "\n\n".join(f"## Sec {i}\n\n" + "word " * 80 for i in range(100))
    pipe = DocPipeline(max_tokens=40)

    t0 = time.perf_counter()
    c1 = pipe.process("big", sections)
    t1 = time.perf_counter()
    c2 = pipe.process("big", sections)
    t2 = time.perf_counter()
    print(f"100 sections ({len(c1)} chunks) | Cold: {(t1-t0)*1000:.2f} ms | Incremental cached: {(t2-t1)*1000:.2f} ms (hits={sum(1 for c in c2 if c.cache_hit)})")


if __name__ == "__main__":
    main()
