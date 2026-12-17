"""Output contract (§12, EC-OUT). Milestone M0: every worked plan parses and passes."""

from __future__ import annotations

import csv
import json

import pytest

from agent.io.csv_writer import HEADER, HEADER_LINE, dump_json, row_to_cells, write_rows
from agent.models import OutputRow
from agent.validator import parse_cells, validate_cells

from .conftest import DATASET_DIR


def _cells(gold, which: str, **changes: str) -> dict[str, str]:
    return {**gold[which], **changes}


def _codes(issues) -> set[tuple[str, str]]:
    return {(i.level, i.code) for i in issues}


# --- M0 ---

def test_m0_every_gold_row_parses_and_passes(gold, store) -> None:
    assert len(gold) == 37
    for case_id, cells in gold.items():
        row, issues = parse_cells(cells)
        assert row is not None and issues == [], (case_id, issues)
        assert validate_cells(cells, store) == [], case_id


def test_m0_writer_reproduces_gold(gold, tmp_path) -> None:
    rows = [parse_cells(cells)[0] for cells in gold.values()]
    out = tmp_path / "out.csv"
    write_rows(out, rows)
    with out.open(encoding="utf-8", newline="") as fh:
        written = {r["case_id"]: r for r in csv.DictReader(fh)}
    assert list(written) == list(gold)
    for case_id, g in gold.items():
        w = written[case_id]
        assert w["unallocated_budget_usd"] == g["unallocated_budget_usd"]
        assert w["rationale"] == g["rationale"]
        for col in HEADER:
            if col.endswith("_json"):
                assert json.loads(w[col]) == json.loads(g[col]), (case_id, col)
        # Columns whose key order is fixed come back byte for byte.
        assert w["allocations_json"] == g["allocations_json"], case_id
        assert w["evidence_refs_json"] == g["evidence_refs_json"], case_id


def test_header() -> None:
    assert HEADER_LINE == (DATASET_DIR / "sample_output.csv").read_text(encoding="utf-8").split("\n", 1)[0]


def test_encoding_and_line_endings(gold, tmp_path) -> None:
    out = tmp_path / "out.csv"
    write_rows(out, [parse_cells(c)[0] for c in gold.values()])
    raw = out.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw
    assert raw.decode("utf-8").startswith(HEADER_LINE + "\n")


def test_append_writes_header_once(gold, tmp_path) -> None:
    rows = [parse_cells(c)[0] for c in list(gold.values())[:3]]
    out = tmp_path / "out.csv"
    write_rows(out, rows[:1], append=True)
    write_rows(out, rows[1:], append=True)
    assert out.read_text(encoding="utf-8").count(HEADER_LINE) == 1
    assert len(list(csv.DictReader(out.open(encoding="utf-8", newline="")))) == 3


# --- formatting ---

def _row(**changes) -> OutputRow:
    base = dict(case_id="c", allocations=[], unallocated_budget_usd=125.0, decision_metrics=[],
                creative_recommendations=[], comparisons=[], evidence_refs=[], rationale="Nothing is fundable.")
    base.update(changes)
    return OutputRow.model_validate(base)


def test_empty_arrays() -> None:
    cells = row_to_cells(_row())
    assert all(cells[c] == "[]" for c in HEADER if c.endswith("_json"))  # EC-OUT-02, EC-ALLOC-02
    assert cells["unallocated_budget_usd"] == "125"


def test_numbers() -> None:
    metric = {"ad_variant_id": "a", "scope": {"scope_id": "s"},
              "primary": {"name": "cost_per_outcome", "value": 10 / 3, "unit": "USD", "status": "confirmed"},
              "secondary": {"name": "m", "value": 0.0, "unit": "percent", "status": "confirmed",
                            "operator": "<=", "limit": 10.0, "meets_limit": True}}
    cells = row_to_cells(_row(allocations=[{"ad_variant_id": "a", "scope": {"scope_id": "s"}, "allocation_usd": 55.0}],
                              decision_metrics=[metric], unallocated_budget_usd=70.5))
    assert cells["allocations_json"] == '[{"ad_variant_id":"a","scope":{"scope_id":"s"},"allocation_usd":55}]'
    dm = json.loads(cells["decision_metrics_json"])[0]
    assert dm["primary"]["value"] == 3.33 and dm["secondary"]["limit"] == 10
    assert '"limit":10,' in cells["decision_metrics_json"] and '"value":0.0' in cells["decision_metrics_json"]
    assert cells["unallocated_budget_usd"] == "70.5"


def test_null_vs_zero() -> None:
    metric = {"ad_variant_id": "a", "scope": {"scope_id": "s"},
              "primary": {"name": "cost_per_outcome", "value": None, "unit": "USD", "status": "pending"},
              "secondary": {"name": "m", "value": None, "unit": "percent", "status": "pending",
                            "operator": "<=", "limit": 5, "meets_limit": None}}
    dm = json.loads(row_to_cells(_row(decision_metrics=[metric]))["decision_metrics_json"])[0]
    assert dm["primary"]["value"] is None and dm["secondary"]["meets_limit"] is None
    assert "spend_usd" not in dm  # optional extras left out rather than null


def test_quoting_and_unicode_roundtrip(tmp_path) -> None:
    text = 'Book "London" first, then\nSeattle — 3.33% ≤ 10% · café ☕'
    row = _row(rationale=text, evidence_refs=[{"source_id": "x", "detail": text}])
    out = tmp_path / "out.csv"
    write_rows(out, [row])
    back = next(csv.DictReader(out.open(encoding="utf-8", newline="")))
    assert back["rationale"] == text
    assert json.loads(back["evidence_refs_json"])[0]["detail"] == text
    assert "—" in back["evidence_refs_json"]  # ensure_ascii=False
    assert "\n" not in back["evidence_refs_json"].replace("\\n", "")  # JSON stays single-line


def test_non_finite_numbers_rejected() -> None:
    with pytest.raises(ValueError):
        dump_json([{"value": float("nan")}])


# --- contract failures ---

def test_extras(gold) -> None:
    # Known extras parse cleanly (EC-OUT-07); an unknown field is a warning, not a failure.
    assert parse_cells(gold["case_636"])[1] == []
    data = json.loads(gold["case_01"]["allocations_json"])
    data[0]["confidence"] = "high"
    row, issues = parse_cells(_cells(gold, "case_01", allocations_json=json.dumps(data)))
    assert row is not None and _codes(issues) == {("WARN", "EV-C12")}


@pytest.mark.parametrize("column, mutate, code", [
    ("allocations_json", lambda d: d[0].update(allocation_usd="55"), "EV-C06"),     # number as a string
    ("allocations_json", lambda d: d[0].pop("scope"), "EV-C04"),
    ("decision_metrics_json", lambda d: d[0]["primary"].update(status="final"), "EV-C05"),
    ("decision_metrics_json", lambda d: d[0]["secondary"].update(operator="<"), "EV-C05"),
    ("decision_metrics_json", lambda d: d[0]["secondary"].update(meets_limit=None), "EV-C08"),
    ("comparisons_json", lambda d: d[1].update(comparison_id="ab-test_01"), "EV-C09"),
    ("comparisons_json", lambda d: d[0].update(finding=""), "EV-C09"),
    ("comparisons_json", lambda d: d[0].update(arms="arm_01"), "EV-C06"),
    ("comparisons_json", lambda d: d[0].update(status="done"), "EV-C05"),
])
def test_contract_failures(gold, column, mutate, code) -> None:
    data = json.loads(gold["case_01"][column])
    mutate(data)
    row, issues = parse_cells(_cells(gold, "case_01", **{column: json.dumps(data)}))
    assert row is None and ("FAIL", code) in _codes(issues), issues


@pytest.mark.parametrize("changes, code", [
    ({"allocations_json": "{}"}, "EV-C03"),
    ({"allocations_json": ""}, "EV-C03"),
    ({"evidence_refs_json": "[1, 2]"}, "EV-C03"),
    ({"unallocated_budget_usd": "-1"}, "EV-C07"),
    ({"unallocated_budget_usd": "about 15"}, "EV-C07"),
    ({"rationale": "  "}, "EV-C10"),
    ({"case_id": ""}, "EV-C02"),
])
def test_cell_failures(gold, changes, code) -> None:
    row, issues = parse_cells(_cells(gold, "case_01", **changes))
    assert row is None and ("FAIL", code) in _codes(issues)


def test_long_rationale_warns(gold) -> None:
    row, issues = parse_cells(_cells(gold, "case_01", rationale="x" * 700))
    assert row is not None and _codes(issues) == {("WARN", "EV-C10")}


def test_business_rule_failure_in_a_row(gold, store) -> None:
    data = json.loads(gold["case_01"]["allocations_json"])
    data[0]["allocation_usd"] = 60  # above the $55 current ad limit
    issues = validate_cells(_cells(gold, "case_01", allocations_json=json.dumps(data), unallocated_budget_usd="10"), store)
    assert ("FAIL", "OVER_AD_LIMIT") in _codes(issues)


def test_decision_metric_for_unfunded_pair_allowed(gold) -> None:
    # EC-OUT-08: case_01 lists 4 metric entries for 2 allocations.
    row, _ = parse_cells(gold["case_01"])
    assert len(row.decision_metrics) == 4 and len(row.allocations) == 2


def test_dump_is_compact() -> None:
    assert dump_json([{"a": 1, "b": [1, 2]}]) == '[{"a":1,"b":[1,2]}]'
