# txt_file_connector.py
"""
Simple connector to read very large .txt files line-by-line
without loading the whole file into memory.

Features:
- stream_lines()        -> yields raw lines
- line_batcher()        -> batches lines for processing
- parse_log_line()      -> basic parser for mixed log formats
- process_file()        -> convenience wrapper
"""

import json
import re
from typing import Iterator, List, Callable, Any

KV_RE = re.compile(r'^\s*([A-Za-z0-9_.-]+)\s*[:=]\s*(.+)$')

# ------------------------------------------------------------------
# Stream TXT file line-by-line (memory-safe)
# ------------------------------------------------------------------
def stream_lines(path: str, encoding: str = "utf-8") -> Iterator[str]:
    """
    Stream a .txt file line-by-line.
    This avoids loading the entire file into memory.
    """
    with open(path, "r", encoding=encoding, errors="replace") as fh:
        for line in fh:
            yield line.rstrip("\n")


# ------------------------------------------------------------------
# Batch lines for efficient processing
# ------------------------------------------------------------------
def line_batcher(line_iter: Iterator[str], batch_size: int = 1000) -> Iterator[List[str]]:
    """
    Group lines into lists of up to batch_size for efficient downstream processing.
    """
    batch = []
    for line in line_iter:
        batch.append(line)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


# ------------------------------------------------------------------
# Parse a single log line (JSON, key=value, raw text)
# ------------------------------------------------------------------
def parse_log_line(line: str) -> Any:
    """
    Parses a log line into structured data when possible:
     - JSON
     - key:value or key=value
     - else returns raw string
    """
    s = line.strip()
    if not s:
        return None

    # JSON parse attempt
    if "{" in s:
        try:
            json_part = s[s.index("{"):]
            return json.loads(json_part)
        except Exception:
            pass

    # key:value or key=value
    m = KV_RE.match(s)
    if m:
        return {m.group(1): m.group(2)}

    # fallback: raw text
    return s


# ------------------------------------------------------------------
# High-level processor: read → parse → handle batch
# ------------------------------------------------------------------
def process_file(path: str,
                 handler: Callable[[List[Any]], None],
                 batch_size: int = 1000,
                 encoding: str = "utf-8") -> None:
    """
    Reads a .txt file, batches it, parses each line,
    and sends parsed batches to handler().
    """
    line_iter = stream_lines(path, encoding=encoding)
    for text_batch in line_batcher(line_iter, batch_size=batch_size):
        parsed = [parse_log_line(line) for line in text_batch]
        handler(parsed)


# If run directly, a tiny demo
if __name__ == "__main__":
    from collections import Counter

    def demo_handler(batch):
        for item in batch:
            print(item)

    import argparse
    parser = argparse.ArgumentParser(description="Demo txt_file_connector")
    parser.add_argument("file", help="path to .txt file")
    parser.add_argument("--batch", type=int, default=10)
    args = parser.parse_args()
    process_file(args.file, demo_handler, batch_size=args.batch)
