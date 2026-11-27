"""Unit tests on small hand-built inputs, plus checks on the last full run (data/warehouse.duckdb) when it exists."""

import json
from pathlib import Path

import duckdb
import pytest

from handraise import brief, experiment, handoff, resolve

ROOT = Path(__file__).resolve().parents[1]
WH = ROOT / "data" / "warehouse.duckdb"


def tiny():
    con = duckdb.connect()
    con.execute("create table int_user_domain (user_id varchar, registrable varchar, is_free_mail boolean)")
    con.execute("create table stg_memberships (workspace_id varchar, user_id varchar)")
    users = [("u1", "acme.example", False), ("u2", "acme.example", False), ("u3", "acmehq.example", False),
             ("u4", "gmail.com", True), ("u5", "other.example", False), ("u6", "gmail.com", True), ("u7", "zeta.example", False)]
    con.executemany("insert into int_user_domain values (?, ?, ?)", users)
    con.executemany("insert into stg_memberships values (?, ?)", [
        ("w1", "u1"), ("w1", "u3"), ("w1", "u4"),          # acme + acmehq share one workspace and a name stem -> one company
        ("w2", "u2"), ("w2", "u4"),                        # the gmail user u4 sits only with acme people -> joins acme
        ("w3", "u5"), ("w3", "u7"),                        # other + zeta share one workspace, no common stem -> stay apart
        ("w4", "u6"), ("w4", "u1"), ("w4", "u5")])         # u6 split evenly between two companies -> stays an individual
    return con


def test_resolution_links_domains_and_places_personal_email():
    con = tiny()
    out = resolve.resolve(con)
    acct = dict(con.execute("select user_id, account_id from user_account").fetchall())
    assert acct["u3"] == acct["u1"] == "acme.example"       # the account key is the domain with the most users
    assert acct["u4"] == "acme.example"
    assert acct["u5"] != acct["u7"]
    assert "u6" not in acct
    assert out["personal_email_users_joined"] == 1


def test_stem_link_needs_four_shared_letters():
    con = tiny()
    con.execute("update int_user_domain set registrable = 'acx.example' where user_id = 'u3'")
    resolve.resolve(con)
    acct = dict(con.execute("select user_id, account_id from user_account").fetchall())
    assert acct["u3"] != acct["u1"]


def test_wilson_and_holm():
    lo, hi = experiment.wilson(10, 100)
    assert lo < 0.10 < hi and 0.04 < lo and hi < 0.18
    assert experiment.wilson(0, 0) == (0.0, 0.0)
    adj = experiment.holm({"a": 0.01, "b": 0.04})
    assert adj == {"a": 0.02, "b": 0.04}
    assert experiment.holm({"a": 0.03, "b": 0.02})["a"] >= experiment.holm({"a": 0.03, "b": 0.02})["b"]


def test_two_prop_is_symmetric_and_flat_for_equal_rates():
    assert experiment.two_prop(10, 100, 10, 100) == pytest.approx(1.0)
    assert experiment.two_prop(20, 100, 10, 100) == pytest.approx(experiment.two_prop(10, 100, 20, 100))


FACTS = {"account": "Acme", "domain": "acme.example", "industry": "Legal", "employees": 900, "users": 40, "work_email_users": 30,
         "active_users_7d": 22, "workspaces": 6, "queries_last_14d": 1200, "computer_tasks": 15, "enterprise_page_views": 4,
         "pricing_views": 2, "api_keys": 0, "limit_hits": 3, "paid_team_plan": False, "pql_score": 61,
         "reasons": ["4 visits to SSO, admin or security pages", "about 900 employees"]}


def test_template_brief_is_grounded():
    b = brief.template(FACTS)
    assert brief.grounded(b, FACTS)
    assert not any("API key" in w for w in b["why_now"])       # no "created 0 API keys"
    assert b["opener"].startswith("Ask who owns the security review")


def test_grounding_rejects_an_invented_number():
    b = brief.template(FACTS)
    b["who"] += " They plan to buy 500 seats."
    assert not brief.grounded(b, FACTS)


EVENT = {"event_id": "hr_1", "occurred_at": "2026-11-27T10:00:00Z", "kind": "meeting_booked", "account_domain": "acme.example",
         "surface": "contextual_assist", "variant": "contextual_assist", "pql_score": 61, "pql_tier": "hot"}


def test_handraise_contract():
    assert handoff.validate_handraise(EVENT) == []
    assert "missing pql_tier" in handoff.validate_handraise({k: v for k, v in EVENT.items() if k != "pql_tier"})
    assert handoff.validate_handraise({**EVENT, "surface": "popup"})
    assert "pql_score above 100" in handoff.validate_handraise({**EVENT, "pql_score": 140})
    assert "pql_score must be an integer" in handoff.validate_handraise({**EVENT, "pql_score": 61.5})


def test_sync_sends_only_changed_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(handoff, "STATE", tmp_path / "state.json")
    row = {"Domain__c": "acme.example", **{k: 1 for k in handoff.FIELDS}}
    changed, state = handoff.diff([row])
    assert len(changed) == 1
    (tmp_path / "state.json").write_text(json.dumps(state))
    assert handoff.diff([row])[0] == []
    assert len(handoff.diff([{**row, "PQL_Tier__c": "hot"}])[0]) == 1


full = pytest.mark.skipif(not WH.exists(), reason="run `python -m handraise.pipeline demo` first")


@full
def test_full_run_resolution_is_clean():
    con = duckdb.connect(str(WH), read_only=True)
    ev = resolve.evaluate(con, ROOT / "data" / "truth")
    assert ev["precision"] >= 0.99 and ev["recall"] >= 0.9
    assert ev["accounts_mixing_companies"] == 0


@full
def test_full_run_experiment_checks():
    con = duckdb.connect(str(WH), read_only=True)
    r = experiment.readout(con)
    assert r["srm_ok"]
    assert r["decisions"]["contextual_assist"].startswith("ship")
    assert r["decisions"]["limit_prompt"].startswith("hold")    # lift that mostly didn't come through the prompt
    funnel = [s["n"] for s in r["funnel"]["contextual_assist"][:4]]
    assert funnel == sorted(funnel, reverse=True)


@full
def test_reasons_only_cite_present_signals():
    app = json.loads((ROOT / "data" / "out" / "app_data.json").read_text())
    for a in app["accounts"]:
        for reason in a["reasons"]:
            assert not reason.startswith(("0 ", "created 0", "hit the query limit 0"))
            assert " 1 visits" not in reason and "1 API keys" not in reason
