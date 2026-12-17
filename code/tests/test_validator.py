"""File-level validation (EV-C01, EV-C02, EV-C11, EV-RUN-01) and the validate command."""

from __future__ import annotations

from pathlib import Path

from agent.io.csv_writer import HEADER_LINE
from agent.validator import validate_file

from .conftest import DATASET_DIR

SAMPLE_OUT = DATASET_DIR / "sample_output.csv"
SAMPLE_REQUESTS = DATASET_DIR / "sample_marketing_requests.csv"


def _codes(report) -> set[tuple[str, str]]:
    return {(i.level, i.code) for i in report.issues}


def _copy(tmp_path: Path, text: str | None = None, raw: bytes | None = None) -> Path:
    out = tmp_path / "out.csv"
    if raw is not None:
        out.write_bytes(raw)
    else:
        out.write_text(text if text is not None else SAMPLE_OUT.read_text(encoding="utf-8"), encoding="utf-8", newline="")
    return out


def test_gold_file_passes(store) -> None:
    report = validate_file(SAMPLE_OUT, SAMPLE_REQUESTS, store)
    assert report.ok and report.rows == 37 and report.issues == []


def test_header_order(tmp_path, store) -> None:
    text = SAMPLE_OUT.read_text(encoding="utf-8")
    swapped = HEADER_LINE.replace("allocations_json,unallocated_budget_usd", "unallocated_budget_usd,allocations_json")
    report = validate_file(_copy(tmp_path, text.replace(HEADER_LINE, swapped, 1)), None, store)
    assert ("FAIL", "EV-C01") in _codes(report)
    spaced = validate_file(_copy(tmp_path, text.replace("case_id,", "case_id, ", 1)), None, store)
    assert ("FAIL", "EV-C01") in _codes(spaced)


def test_crlf_and_bom(tmp_path, store) -> None:
    raw = SAMPLE_OUT.read_bytes()
    assert ("FAIL", "EV-C11") in _codes(validate_file(_copy(tmp_path, raw=raw.replace(b"\n", b"\r\n")), None, store))
    assert ("FAIL", "EV-C11") in _codes(validate_file(_copy(tmp_path, raw=b"\xef\xbb\xbf" + raw), None, store))


def test_coverage(tmp_path, store) -> None:
    lines = SAMPLE_OUT.read_text(encoding="utf-8").split("\n")
    dropped = validate_file(_copy(tmp_path, "\n".join(lines[:1] + lines[2:])), SAMPLE_REQUESTS, store)
    assert ("FAIL", "EV-C02") in _codes(dropped) and ("FAIL", "EV-RUN-01") in _codes(dropped)
    duplicated = validate_file(_copy(tmp_path, "\n".join(lines[:2] + lines[1:])), SAMPLE_REQUESTS, store)
    assert ("FAIL", "EV-C02") in _codes(duplicated)
    wrong_file = validate_file(SAMPLE_OUT, DATASET_DIR / "marketing_requests.csv", store)
    assert ("FAIL", "EV-C02") in _codes(wrong_file)


def test_wrong_field_count(tmp_path, store) -> None:
    text = SAMPLE_OUT.read_text(encoding="utf-8").rstrip("\n") + "\ncase_99,[]\n"
    assert ("FAIL", "EV-C11") in _codes(validate_file(_copy(tmp_path, text), None, store))


def test_missing_file(tmp_path) -> None:
    assert ("FAIL", "EV-C11") in _codes(validate_file(tmp_path / "nope.csv"))


def test_validate_command(tmp_path, capsys) -> None:
    import main
    assert main.main(["validate", "--out", str(SAMPLE_OUT), "--requests", str(SAMPLE_REQUESTS)]) == 0
    assert "PASS: 37 rows" in capsys.readouterr().out
    bad = _copy(tmp_path, raw=SAMPLE_OUT.read_bytes().replace(b"\n", b"\r\n"))
    assert main.main(["validate", "--out", str(bad)]) == 1


def test_load_trace_facts_reads_value_terms_and_skips_bad_traces(tmp_path: Path) -> None:
    from agent.validator import load_trace_facts

    (tmp_path / "case_a.json").write_text(
        '{"facts": {"value_terms": [{"ad_id": "ad_x", "value_usd": 22.0, '
        '"published_on": "2026-01-02", "effective_on": "2026-01-02"}]}}', encoding="utf-8")
    (tmp_path / "case_b.json").write_text('{"status": "accepted"}', encoding="utf-8")
    (tmp_path / "case_c.json").write_text("not json", encoding="utf-8")
    found = load_trace_facts(tmp_path)
    assert set(found) == {"case_a"}
    assert [(t.ad_id, t.value_usd) for t in found["case_a"].value_terms] == [("ad_x", 22.0)]


def test_validate_file_passes_each_case_its_facts(store, monkeypatch) -> None:
    """A value term stated in the request text reaches check_plan only through the facts."""
    import agent.validator as validator
    from agent.models import RequestFacts

    seen: dict[str, object] = {}

    def spy(cells, store_=None, facts=None):
        seen[cells["case_id"]] = facts
        return []

    monkeypatch.setattr(validator, "validate_cells", spy)
    first = SAMPLE_OUT.read_text(encoding="utf-8").split("\n")[1].split(",", 1)[0]
    marker = RequestFacts()
    validator.validate_file(SAMPLE_OUT, None, store, {first: marker})
    assert seen[first] is marker
    assert all(value is None for case_id, value in seen.items() if case_id != first)
