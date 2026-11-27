"""Runs Handraise end to end and writes what the app's internal pages read (data/out/app_data.json).

  simulate -> warehouse models -> user/workspace to account resolution -> PQL model (cross-validated) -> experiment
  readout -> Salesforce field sync (dry run) and hand-raise events -> AE briefs for hot accounts
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone

import duckdb

from . import brief, experiment, handoff, pql, sim, warehouse
from .sim import START, day

ROOT = warehouse.ROOT


def run(fresh: bool = False) -> dict:
    steps = []

    def step(name, fn):
        t = time.perf_counter()
        out = fn()
        steps.append({"step": name, "seconds": round(time.perf_counter() - t, 2)})
        print(f"  {name:<28} {steps[-1]['seconds']:>6.2f}s", flush=True)
        return out

    if fresh or not (ROOT / "data" / "raw" / "events.jsonl.gz").exists():
        step("simulate the product", sim.build)
    (ROOT / "data" / "warehouse.duckdb").unlink(missing_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"))
    wh = step("warehouse models", lambda: warehouse.build(con))
    model = step("PQL model", lambda: pql.train(con))
    exp = step("experiment readout", lambda: experiment.readout(con))

    feats = {r[0]: dict(zip([c[0] for c in con.description], r)) for r in con.execute("select * from fct_account_features").fetchall()}
    for f in feats.values():
        f["last_intent_date"] = str(day(f["last_intent_day"])) if f.get("last_intent_day") else None
    sync = step("Salesforce field sync", lambda: handoff.push_accounts(handoff.account_rows(model["scored"], feats)))

    tiers = {s["account_id"]: s for s in model["scored"]}
    raised = con.execute("""
        select e.ts, e.variant, d.domain, e.user_id from stg_events e
        join user_account ua using (user_id) join account_domains d on d.account_id = ua.account_id and d.domain = ua.account_id
        where e.event = 'meeting_booked' and e.source = 'in_product' order by e.ts""").fetchall()
    events = [{"event_id": f"hr_{i:05d}", "occurred_at": ts.isoformat() + "Z", "kind": "meeting_booked", "account_domain": dom,
               "surface": v, "variant": v, "pql_score": round(tiers[dom]["score"] * 100) if dom in tiers else 0,
               "pql_tier": tiers[dom]["tier"] if dom in tiers else "cold", "reasons": tiers.get(dom, {}).get("reasons", [])}
              for i, (ts, v, dom, _) in enumerate(raised)]
    hr = step("hand-raise events", lambda: handoff.post_handraises(events))

    hot = sorted((s for s in model["scored"] if s["tier"] == "hot"), key=lambda s: -s["score"])
    briefs = step("AE briefs", lambda: [{**brief.write(brief.facts(s, feats[s["account_id"]])), "account_id": s["account_id"]} for s in hot[:40]])

    report = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "window": {"start": str(START), "cutoff_day": warehouse.CUTOFF,
              "cutoff_date": str(day(warehouse.CUTOFF)), "end_date": str(day(90))},
              "steps": steps, "warehouse": wh, "volume": con.execute("""select (select count(*) from stg_users), (select count(*) from stg_workspaces),
                  (select count(*) from stg_events), (select count(*) from fct_account_features)""").fetchone(),
              "model": {k: v for k, v in model.items() if k != "scored"}, "experiment": exp, "sync": sync, "handraises": hr}
    app = {"report": report, "accounts": sorted(model["scored"], key=lambda s: -s["score"]), "briefs": briefs, "handraise_events": events[:200]}
    (ROOT / "data" / "out").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "out" / "app_data.json").write_text(json.dumps(app, default=str))
    (ROOT / "data" / "out" / "report.json").write_text(json.dumps(report, indent=1, default=str))
    con.close()
    return report


def main():
    ap = argparse.ArgumentParser(prog="handraise")
    ap.add_argument("command", choices=["demo", "run"])
    a = ap.parse_args()
    r = run(fresh=a.command == "demo")
    v = r["model"]["validation"]
    print(json.dumps({"resolution": r["warehouse"]["resolution_eval"], "auc": {k: x["auc"]["mean"] for k, x in v.items()},
                      "experiment": r["experiment"]["decisions"], "sync": r["sync"], "handraises": r["handraises"]}, indent=1))


if __name__ == "__main__":
    main()
