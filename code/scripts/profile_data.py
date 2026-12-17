"""Profile the dataset for P0 and write notes/data_profile.md.

Usage (from the repository root):
    uv run --project code python code/scripts/profile_data.py [--out code/notes/data_profile.md]

Read-only: every SQLite file is opened with mode=ro.
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _dataset as ds  # noqa: E402

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def table(headers: list[str], rows: list[list[object]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def one(sql: str, db: str, params: tuple = ()) -> object:
    return ds.db(db).execute(sql, params).fetchone()[0]


def section_tables() -> str:
    rows = [[t, one(f"SELECT COUNT(*) FROM {t}", t)] for t in ds.TABLES]
    bad_dates = []
    date_cols = {
        "delivery_report": ["delivery_date"], "outcome_reports": ["reported_on", "settles_on"],
        "secondary_reports": ["reported_on", "settles_on"], "ab_tests": ["reported_on"],
        "video_segment_metrics": ["reported_on"], "ad_limits": ["effective_on", "reported_on"],
    }
    for t, cols in date_cols.items():
        for c in cols:
            for (v,) in ds.db(t).execute(f"SELECT {c} FROM {t} WHERE {c} IS NOT NULL"):
                if not DATE_RE.match(v):
                    bad_dates.append(f"{t}.{c}={v!r}")
    note = f"All date columns are ISO `YYYY-MM-DD`: {'yes' if not bad_dates else 'no — ' + ', '.join(bad_dates[:5])}."
    return "## Tables\n\n" + table(["Table", "Rows"], rows) + "\n\n" + note


def section_requests() -> str:
    parts = ["## Requests"]
    for kind in ("scored", "sample"):
        reqs = ds.requests(kind)
        cols = list(reqs[0])
        blanks = [[c, sum(1 for r in reqs if not r[c].strip())] for c in cols if any(not r[c].strip() for r in reqs)]
        objectives = collections.Counter(r["objective"] for r in reqs)
        operators = collections.Counter(r["secondary_operator"] for r in reqs)
        lengths = [len(r["question"]) for r in reqs]
        non_ascii = sum(1 for r in reqs if any(ord(ch) > 127 for ch in r["question"]))
        parts.append(f"### {kind} ({len(reqs)} rows, {len({r['campaign_id'] for r in reqs})} campaigns)\n")
        parts.append(table(["Field", "Value"], [
            ["objective", dict(objectives)],
            ["secondary_operator", dict(operators)],
            ["question length (min / max)", f"{min(lengths)} / {max(lengths)}"],
            ["questions with non-ASCII characters", non_ascii],
            ["as_of range", f"{min(r['as_of'] for r in reqs)} to {max(r['as_of'] for r in reqs)}"],
            ["budget_usd range", f"{min(float(r['budget_usd']) for r in reqs)} to {max(float(r['budget_usd']) for r in reqs)}"],
        ]))
        parts.append("\nOften-blank columns:\n\n" + (table(["Column", "Blank rows"], blanks) if blanks else "none"))
        nv = [r for r in reqs if r["objective"] == "net_value"]
        parts.append(f"\n`net_value` rows with blank `outcome_value_usd`: {sum(1 for r in nv if not r['outcome_value_usd'].strip())} of {len(nv)}.")
    return "\n\n".join(parts)


def section_snapshots() -> str:
    o = "outcome_reports"
    s = "secondary_reports"
    multi_o = one("SELECT COUNT(*) FROM (SELECT 1 FROM outcome_reports GROUP BY delivery_id, event HAVING COUNT(*) > 1)", o)
    multi_s = one("SELECT COUNT(*) FROM (SELECT 1 FROM secondary_reports GROUP BY delivery_id, metric HAVING COUNT(*) > 1)", s)
    windows = dict(ds.db(s).execute("SELECT window_days, COUNT(*) FROM secondary_reports GROUP BY window_days").fetchall())
    multi_window = ds.db(s).execute(
        "SELECT metric, GROUP_CONCAT(DISTINCT window_days) FROM secondary_reports GROUP BY metric "
        "HAVING COUNT(DISTINCT window_days) > 1").fetchall()
    rows = [
        ["Outcome (delivery, event) pairs with more than one snapshot", multi_o],
        ["Outcome snapshots pending (`count` NULL, `settles_on` set)", one("SELECT COUNT(*) FROM outcome_reports WHERE settles_on IS NOT NULL", o)],
        ["Outcome snapshots with `count = 0`", one("SELECT COUNT(*) FROM outcome_reports WHERE count = 0", o)],
        ["Distinct outcome events / measurement definitions", f"{one('SELECT COUNT(DISTINCT event) FROM outcome_reports', o)} / {one('SELECT COUNT(DISTINCT measurement_definition) FROM outcome_reports', o)}"],
        ["Secondary (delivery, metric) pairs with more than one snapshot", multi_s],
        ["Secondary snapshots pending", one("SELECT COUNT(*) FROM secondary_reports WHERE settles_on IS NOT NULL", s)],
        ["Secondary snapshots with `numerator = 0`", one("SELECT COUNT(*) FROM secondary_reports WHERE numerator = 0", s)],
        ["Secondary snapshots with `denominator = 0`", one("SELECT COUNT(*) FROM secondary_reports WHERE denominator = 0", s)],
        ["Secondary `window_days` distribution", windows],
        ["Metrics reported with more than one `window_days`", f"{len(multi_window)} of {one('SELECT COUNT(DISTINCT metric) FROM secondary_reports', s)}"],
    ]
    detail = "\n".join(f"- `{m}`: {w}" for m, w in multi_window)
    return "## Outcome and secondary snapshots\n\n" + table(["Measure", "Value"], rows) + "\n\nMetrics with several windows:\n\n" + detail


def section_limits() -> str:
    a = "ad_limits"
    scored = ds.requests("scored")
    after_report = after_effect = 0
    for r in scored:
        scopes = list(ds.case_scopes(r["case_id"]))
        if not scopes:
            continue
        marks = ",".join("?" * len(scopes))
        for eff, rep in ds.db(a).execute(f"SELECT effective_on, reported_on FROM ad_limits WHERE scope_id IN ({marks})", scopes):
            if rep > r["as_of"]:
                after_report += 1
            elif eff > r["as_of"]:
                after_effect += 1
    rows = [
        ["Scope and ad pairs with more than one limit", one("SELECT COUNT(*) FROM (SELECT 1 FROM ad_limits GROUP BY scope_id, ad_id HAVING COUNT(*) > 1)", a)],
        ["Limits announced in advance (`effective_on > reported_on`)", one("SELECT COUNT(*) FROM ad_limits WHERE effective_on > reported_on", a)],
        ["Limits with `max_spend_usd = 0` / `remaining_capacity = 0`", f"{one('SELECT COUNT(*) FROM ad_limits WHERE max_spend_usd = 0', a)} / {one('SELECT COUNT(*) FROM ad_limits WHERE remaining_capacity = 0', a)}"],
        ["Limits that set `remaining_capacity`", one("SELECT COUNT(*) FROM ad_limits WHERE remaining_capacity IS NOT NULL", a)],
        ["Limits with a fractional `max_spend_usd`", one("SELECT COUNT(*) FROM ad_limits WHERE max_spend_usd <> CAST(max_spend_usd AS INTEGER)", a)],
        ["Scored cases: limits on case scopes reported after `as_of`", after_report],
        ["Scored cases: limits reported in time but effective after `as_of`", after_effect],
    ]
    return "## Ad limits\n\n" + table(["Measure", "Value"], rows)


def section_scopes() -> str:
    c = "case_scopes"
    short = 0
    for r in ds.requests("scored"):
        caps = [m for e, m in ds.case_scopes(r["case_id"]).values() if e == 1]
        if caps and all(m is not None for m in caps) and sum(caps) < float(r["budget_usd"]):
            short += 1
    rows = [
        ["Client scopes / peer scopes", f"{one('SELECT COUNT(*) FROM case_scopes WHERE case_id IS NOT NULL', c)} / {one('SELECT COUNT(*) FROM case_scopes WHERE case_id IS NULL', c)}"],
        ["Eligible scopes with no cap (NULL)", one("SELECT COUNT(*) FROM case_scopes WHERE eligible = 1 AND max_spend_usd IS NULL", c)],
        ["Eligible scopes with a cap of 0", one("SELECT COUNT(*) FROM case_scopes WHERE eligible = 1 AND max_spend_usd = 0", c)],
        ["Scopes with a fractional cap", one("SELECT COUNT(*) FROM case_scopes WHERE max_spend_usd <> CAST(max_spend_usd AS INTEGER)", c)],
        ["Scored cases whose eligible caps are all set and add up to less than the budget", short],
    ]
    return "## Scopes\n\n" + table(["Measure", "Value"], rows)


def section_media() -> str:
    ads = ds.db("ads").execute("SELECT ad_id, ad_source, ad_copy, cta, media_path FROM ads").fetchall()
    kinds = collections.Counter()
    missing = []
    files = set()
    for ad_id, _src, _copy, _cta, path in ads:
        parts = [p.strip() for p in (path or "").splitlines() if p.strip()]
        if not parts:
            kinds["text"] += 1
            continue
        for p in parts:
            files.add(p)
            if not (ds.DATASET / p).is_file():
                missing.append(f"{ad_id}: {p}")
        if missing and missing[-1].startswith(ad_id + ":"):
            kinds["missing"] += 1
        elif len(parts) > 1:
            kinds["carousel"] += 1
        elif parts[0].lower().endswith(".mp4"):
            kinds["video"] += 1
        else:
            kinds["image"] += 1
    rows = [
        ["Ads (campaign / peer)", f"{sum(1 for a in ads if a[1] == 'campaign')} / {sum(1 for a in ads if a[1] == 'peer')}"],
        ["Media type counts", dict(kinds)],
        ["Distinct media files referenced", len(files)],
        ["Referenced files missing on disk", len(missing)],
        ["Ads with NULL copy / NULL CTA", f"{sum(1 for a in ads if a[2] is None)} / {sum(1 for a in ads if a[3] is None)}"],
        ["Deliveries with no `video_starts`", one("SELECT COUNT(*) FROM delivery_report WHERE video_starts IS NULL", "delivery_report")],
        ["Deliveries with segment metrics", one("SELECT COUNT(DISTINCT delivery_id) FROM video_segment_metrics", "video_segment_metrics")],
        ["A/B tests / arms per test (max) / deliveries per arm (max)",
         f"{one('SELECT COUNT(DISTINCT comparison_id) FROM ab_tests', 'ab_tests')} / "
         f"{one('SELECT MAX(n) FROM (SELECT COUNT(DISTINCT arm_id) n FROM ab_tests GROUP BY comparison_id)', 'ab_tests')} / "
         f"{one('SELECT MAX(n) FROM (SELECT COUNT(*) n FROM ab_tests GROUP BY comparison_id, arm_id)', 'ab_tests')}"],
    ]
    text = "## Creatives and comparisons\n\n" + table(["Measure", "Value"], rows)
    if missing:
        text += "\n\nMissing files:\n\n" + "\n".join(f"- {m}" for m in missing)
    return text


def section_cutoff() -> str:
    late = 0
    pend_pairs = 0
    for r in ds.requests("scored"):
        scopes = list(ds.case_scopes(r["case_id"]))
        marks = ",".join("?" * len(scopes))
        late += ds.db("delivery_report").execute(
            f"SELECT COUNT(*) FROM delivery_report WHERE scope_id IN ({marks}) AND delivery_date > ?",
            (*scopes, r["as_of"])).fetchone()[0]
        for (ad, scope), dels in ds.visible_pairs(r["case_id"], r["as_of"]).items():
            snaps = [ds.latest_outcome(d, r["success_event"], r["as_of"]) for d, _ in dels]
            if snaps and all(s is not None and s[1] is None for s in snaps):
                pend_pairs += 1
    rows = [
        ["Scored client deliveries dated after `as_of`", late],
        ["Scored (ad, scope) pairs whose primary outcome is pending at `as_of`", pend_pairs],
    ]
    return "## Cutoff\n\n" + table(["Measure", "Value"], rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="write markdown here instead of stdout")
    args = parser.parse_args()
    body = "\n\n".join([
        "# Data profile",
        f"Generated by `code/scripts/profile_data.py` on {date.today().isoformat()} from `dataset/` (read-only).",
        section_tables(), section_requests(), section_scopes(), section_limits(),
        section_snapshots(), section_cutoff(), section_media(),
    ]) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
