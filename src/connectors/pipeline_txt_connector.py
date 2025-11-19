# pipeline_txt_connector.py
"""
Stream + parse a large .txt file containing rows with the columns:
pipeline id, pipeline Name, Run id, Pipeline trigger time,
activity start time, Activity End time, status, Error, triger type

Features:
- stream_lines(): memory-safe line generator
- detect header or use provided columns
- parse_csv_row(): returns dict with normalized datetime fields
- process_file(): batch parsing and handler callback
- convenience function count_failed_on_date()
"""

from typing import Iterator, List, Dict, Callable, Any, Optional
import csv
import datetime
import zoneinfo
import re

# Default column names expected (trimmed & normalized)
DEFAULT_COLUMNS = [
    "pipeline id",
    "pipeline Name",
    "Run id",
    "Pipeline trigger time",
    "activity start time",
    "Activity End time",
    "status",
    "Error",
    "triger type"
]

# common timestamp formats; extend if needed
_TIMESTAMP_FORMATS = [
    "%Y-%m-%dT%H:%M:%S%z",     # 2025-11-13T04:10:12+05:30 or with Z converted earlier
    "%Y-%m-%dT%H:%M:%S.%f%z",
    "%Y-%m-%dT%H:%M:%S",       # 2025-11-13T04:10:12
    "%Y-%m-%d %H:%M:%S",       # 2025-11-13 04:10:12
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
]

# default timezone (user's timezone is Asia/Kolkata)
DEFAULT_TZ = zoneinfo.ZoneInfo("Asia/Kolkata")


# ---------- streaming ----------
def stream_lines(path: str, encoding: str = "utf-8") -> Iterator[str]:
    """Yield lines from a .txt file (memory-safe). Strips trailing newline."""
    with open(path, "r", encoding=encoding, errors="replace") as fh:
        for line in fh:
            yield line.rstrip("\n")


# ---------- csv row parsing ----------
def _try_parse_timestamp(value: Optional[str]) -> Optional[datetime.datetime]:
    """Try to parse timestamp string into a timezone-aware datetime in DEFAULT_TZ."""
    if value is None:
        return None
    s = value.strip()
    if not s:
        return None

    # quick normalizations
    # accept trailing "Z" as +00:00
    if s.endswith("Z") and not re.search(r"[+-]\d{2}:?\d{2}$", s):
        s = s[:-1] + "+00:00"

    # Try datetime.fromisoformat first (fast)
    try:
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=DEFAULT_TZ)
        else:
            dt = dt.astimezone(DEFAULT_TZ)
        return dt
    except Exception:
        pass

    for fmt in _TIMESTAMP_FORMATS:
        try:
            dt = datetime.datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=DEFAULT_TZ)
            else:
                dt = dt.astimezone(DEFAULT_TZ)
            return dt
        except Exception:
            continue

    # Last-resort: parse only date portion (YYYY-MM-DD)
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            dt = datetime.datetime.strptime(m.group(1), "%Y-%m-%d")
            dt = dt.replace(tzinfo=DEFAULT_TZ)
            return dt
        except Exception:
            pass

    return None


def parse_csv_row(columns: List[str], row: List[str]) -> Dict[str, Any]:
    """
    Given a list of column names and a CSV row (list of strings),
    returns a dict mapping column->value with timestamps parsed.
    """
    data: Dict[str, Any] = {}
    for idx, col in enumerate(columns):
        val = row[idx].strip() if idx < len(row) else ""
        key = col.strip()
        data[key] = val

    # normalize known timestamp fields
    for ts_field in ("Pipeline trigger time", "activity start time", "Activity End time"):
        if ts_field in data:
            data[f"{ts_field}_dt"] = _try_parse_timestamp(data.get(ts_field))
        else:
            data[f"{ts_field}_dt"] = None

    # normalize status to consistent casing
    if "status" in data:
        data["status_norm"] = data["status"].strip().lower()
    else:
        data["status_norm"] = None

    return data


# ---------- high-level file processing ----------
def process_file(path: str,
                 handler: Callable[[List[Dict[str, Any]]], None],
                 batch_size: int = 1000,
                 encoding: str = "utf-8",
                 columns: Optional[List[str]] = None,
                 delimiter: str = ",") -> None:
    """
    Stream the file, parse CSV rows in batches, and call handler(parsed_batch).
    - If columns is None, the function will try to detect a header in the first non-empty line.
    - Handler gets a list of parsed dicts (one dict per row).
    """
    line_iter = stream_lines(path, encoding=encoding)
    detected_columns = columns

    # Read first non-empty line to detect header (if needed)
    first_line = None
    for line in line_iter:
        if line.strip() == "":
            continue
        first_line = line
        break

    if first_line is None:
        return  # empty file

    # If columns not provided, check if first_line looks like a header
    if detected_columns is None:
        sniffer = csv.Sniffer()
        try:
            dialect = sniffer.sniff(first_line, delimiters=delimiter)
        except Exception:
            dialect = csv.get_dialect('excel')
            dialect.delimiter = delimiter

        reader_first = csv.reader([first_line], delimiter=dialect.delimiter)
        header_tokens = next(reader_first)
        header_tokens_clean = [h.strip() for h in header_tokens]
        header_lower = ",".join([h.lower() for h in header_tokens_clean])
        if "pipeline" in header_lower or "pipeline id" in header_lower or "run id" in header_lower:
            detected_columns = header_tokens_clean
        else:
            detected_columns = DEFAULT_COLUMNS

            def _line_generator():
                yield first_line
                for l in line_iter:
                    yield l
            line_iter = _line_generator()
    else:
        def _line_generator2():
            yield first_line
            for l in line_iter:
                yield l
        line_iter = _line_generator2()

    reader = csv.reader(line_iter, delimiter=delimiter)
    batch: List[Dict[str, Any]] = []
    for row in reader:
        parsed = parse_csv_row(detected_columns, row)
        batch.append(parsed)
        if len(batch) >= batch_size:
            handler(batch)
            batch = []
    if batch:
        handler(batch)


# ---------- convenience query helpers ----------
def count_failed_on_date(path: str,
                         target_date: Optional[datetime.date] = None,
                         date_field: str = "activity start time_dt",
                         batch_size: int = 2000) -> int:
    """
    Count rows where status indicates failure and date (in date_field) == target_date.
    - date_field defaults to parsed 'activity start time_dt' (see parse_csv_row)
    - If target_date is None, defaults to today's date in DEFAULT_TZ.
    """
    if target_date is None:
        target_date = datetime.datetime.now(tz=DEFAULT_TZ).date()

    count = 0

    def handler(batch: List[Dict[str, Any]]):
        nonlocal count
        for r in batch:
            status_norm = r.get("status_norm")
            if status_norm and "fail" in status_norm:
                dt = r.get(date_field)
                if isinstance(dt, datetime.datetime):
                    if dt.date() == target_date:
                        count += 1
                else:
                    pt = r.get("Pipeline trigger time", "")
                    if pt and target_date.isoformat() in pt:
                        count += 1

    process_file(path, handler=handler, batch_size=batch_size)
    return count


# If run directly, quick demo
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Demo pipeline_txt_connector")
    parser.add_argument("file", help="path to .txt file")
    parser.add_argument("--count-failed-today", action="store_true")
    args = parser.parse_args()

    if args.count_failed_today:
        c = count_failed_on_date(args.file)
        print("Failed count (today):", c)
    else:
        def print_handler(batch):
            for r in batch[:5]:
                print(r)
        process_file(args.file, print_handler, batch_size=10)
