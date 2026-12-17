"""Build the synthetic fixtures SYN-01..SYN-13 (evals.md section 11, implementation-plan P8).

Each fixture is a real request with changed columns, an earlier or later ``as_of``, or a stated
fact, plus the expected result. Bases come from the tuning split only (never the held-out set);
SYN-08 uses a scored request because no tuning sample has a limit announced before it takes
effect. Expected values are computed with the agent's calculator here and then checked in
``tests/test_synthetic.py`` against the evaluator's independent recomputation, so a fixture
passes only when the two implementations agree. A few values are also pinned by hand in
``hand_checked`` (the arithmetic is written next to them).

Run: uv run python scripts/build_synthetic.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE))

from agent import calc  # noqa: E402
from agent.config import load_settings  # noqa: E402
from agent.data.asof import AsOfView  # noqa: E402
from agent.data.store import DataStore, id_key  # noqa: E402
from agent.models import RequestFacts, Status  # noqa: E402

OUT = CODE / "tests" / "fixtures" / "synthetic"
SPLIT = json.loads((CODE / "notes" / "split.json").read_text())
TUNING = set(SPLIT["tuning"])


def pairs_of(view: AsOfView) -> list[tuple[str, str]]:
    with view.unrecorded():
        return sorted({(d.ad_id, d.scope_id) for d in view.deliveries() if view.store.scopes[d.scope_id].eligible},
                      key=lambda p: (id_key(p[1]), id_key(p[0])))


def expected_pairs(store: DataStore, req, facts: RequestFacts | None = None) -> dict[str, dict]:
    facts = facts or RequestFacts()
    windows = ({req.secondary_metric: facts.stated_secondary_window_days}
               if facts.stated_secondary_window_days else None)
    view = AsOfView(store, req, stated_windows=windows)
    out = {}
    for ad, scope in pairs_of(view):
        pm = calc.pair_metrics(view, facts, scope, ad)
        e = pm.decision_entry()
        out[f"{ad}/{scope}"] = {
            "primary_status": e["primary"]["status"], "primary_value": e["primary"]["value"],
            "secondary_status": e["secondary"]["status"], "secondary_value": e["secondary"]["value"],
            "meets_limit": e["secondary"]["meets_limit"],
            "fundable": (e["primary"]["status"] == "confirmed" and e["secondary"]["status"] == "confirmed"
                         and e["secondary"]["meets_limit"] is True and not pm.caps.hard_stop
                         and (pm.caps.pair_cap_usd is None or pm.caps.pair_cap_usd >= 1)),
            "rank_value": None if pm.rank_value.value is None else round(pm.rank_value.value, 6),
            "pair_cap_usd": pm.caps.pair_cap_usd,
            "current_limit_id": pm.caps.current_limit.limit_id if pm.caps.current_limit else None,
        }
    return out


def changed(req, **cols):
    return req.model_copy(update=cols)


def build() -> list[dict]:
    store = DataStore.from_settings(load_settings())
    R = store.requests
    fx: list[dict] = []

    def add(fid, base, changes, req, expected, edge, note, facts=None, extra=None):
        assert base in TUNING or base not in SPLIT["held_out"], f"{fid}: {base} is held out"
        row = {"id": fid, "base_case": base, "changes": changes, "edge_cases": edge, "note": note,
               "facts": (facts.model_dump(mode="json", exclude_defaults=True) if facts else {}),
               "expected": {"pairs": expected_pairs(store, req, facts)}}
        if extra:
            row["expected"].update(extra)
        fx.append(row)

    # SYN-01: no outcome report is visible yet.
    base = "case_33"
    req = changed(R[base], as_of=date(2026, 11, 15))
    add("SYN-01", base, {"as_of": "2026-11-15"}, req, None, ["EC-ASOF-04", "EC-SEC-06"],
        "as_of after the delivery (11-06) but before its first outcome report (11-16)")

    # SYN-02: a stated 7-day window over 3-day secondary snapshots.
    base = "case_02"
    facts = RequestFacts(stated_secondary_window_days=7)
    add("SYN-02", base, {"question_appends": "Judge the secondary over a 7-day review window."},
        R[base], None, ["EC-SEC-05"], "every settled snapshot has window_days 3 < 7, so partial_window",
        facts=facts)

    # SYN-03: cost per outcome turned into net value.
    base = "case_32"
    req = changed(R[base], objective="net_value", outcome_value_usd=2.5, incentive_cost_usd=None)
    add("SYN-03", base, {"objective": "net_value", "outcome_value_usd": 2.5}, req, None, ["EC-MET-07"],
        "net value = outcomes x 2.5 - spend",
        extra={"hand_checked": {"ad_102/scope_123": {"net_value": 9.0, "why": "18 x 2.5 - 36"},
                                "ad_101/scope_123": {"net_value": -6.0, "why": "12 x 2.5 - 36; passes the hard rules "
                                                     "but is not funded"}},
               "plan": {"allocations": {"ad_102/scope_123": 40}, "unallocated_usd": 0.0}})

    # SYN-04: an incentive cost on a net-value request.
    base = "case_12"
    req = changed(R[base], incentive_cost_usd=1.0)
    add("SYN-04", base, {"incentive_cost_usd": 1.0}, req, None, ["EC-REQ-04"],
        "incentive subtracted once per outcome")

    # SYN-05: no value per outcome.
    base = "case_12"
    req = changed(R[base], outcome_value_usd=None)
    add("SYN-05", base, {"outcome_value_usd": None}, req, None, ["EC-REQ-01"],
        "no value, no value terms: net value unavailable; nothing funded on value")

    # SYN-06 / SYN-07: test deadline. Two $25 arms, start at as_of, 3 delivery days, 2 settle days.
    base = "case_636"
    as_of = R[base].as_of
    for fid, needed, fits in (("SYN-06", as_of + timedelta(days=4), False), ("SYN-07", as_of + timedelta(days=5), True)):
        est = calc.estimate_test(arms=2, budget_usd=R[base].budget_usd, rollout_total_usd=90.0, per_arm_usd=25.0,
                                 one_time_fees_usd=0.0, min_per_arm_usd=None,
                                 testing_allowance_usd=store.briefs[R[base].campaign_id].testing_allowance_usd,
                                 start_on=as_of, delivery_days=3, settle_days=2, needed_by=needed)
        assert est.fits_deadline is fits
        fx.append({"id": fid, "base_case": base, "edge_cases": ["EC-TEST-04"],
                   "changes": {"result_needed_by": needed.isoformat()},
                   "note": f"ready on {(as_of + timedelta(days=5)).isoformat()} (start + 3 + 2 days)",
                   "test": {"arms": 2, "per_arm_usd": 25.0, "rollout_total_usd": 90.0, "start_on": as_of.isoformat(),
                            "delivery_days": 3, "settle_days": 2, "needed_by": needed.isoformat()},
                   "expected": {"fits_deadline": fits, "estimated_cost_usd": 50.0,
                                "available_for_test_usd": R[base].budget_usd - 90.0}})

    # SYN-08: a next-release limit becomes current (a scored request: no tuning sample has one).
    scored = sorted((r for r in R.values() if r.case_id not in TUNING and r.case_id not in SPLIT["held_out"]),
                    key=lambda r: id_key(r.case_id))
    for r in scored:
        view = AsOfView(store, r)
        ups = [u for u in view.upcoming_limits() if u.max_spend_usd is not None]
        if not ups:
            continue
        up = ups[0]
        if (up.ad_id, up.scope_id) not in pairs_of(view):
            continue
        req = changed(r, as_of=max(up.effective_on, up.reported_on))
        exp = expected_pairs(store, req)
        assert exp[f"{up.ad_id}/{up.scope_id}"]["current_limit_id"] == up.limit_id
        fx.append({"id": "SYN-08", "base_case": r.case_id, "edge_cases": ["EC-LIM-01", "EC-LIM-02"],
                   "changes": {"as_of": req.as_of.isoformat()}, "request_set": "scored",
                   "note": f"{up.limit_id} takes effect {up.effective_on}; at that as_of it is the current limit",
                   "facts": {}, "expected": {"pairs": exp, "release": {"pair": f"{up.ad_id}/{up.scope_id}",
                                                                        "limit_id": up.limit_id}}})
        break

    # SYN-09: a rate exactly at the limit passes.
    base = "case_32"
    req = changed(R[base], secondary_limit_pct=2.0)
    add("SYN-09", base, {"secondary_limit_pct": 2.0}, req, None, ["EC-SEC-04"],
        "ad_102 cancellation rate is exactly 2%; <= 2 meets the limit",
        extra={"hand_checked": {"ad_102/scope_123": {"meets_limit": True, "why": "2.0 <= 2.0"},
                                "ad_101/scope_123": {"meets_limit": False, "why": "3.0 > 2.0"}}})

    # SYN-10: a budget below the best pair's cap: one partial, floored allocation.
    base = "case_32"
    req = changed(R[base], budget_usd=15.5)
    add("SYN-10", base, {"budget_usd": 15.5}, req, None, ["EC-ALLOC-01", "EC-ALLOC-03"],
        "the cheaper ad_102 gets floor(15.5) = 15 of its 40 cap; 0.5 stays unallocated",
        extra={"plan": {"allocations": {"ad_102/scope_123": 15}, "unallocated_usd": 0.5}})

    # SYN-11: max confirmed outcomes ranks by outcomes per dollar, not raw outcomes.
    for base in sorted(TUNING, key=id_key):
        req = changed(R[base], objective="max_confirmed_outcomes")
        exp = expected_pairs(store, req)
        view = AsOfView(store, req)
        ok = [k for k, v in exp.items() if v["fundable"]]
        found = None
        for i, a in enumerate(ok):
            for b in ok[i + 1:]:
                pa = calc.pair_metrics(view, RequestFacts(), a.split("/")[1], a.split("/")[0]).primary
                pb = calc.pair_metrics(view, RequestFacts(), b.split("/")[1], b.split("/")[0]).primary
                if pa.settled_spend != pb.settled_spend and (
                        (pa.settled_outcomes > pb.settled_outcomes) != (exp[a]["rank_value"] > exp[b]["rank_value"])):
                    found = (a, b, pa, pb)
                    break
            if found:
                break
        if found:
            a, b, pa, pb = found
            better = a if exp[a]["rank_value"] > exp[b]["rank_value"] else b
            add("SYN-11", base, {"objective": "max_confirmed_outcomes"}, req, None, ["EC-MET-06"],
                f"{a}: {pa.settled_outcomes} outcomes for ${pa.settled_spend:g}; {b}: {pb.settled_outcomes} for "
                f"${pb.settled_spend:g}. More raw outcomes is not more per dollar.",
                extra={"ranking": {"pairs": [a, b], "first": better}})
            break

    # SYN-12: every eligible pair's result unsettled at an earlier as_of: nothing funded.
    for base in ("case_32", "case_33", "case_01"):
        r = R[base]
        for back in range(1, 15):
            req = changed(r, as_of=r.as_of - timedelta(days=back))
            exp = expected_pairs(store, req)
            if exp and not any(v["fundable"] for v in exp.values()) and any(
                    v["primary_status"] == "confirmed" or v["secondary_status"] == "pending" for v in exp.values()):
                add("SYN-12", base, {"as_of": req.as_of.isoformat()}, req, None, ["EC-ALLOC-02"],
                    "no pair is fundable at this cutoff: empty allocations, the whole budget unallocated",
                    extra={"plan": {"allocations": {}, "unallocated_usd": r.budget_usd}})
                break
        if fx[-1]["id"] == "SYN-12":
            break

    # SYN-13: a quoted block with the projection rule.
    base = "case_32"
    view = AsOfView(store, R[base])
    pm = calc.pair_metrics(view, RequestFacts(), "scope_123", "ad_102")
    proj = calc.project_block(pm.primary, 30.0)
    add("SYN-13", base, {"question_appends": "The retailer sells one complete $30 block; project outcomes as "
                                              "floor(block / historical spend x historical outcomes)."},
        R[base], None, ["EC-REQ-15"], "floor(30 / 36 x 18) = 15, status projected",
        extra={"block": {"pair": "ad_102/scope_123", "block_usd": 30.0, "projected": proj.value,
                         "status": proj.status.value},
               "hand_checked": {"ad_102/scope_123": {"projected": 15.0, "why": "30 / 36 x 18 = 15"}}})
    assert proj.value == 15.0 and proj.status is Status.PROJECTED
    return fx


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fixtures = build()
    ids = [f["id"] for f in fixtures]
    assert ids == [f"SYN-{i:02d}" for i in range(1, 14)], ids
    for f in fixtures:
        (OUT / f"{f['id']}.json").write_text(json.dumps(f, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(fixtures)} fixtures to {OUT}")


if __name__ == "__main__":
    main()
