"""Write and read ``output.csv`` in the exact contract format (architecture §12, EC-OUT).

- The header is exact, in this order.
- UTF-8 without a BOM, LF line endings, ``csv.QUOTE_MINIMAL``.
- Each ``_json`` cell is compact JSON (``separators=(",", ":")``, ``ensure_ascii=False``).
- Numbers: allocation amounts and limits that are whole are written as integers (``55``,
  ``10``); other floats are rounded to 2 decimals. ``null`` stays ``null`` and ``0`` stays ``0``.
"""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from agent.models import OutputRow

HEADER = (
    "case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
    "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale",
)
HEADER_LINE = ",".join(HEADER)
JSON_COLUMNS = {
    "allocations_json": "allocations",
    "decision_metrics_json": "decision_metrics",
    "creative_recommendations_json": "creative_recommendations",
    "comparisons_json": "comparisons",
    "evidence_refs_json": "evidence_refs",
}
_WHOLE_NUMBER_KEYS = frozenset({"allocation_usd", "limit"})


def _normalize(value: Any, key: str | None = None) -> Any:
    if isinstance(value, dict):
        return {k: _normalize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"non-finite number in {key!r}")
        if key in _WHOLE_NUMBER_KEYS and value.is_integer():
            return int(value)
        return round(value, 2)
    return value


def dump_json(value: Any) -> str:
    return json.dumps(_normalize(value), separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def format_amount(x: float) -> str:
    x = round(x, 2)
    return str(int(x)) if float(x).is_integer() else repr(x)


def row_to_cells(row: OutputRow) -> dict[str, str]:
    data = row.model_dump(mode="json")
    cells = {"case_id": row.case_id, "unallocated_budget_usd": format_amount(row.unallocated_budget_usd),
             "rationale": row.rationale}
    for column, field in JSON_COLUMNS.items():
        cells[column] = dump_json(data[field])
    return {k: cells[k] for k in HEADER}


def write_rows(path: Path, rows: Iterable[OutputRow], append: bool = False) -> int:
    """Write rows; with ``append`` add to an existing file (the header is written once)."""
    path = Path(path)
    new_file = not (append and path.exists() and path.stat().st_size > 0)
    count = 0
    with path.open("a" if append else "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        if new_file:
            writer.writerow(HEADER)
        for row in rows:
            cells = row_to_cells(row)
            writer.writerow([cells[k] for k in HEADER])
            count += 1
    return count


def replace_rows(path: Path, rows: Iterable[OutputRow]) -> list[str]:
    """Put each row in place of the existing row with its case ID, keeping the file's order.

    Other rows are rewritten through the same writer, so their bytes do not change. The file is
    replaced in one rename. Returns the case IDs replaced; a row whose case is not in the file is
    an error (this is for re-running cases, not adding them).
    """
    path = Path(path)
    rows = list(rows)
    with path.open(encoding="utf-8", newline="") as fh:
        records = list(csv.reader(fh))
    if not records or records[0] != list(HEADER):
        raise ValueError(f"{path} does not start with the output header")
    present = {record[0] for record in records[1:] if record}
    missing = sorted({row.case_id for row in rows} - present)
    if missing:
        raise ValueError(f"cases not in {path}: {missing}")
    new = {row.case_id: row_to_cells(row) for row in rows}
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        writer.writerow(HEADER)
        for record in records[1:]:
            if not record:
                continue
            cells = new.get(record[0])
            writer.writerow([cells[k] for k in HEADER] if cells else record)
    tmp.replace(path)
    return sorted(new)


def read_cells(path: Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))
