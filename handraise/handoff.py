"""Handing product signals to the systems Revenue Operations owns.

GTM engineering is upstream of Salesforce, CPQ and routing: this module publishes fields and events, it does not
route or own records.

  Account fields  PQL_Score__c, PQL_Tier__c, PQL_Reasons__c, Product_Users__c, Product_Active_7d__c,
                  Product_Workspaces__c, Last_Product_Intent__c, upserted by the external id Domain__c, only when changed
  Hand-raise      one event per in-product request (contact sales, booked meeting), validated against
                  contracts/handraise.schema.json and posted to the routing webhook RevOps runs

Default is a dry run to data/out/. With SALESFORCE_INSTANCE_URL and SALESFORCE_TOKEN set, account fields go through
the REST sObject Collections upsert; with ROUTING_WEBHOOK_URL set, hand-raises are posted there. Neither live path has
been run against a real org in this repo.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "out"
STATE = ROOT / "data" / "sync_state.json"
FIELDS = ["PQL_Score__c", "PQL_Tier__c", "PQL_Reasons__c", "Product_Users__c", "Product_Active_7d__c", "Product_Workspaces__c", "Last_Product_Intent__c"]


def account_rows(scored: list[dict], features: dict[str, dict]) -> list[dict]:
    out = []
    for s in scored:
        f = features[s["account_id"]]
        out.append({"Domain__c": s["account_id"], "PQL_Score__c": round(s["score"] * 100), "PQL_Tier__c": s["tier"],
                    "PQL_Reasons__c": "; ".join(s["reasons"])[:255], "Product_Users__c": f["users"],
                    "Product_Active_7d__c": f["active_users_7d"], "Product_Workspaces__c": f["workspaces"],
                    "Last_Product_Intent__c": f["last_intent_date"]})
    return out


def diff(rows: list[dict]) -> tuple[list[dict], dict]:
    prev = json.loads(STATE.read_text()) if STATE.exists() else {}
    changed = [r for r in rows if prev.get(r["Domain__c"]) != {k: r[k] for k in FIELDS}]
    return changed, {r["Domain__c"]: {k: r[k] for k in FIELDS} for r in rows}


def push_accounts(rows: list[dict], dry_run: bool = True) -> dict:
    changed, new_state = diff(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "salesforce_account_upsert.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["Domain__c", *FIELDS])
        w.writeheader()
        w.writerows(changed)
    url, token = os.getenv("SALESFORCE_INSTANCE_URL"), os.getenv("SALESFORCE_TOKEN")
    if dry_run or not (url and token):
        return {"mode": "dry run", "changed": len(changed), "unchanged": len(rows) - len(changed), "file": "data/out/salesforce_account_upsert.csv"}
    import httpx
    for i in range(0, len(changed), 200):
        body = {"allOrNone": False, "records": [{"attributes": {"type": "Account"}, **r} for r in changed[i:i + 200]]}
        httpx.patch(f"{url}/services/data/v62.0/composite/sobjects/Account/Domain__c", json=body,
                    headers={"Authorization": f"Bearer {token}"}, timeout=60).raise_for_status()
    STATE.write_text(json.dumps(new_state))
    return {"mode": "salesforce", "changed": len(changed), "unchanged": len(rows) - len(changed)}


def validate_handraise(ev: dict) -> list[str]:
    schema = json.loads((ROOT / "contracts" / "handraise.schema.json").read_text())
    errs = [f"missing {k}" for k in schema["required"] if k not in ev]
    for k, spec in schema["properties"].items():
        if k in ev and "enum" in spec and ev[k] not in spec["enum"]:
            errs.append(f"{k} must be one of {spec['enum']}")
        if k in ev and spec.get("type") == "integer" and not (isinstance(ev[k], int) and not isinstance(ev[k], bool)):
            errs.append(f"{k} must be an integer")
        if k in ev and isinstance(ev[k], (int, float)):
            if "minimum" in spec and ev[k] < spec["minimum"]:
                errs.append(f"{k} below {spec['minimum']}")
            if "maximum" in spec and ev[k] > spec["maximum"]:
                errs.append(f"{k} above {spec['maximum']}")
    return errs


def post_handraises(events: list[dict]) -> dict:
    good = [e for e in events if not validate_handraise(e)]
    bad = len(events) - len(good)
    url = os.getenv("ROUTING_WEBHOOK_URL")
    if url:
        import httpx
        for e in good:
            httpx.post(url, json=e, timeout=10).raise_for_status()
        return {"mode": "webhook", "sent": len(good), "rejected": bad}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "handraise_events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in good))
    return {"mode": "dry run", "sent": len(good), "rejected": bad, "file": "data/out/handraise_events.jsonl"}
