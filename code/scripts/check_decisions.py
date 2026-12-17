"""Measure the evidence behind the open-question decisions (Q1–Q8) and write
notes/decision_evidence.md. decisions.md cites these numbers.

Usage (from the repository root):
    uv run --project code python code/scripts/check_decisions.py [--out code/notes/decision_evidence.md]

Each check rebuilds values from the raw tables and compares them with the worked plans in
sample_output.csv. Read-only.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _dataset as ds  # noqa: E402

DAY_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "fourteen": 14, "thirty": 30}


def r2(x: float) -> float:
    return round(x + 0.0, 2)


def pair_rollup(dels, req):
    """Per-delivery status and sums for one (ad, scope) pair, using latest visible snapshots."""
    as_of, event, metric = req["as_of"], req["success_event"], req["secondary_metric"]
    out = {"statuses": [], "spend_all": 0.0, "spend_settled": 0.0, "outcomes": 0,
           "num": 0, "den": 0, "sec_pending": 0, "sec_missing": 0, "windows": set()}
    for did, spend in dels:
        out["spend_all"] += spend
        o = ds.latest_outcome(did, event, as_of)
        if o is None:
            out["statuses"].append("none")
        elif o[1] is None:
            out["statuses"].append("pending")
        else:
            out["statuses"].append("confirmed")
            out["outcomes"] += o[1]
            out["spend_settled"] += spend
        s = ds.latest_secondary(did, metric, as_of)
        if s is None:
            out["sec_missing"] += 1
        else:
            out["windows"].add(s[3])
            if s[1] is None:
                out["sec_pending"] += 1
            else:
                out["num"] += s[1]
                out["den"] += s[2]
    return out


def q1_q4_q7_metrics() -> tuple[str, str, str, str]:
    reqs = {r["case_id"]: r for r in ds.requests("sample")}
    gold = ds.sample_output()
    c = collections.Counter()
    for cid, req in reqs.items():
        pairs = ds.visible_pairs(cid, req["as_of"])
        scopes = ds.case_scopes(cid)
        eligible_pairs = {p for p in pairs if scopes[p[1]][0] == 1}
        entries = json.loads(gold[cid]["decision_metrics_json"])
        listed = {(m["ad_variant_id"], m["scope"]["scope_id"]) for m in entries}
        c["coverage_exact" if listed == eligible_pairs else "coverage_differs"] += 1
        for m in entries:
            key = (m["ad_variant_id"], m["scope"]["scope_id"])
            roll = pair_rollup(pairs.get(key, []), req)
            p, s = m["primary"], m["secondary"]
            n = roll["outcomes"]
            if p["name"] == "cost_per_outcome" and p["status"] == "confirmed" and n:
                a, b = r2(roll["spend_all"] / n), r2(roll["spend_settled"] / n)
                c["cpo_total"] += 1
                c["cpo_all_spend_match"] += a == p["value"]
                c["cpo_settled_spend_match"] += b == p["value"]
                c["cpo_rules_differ"] += a != b
            if p["name"] == "net_value" and p["status"] == "confirmed":
                value = float(req["outcome_value_usd"])
                incentive = float(req["incentive_cost_usd"] or 0)
                calc = r2(n * value - roll["spend_settled"] - n * incentive)
                c["nv_total"] += 1
                c["nv_match"] += calc == p["value"]
            if p["name"] == "max_confirmed_outcomes" and p["status"] == "confirmed":
                c["mco_total"] += 1
                c["mco_match"] += n == p["value"]
            if "spend_usd" in m:
                c["spend_field_total"] += 1
                c["spend_field_match"] += r2(roll["spend_settled"]) == r2(m["spend_usd"])
            if s["status"] == "confirmed":
                c["sec_conf_total"] += 1
                c["sec_conf_match"] += bool(roll["den"]) and r2(roll["num"] / roll["den"] * 100) == s["value"]
                c[f"sec_conf_window_{sorted(roll['windows'])}"] += 1
            else:
                c[f"sec_{s['status']}_total"] += 1
                c[f"sec_{s['status']}_latest_pending"] += roll["sec_pending"] > 0
            c[f"primary_status_{p['status']}"] += 1

    # Q1 relevance across both request files: do pairs mix settled and unsettled deliveries?
    mix = collections.Counter()
    for kind in ("sample", "scored"):
        for req in ds.requests(kind):
            scopes = ds.case_scopes(req["case_id"])
            for (ad, scope), dels in ds.visible_pairs(req["case_id"], req["as_of"]).items():
                if scopes[scope][0] != 1:
                    continue
                st = {("none" if o is None else "pending" if o[1] is None else "confirmed")
                      for o in (ds.latest_outcome(d, req["success_event"], req["as_of"]) for d, _ in dels)}
                mix[(kind, "/".join(sorted(st)))] += 1

    q1 = "\n".join([
        "## Q1. Spend for unsettled cohorts",
        "",
        f"- Gold confirmed `cost_per_outcome` entries rebuilt: {c['cpo_total']}.",
        f"  - match with all visible spend: {c['cpo_all_spend_match']}",
        f"  - match with spend of settled deliveries only: {c['cpo_settled_spend_match']}",
        f"  - entries where the two rules give different values: {c['cpo_rules_differ']}",
        f"- Gold `spend_usd` fields matching settled-delivery spend: {c['spend_field_match']} of {c['spend_field_total']}.",
        "- Eligible (ad, scope) pairs by the set of delivery statuses at `as_of`:",
        *[f"  - {k[0]}: `{k[1]}` = {v}" for k, v in sorted(mix.items())],
    ])
    q4 = "\n".join([
        "## Q4. Net value",
        "",
        f"- Gold `net_value` entries rebuilt as `outcomes × outcome_value_usd − spend − outcomes × incentive`: "
        f"{c['nv_match']} of {c['nv_total']} match.",
        f"- Gold `max_confirmed_outcomes` entries equal to the confirmed outcome count: {c['mco_match']} of {c['mco_total']}.",
    ])
    q7 = "\n".join([
        "## Q7. Partial review window, and the other status labels",
        "",
        f"- Gold confirmed secondary values rebuilt as pooled `Σ numerator / Σ denominator × 100` from the latest "
        f"visible snapshots: {c['sec_conf_match']} of {c['sec_conf_total']} match.",
        *[f"  - windows seen on confirmed entries {k.removeprefix('sec_conf_window_')}: {v}"
          for k, v in sorted(c.items()) if k.startswith("sec_conf_window_")],
        f"- Gold pending secondary entries: {c['sec_pending_total']}; latest visible snapshot pending in "
        f"{c['sec_pending_latest_pending']} of them.",
        f"- Gold `partial_window` entries: {c['sec_partial_window_total']}. Gold `unavailable` entries: {c['sec_unavailable_total']}.",
        f"- Gold primary statuses: confirmed {c['primary_status_confirmed']}, pending {c['primary_status_pending']}.",
        "",
        q7_names(),
    ])
    coverage = (f"## Metric coverage\n\n- Rows whose `decision_metrics_json` lists exactly the delivered pairs in "
                f"eligible scopes: {c['coverage_exact']} of {len(reqs)}.")
    return q1, q4, q7, coverage


def q7_names() -> str:
    """Compare window_days with any day count in the metric name, across both request files."""
    c = collections.Counter()
    for kind in ("sample", "scored"):
        for req in ds.requests(kind):
            m = re.search(r"(\d+|" + "|".join(DAY_WORDS) + r")_day", req["secondary_metric"])
            if not m:
                continue
            days = int(m.group(1)) if m.group(1).isdigit() else DAY_WORDS[m.group(1)]
            for dels in ds.visible_pairs(req["case_id"], req["as_of"]).values():
                for did, _ in dels:
                    s = ds.latest_secondary(did, req["secondary_metric"], req["as_of"])
                    if s:
                        c[(kind, "shorter" if s[3] < days else "full")] += 1
    rows = ", ".join(f"{k[0]} {k[1]} = {v}" for k, v in sorted(c.items())) or "none"
    return f"- Snapshots of metrics with a day count in the name, by window against that count: {rows}."


def q2_q3_q5_q8() -> tuple[str, str, str, str]:
    reqs = {r["case_id"]: r for r in ds.requests("sample")}
    gold = ds.sample_output()
    c = collections.Counter()
    capacity_rows = []
    for cid, req in reqs.items():
        as_of = req["as_of"]
        scopes = ds.case_scopes(cid)
        for e in json.loads(gold[cid]["evidence_refs_json"]):
            sid = e["source_id"]
            if not sid.startswith("ad-limit_"):
                continue
            scope, ad = ds.db("ad_limits").execute(
                "SELECT scope_id, ad_id FROM ad_limits WHERE limit_id = ?", (sid,)).fetchone()
            cur = ds.current_limit(scope, ad, as_of)
            c["limits_cited"] += 1
            c["limits_cited_current"] += bool(cur) and cur[0] == sid
        allocs = json.loads(gold[cid]["allocations_json"])
        per_scope: dict[str, float] = collections.defaultdict(float)
        ads_per_scope: dict[str, int] = collections.Counter()
        budget = float(req["budget_usd"])
        for a in allocs:
            ad, scope, amt = a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]
            c["allocs"] += 1
            c["allocs_whole_dollars"] += float(amt).is_integer()
            c["allocs_eligible"] += scopes.get(scope, (0, None))[0] == 1
            per_scope[scope] += amt
            ads_per_scope[scope] += 1
            cap_scope = scopes[scope][1]
            cur = ds.current_limit(scope, ad, as_of)
            caps = [budget] + ([cap_scope] if cap_scope is not None else []) + ([cur[1]] if cur and cur[1] is not None else [])
            c["allocs_within_pair_cap"] += amt <= min(caps) + 1e-9
            if cur and cur[2] is not None:
                roll = pair_rollup(ds.visible_pairs(cid, as_of).get((ad, scope), []), req)
                cpo = roll["spend_settled"] / roll["outcomes"] if roll["outcomes"] else None
                capacity_rows.append(
                    f"  - allocation {amt} with ad cap {cur[1]}, capacity {cur[2]} units, scope cap {cap_scope}; "
                    f"capacity × cost per outcome = {r2(cur[2] * cpo) if cpo else 'n/a'}")
        for scope, total in per_scope.items():
            cap = scopes[scope][1]
            c["scopes_funded"] += 1
            c["scope_totals_within_cap"] += cap is None or total <= cap + 1e-9
            if ads_per_scope[scope] > 1:
                c["scopes_with_several_ads"] += 1
                c["scopes_several_ads_total_at_cap"] += cap is not None and abs(total - cap) < 1e-9
        unalloc = float(gold[cid]["unallocated_budget_usd"])
        c["rows"] += 1
        c["unallocated_consistent"] += abs(budget - sum(a["allocation_usd"] for a in allocs) - unalloc) < 1e-6

    # Capacity limits that apply at a scored or sample cutoff.
    cap_apply = collections.Counter()
    for kind in ("sample", "scored"):
        for req in ds.requests(kind):
            for scope in ds.case_scopes(req["case_id"]):
                for (lid,) in ds.db("ad_limits").execute(
                        "SELECT limit_id FROM ad_limits WHERE scope_id = ? AND remaining_capacity IS NOT NULL", (scope,)):
                    row = ds.db("ad_limits").execute(
                        "SELECT ad_id, max_spend_usd, remaining_capacity FROM ad_limits WHERE limit_id = ?", (lid,)).fetchone()
                    cur = ds.current_limit(scope, row[0], req["as_of"])
                    if cur and cur[0] == lid:
                        cap_apply[(kind, "zero" if row[2] == 0 else "nonzero")] += 1

    q2 = "\n".join([
        "## Q2. Current ad limit",
        "",
        f"- Ad limits cited by the worked plans: {c['limits_cited']}; current under the rule: {c['limits_cited_current']}.",
        f"- Allocations within min(budget, scope cap, current ad-limit cap): {c['allocs_within_pair_cap']} of {c['allocs']}.",
    ])
    q3 = "\n".join([
        "## Q3. Remaining capacity",
        "",
        "- Capacity limits that are the current limit at a cutoff: "
        + ", ".join(f"{k[0]} {k[1]} = {v}" for k, v in sorted(cap_apply.items())) + ".",
        "- Funded gold pairs with a current capacity limit:",
        *(capacity_rows or ["  - none"]),
    ])
    q5 = "\n".join([
        "## Q5. Whole dollars",
        "",
        f"- Gold allocations that are whole dollars: {c['allocs_whole_dollars']} of {c['allocs']}.",
        f"- Gold allocations in eligible scopes: {c['allocs_eligible']} of {c['allocs']}.",
        f"- Rows where `unallocated_budget_usd` = budget − Σ allocations: {c['unallocated_consistent']} of {c['rows']}.",
    ])
    q8 = "\n".join([
        "## Q8. Scope cap shared across ads",
        "",
        f"- Funded scopes whose total allocation is within the scope cap: {c['scope_totals_within_cap']} of {c['scopes_funded']}.",
        f"- Funded scopes with more than one ad: {c['scopes_with_several_ads']}; of those, total exactly at the scope cap: "
        f"{c['scopes_several_ads_total_at_cap']}.",
    ])
    return q2, q3, q5, q8


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="write markdown here instead of stdout")
    args = parser.parse_args()
    q1, q4, q7, coverage = q1_q4_q7_metrics()
    q2, q3, q5, q8 = q2_q3_q5_q8()
    body = "\n\n".join([
        "# Decision evidence",
        f"Generated by `code/scripts/check_decisions.py` on {date.today().isoformat()}. "
        "Values are rebuilt from the raw tables and compared with `dataset/sample_output.csv`. "
        "The decisions themselves are in `decisions.md`.",
        q1, q2, q3, q4, q5, q7, q8, coverage,
    ]) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
