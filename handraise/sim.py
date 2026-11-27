"""A simulated self-serve AI product, "Quarry", with the mess a growth team inherits.

People sign up on their own, some with work email and many with personal email. They create workspaces, invite
colleagues (and contractors on gmail), hit query limits, look at pricing, poke at SSO and admin settings, create API
keys. A hidden propensity per company decides which accounts turn into enterprise opportunities in the last 30 days;
nothing downstream reads it except the evaluations.

Days 1-60 are the observation window for features. Days 61-90 are the outcome window, and the window in which the
sales-assist experiment runs (assigned by account, so a company sees one variant).

Every company is fictional and every domain uses the reserved .example TLD.
"""

from __future__ import annotations

import json
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw"
TRUTH = ROOT / "data" / "truth"

A = ["Acme", "Beacon", "Cobalt", "Delta", "Ember", "Fathom", "Granite", "Harbor", "Iris", "Juniper", "Kestrel", "Lumen", "Monarch",
     "Nimbus", "Onyx", "Polaris", "Quill", "Redwood", "Sierra", "Tidal", "Umber", "Vertex", "Willow", "Yarrow", "Zephyr", "Aspen",
     "Birch", "Cedar", "Drift", "Echo", "Flint", "Grove", "Halo", "Indigo", "Jade", "Keel", "Lark", "Mesa", "North", "Opal"]
B = ["Analytics", "Health", "Logistics", "Labs", "Robotics", "Systems", "Capital", "Energy", "Learning", "Partners", "Media",
     "Security", "Cloud", "Foods", "Mobility", "Software", "Data", "Legal", "Studio", "Networks", "Bio", "Research"]
INDUSTRY = {"Financial services": 1.25, "Software": 1.1, "Consulting": 1.15, "Legal": 1.2, "Healthcare": 0.9, "Media": 0.8,
            "Education": 0.6, "Manufacturing": 0.75, "Retail": 0.7}
FREE = ["gmail.com", "outlook.com", "yahoo.com", "icloud.com", "proton.me", "hotmail.com"]
VARIANTS = ["control", "limit_prompt", "contextual_assist"]
START = date(2026, 8, 28)  # day 1; day 90 is 2026-11-25


def day(d: int) -> date:
    return START + timedelta(days=d - 1)


def build(n_companies: int = 1800, seed: int = 7) -> dict:
    rng = random.Random(seed)
    OUT.mkdir(parents=True, exist_ok=True)
    TRUTH.mkdir(parents=True, exist_ok=True)

    # ---- companies ----
    companies, names = [], set()
    for i in range(n_companies):
        while (nm := f"{rng.choice(A)} {rng.choice(B)}") in names:
            nm = f"{rng.choice(A)} {rng.choice(A)} {rng.choice(B)}"
            if nm not in names:
                break
        names.add(nm)
        emp = max(5, int(rng.lognormvariate(5.2, 1.5)))
        ind = rng.choice(list(INDUSTRY))
        dom = nm.lower().replace(" ", "") + ".example"
        # latent enterprise propensity: size, industry, plus things no feature sees directly (budget, a champion)
        z = 0.55 * math.log10(emp) + 0.8 * (INDUSTRY[ind] - 1) + rng.gauss(0, 0.6) - 2.2
        companies.append({"company_id": f"C{i:04d}", "name": nm, "domain": dom, "employees": emp, "industry": ind,
                          "propensity": z, "alias_domains": [], "subdomains": []})
    taken = {c["domain"] for c in companies}
    for c in rng.sample(companies, 140):          # second domains after an acquisition or rebrand
        for suffix in ("hq", "group", "inc", "global", "co"):
            alias = c["name"].lower().split()[0] + c["name"].lower().split()[-1][:3] + suffix + ".example"
            if alias not in taken:
                taken.add(alias)
                c["alias_domains"].append(alias)
                break
    for c in rng.sample(companies, 120):          # regional or team subdomains
        c["subdomains"].append(rng.choice(["eu", "us", "uk", "research", "corp"]) + "." + c["domain"])

    # ---- users and workspaces ----
    users, workspaces, members = [], [], []
    uid = 0

    def new_user(company, kind):
        nonlocal uid
        uid += 1
        if kind == "work":
            d = rng.choices([company["domain"]] + company["alias_domains"] + company["subdomains"],
                            [6] + [1] * len(company["alias_domains"]) + [1] * len(company["subdomains"]))[0]
        else:
            d = rng.choice(FREE)
        u = {"user_id": f"U{uid:05d}", "email_domain": d, "company_id": company["company_id"] if company else None,
             "signup_day": rng.randint(1, 85), "role_hint": rng.choice(["", "", "", "eng", "ops", "legal", "research", "finance", "exec"])}
        users.append(u)
        return u

    for c in companies:
        # how many people find the product on their own grows with size and propensity
        lam = min(40, 0.6 + c["employees"] ** 0.42 * math.exp(0.35 * c["propensity"]))
        n = max(1, int(rng.expovariate(1 / lam)))
        us = [new_user(c, "work" if rng.random() < 0.72 else "personal") for _ in range(n)]
        # teams: a few people make a workspace and invite others
        rng.shuffle(us)
        while us:
            size = min(len(us), max(1, int(rng.expovariate(1 / 3.5))))
            team, us = us[:size], us[size:]
            ws = {"workspace_id": f"W{len(workspaces):05d}", "owner": team[0]["user_id"], "plan": "free",
                  "created_day": min(t["signup_day"] for t in team), "name": rng.choice([c["name"], c["name"] + " team", "Research", "My workspace", "Legal ops", "Q4 diligence"])}
            workspaces.append(ws)
            for t in team:
                members.append({"workspace_id": ws["workspace_id"], "user_id": t["user_id"], "joined_day": max(t["signup_day"], ws["created_day"])})
    # individuals with no company we can know about
    for _ in range(6000):
        uid += 1
        u = {"user_id": f"U{uid:05d}", "email_domain": rng.choice(FREE), "company_id": None, "signup_day": rng.randint(1, 85), "role_hint": ""}
        users.append(u)
        ws = {"workspace_id": f"W{len(workspaces):05d}", "owner": u["user_id"], "plan": "free", "created_day": u["signup_day"], "name": "My workspace"}
        workspaces.append(ws)
        members.append({"workspace_id": ws["workspace_id"], "user_id": u["user_id"], "joined_day": u["signup_day"]})

    comp = {c["company_id"]: c for c in companies}
    user = {u["user_id"]: u for u in users}

    # ---- events, days 1-90 ----
    events = []
    E = events.append

    def emit(d, u, ws, ev, **props):
        t = datetime.combine(day(d), datetime.min.time()) + timedelta(minutes=rng.randint(7 * 60, 22 * 60))
        E({"ts": t.isoformat(timespec="minutes"), "user_id": u, "workspace_id": ws, "event": ev, **({"props": props} if props else {})})

    ws_members: dict[str, list[str]] = {}
    for m in members:
        ws_members.setdefault(m["workspace_id"], []).append(m["user_id"])
    for ws in workspaces:
        mem = ws_members[ws["workspace_id"]]
        cid = user[ws["owner"]]["company_id"]
        z = comp[cid]["propensity"] if cid else -2.5
        intensity = 0.25 + 0.5 / (1 + math.exp(-z)) + 0.04 * len(mem)
        for d in range(ws["created_day"], 91):
            if d == ws["created_day"]:
                emit(d, ws["owner"], ws["workspace_id"], "workspace_created")
            for u in mem:
                us = user[u]
                if d < us["signup_day"]:
                    continue
                if d == us["signup_day"]:
                    emit(d, u, ws["workspace_id"], "signed_up", email_domain=us["email_domain"])
                if rng.random() > intensity * (0.9 if us["role_hint"] else 0.7):
                    continue
                q = min(25, max(1, int(rng.expovariate(1 / (3 + 4 * intensity)))))
                emit(d, u, ws["workspace_id"], "queries_run", n=q)  # one row per user-day keeps the demo stream small
                if rng.random() < 0.15 + 0.2 * intensity:
                    emit(d, u, ws["workspace_id"], "computer_task_run")
                if rng.random() < 0.04 * intensity:
                    emit(d, u, ws["workspace_id"], "file_uploaded")
                if q >= 12:
                    emit(d, u, ws["workspace_id"], "hit_query_limit")
                if rng.random() < 0.03 + 0.04 * (z > -1):
                    emit(d, u, ws["workspace_id"], "shared_thread")
                if rng.random() < 0.015 * len(mem):
                    emit(d, u, ws["workspace_id"], "invite_sent")
                # intent: only companies leaning enterprise go looking for SSO, admin and security pages
                if rng.random() < 0.012 * math.exp(1.2 * z):
                    emit(d, u, ws["workspace_id"], rng.choice(["viewed_pricing", "viewed_pricing", "viewed_sso_settings", "viewed_admin_console", "viewed_security_page"]))
                if rng.random() < 0.004 * math.exp(0.6 * z):
                    emit(d, u, ws["workspace_id"], "api_key_created")
            if ws["plan"] == "free" and len(mem) >= 2 and rng.random() < 0.004 * (1 + intensity):
                ws["plan"] = "team"
                emit(d, ws["owner"], ws["workspace_id"], "upgraded", plan="team", seats=len(mem))

    # ---- the experiment, days 61-90, assigned by company ----
    # eligible: companies with at least one active work-email user by day 60 (what the targeting rule can see)
    eligible = sorted({u["company_id"] for u in users if u["company_id"] and u["signup_day"] <= 60 and u["email_domain"] not in FREE})
    assign = {cid: VARIANTS[int(rng.random() * 3)] for cid in eligible}
    # effects (the truth the analysis should recover): the limit prompt drives clicks but mostly not real pipeline;
    # the contextual assist shows up on SSO/admin/security pages with a booking link and moves meetings and pipeline
    # what each surface does, once a company has seen it (the truth the readout should recover):
    #   limit_prompt: shown on hitting the query limit; lots of clicks from people who just want more queries,
    #                 few of whom book, and those meetings rarely qualify; nudges some teams off self-serve upgrades
    #   contextual_assist: shown on SSO, admin and security pages; fewer clicks, but from people evaluating a rollout
    EFFECT = {"control": {"click": 0.0, "book": 0.0, "qualify": 1.0, "selfserve": 1.0},
              "limit_prompt": {"click": 0.25, "book": 0.10, "qualify": 0.45, "selfserve": 0.85},
              "contextual_assist": {"click": 0.35, "book": 0.55, "qualify": 1.25, "selfserve": 1.0}}
    trig: dict[str, set] = {}
    u2c = {u["user_id"]: u["company_id"] for u in users}
    for e in events:
        if e["ts"] >= str(day(61)) and u2c.get(e["user_id"]):
            if e["event"] == "hit_query_limit":
                trig.setdefault(u2c[e["user_id"]], set()).add("limit_prompt")
            elif e["event"] in ("viewed_sso_settings", "viewed_admin_console", "viewed_security_page"):
                trig.setdefault(u2c[e["user_id"]], set()).add("contextual_assist")
    first_user: dict[str, dict] = {}
    for u in users:
        if u["company_id"] and u["company_id"] not in first_user:
            first_user[u["company_id"]] = u
    first_ws_of = {m["user_id"]: m["workspace_id"] for m in reversed(members)}
    outcomes = []
    for c in companies:
        base_meet = 1 / (1 + math.exp(-(2.0 * c["propensity"] + 0.6)))
        v = assign.get(c["company_id"])
        eff = EFFECT[v] if v else EFFECT["control"]
        exposed = v in ("limit_prompt", "contextual_assist") and v in trig.get(c["company_id"], set())
        clicked = exposed and rng.random() < eff["click"] * (0.6 + base_meet)
        in_product = clicked and rng.random() < eff["book"] * (0.5 + base_meet)
        outbound = rng.random() < base_meet * 0.40          # sales finds them anyway, in every arm
        meeting = in_product or outbound
        q = (0.35 + 0.5 * base_meet) * (eff["qualify"] if in_product else 1.0)
        opp = meeting and rng.random() < min(0.95, q)
        selfserve = rng.random() < 0.08 * eff["selfserve"] * (1 + base_meet)
        o = {"company_id": c["company_id"], "variant": v, "exposed": exposed, "surface_clicked": clicked, "meeting_booked": meeting,
             "meeting_source": "in_product" if in_product else "sales_outbound" if outbound else None,
             "qualified_opp": opp, "self_serve_upgrade": selfserve}
        first = first_user.get(c["company_id"])
        first_ws = first_ws_of.get(first["user_id"]) if first else None
        if clicked and first:
            emit(rng.randint(61, 90), first["user_id"], first_ws, "sales_surface_clicked", variant=v)
        if meeting and first:
            o["meeting_day"] = rng.randint(61, 90)
            emit(o["meeting_day"], first["user_id"], first_ws, "meeting_booked", variant=v or "none", source=o["meeting_source"])
        if opp:
            o["opp_amount_usd"] = int(min(900_000, 12_000 + c["employees"] * rng.uniform(20, 90))) // 1000 * 1000
        outcomes.append(o)

    events.sort(key=lambda e: e["ts"])
    # write the raw tables the way they'd land: product DB exports and an event stream
    (OUT / "users.json").write_text(json.dumps([{k: u[k] for k in ("user_id", "email_domain", "signup_day")} for u in users]))
    (OUT / "workspaces.json").write_text(json.dumps(workspaces))
    (OUT / "memberships.json").write_text(json.dumps(members))
    import gzip
    (OUT / "events.jsonl").unlink(missing_ok=True)
    with gzip.open(OUT / "events.jsonl.gz", "wt") as fh:
        for e in events:
            fh.write(json.dumps(e) + "\n")
    (OUT / "assignments.json").write_text(json.dumps([{"company_domain": comp[c]["domain"], "variant": v} for c, v in assign.items()]))
    # CRM side: opportunities and meetings as Salesforce would hold them (by company domain)
    (OUT / "crm_outcomes.json").write_text(json.dumps([{"company_domain": comp[o["company_id"]]["domain"], **{k: v for k, v in o.items() if k not in ("company_id", "variant")}} for o in outcomes]))
    (OUT / "firmographics.json").write_text(json.dumps([{"domain": c["domain"], "name": c["name"], "employees": c["employees"], "industry": c["industry"]} for c in companies]))
    # truth for evaluation only
    (TRUTH / "user_company.json").write_text(json.dumps({u["user_id"]: u["company_id"] for u in users}))
    (TRUTH / "companies.json").write_text(json.dumps(companies))
    (TRUTH / "effects.json").write_text(json.dumps(EFFECT))
    return {"companies": len(companies), "users": len(users), "workspaces": len(workspaces), "events": len(events),
            "eligible_for_experiment": len(eligible), "meetings": sum(o["meeting_booked"] for o in outcomes),
            "qualified_opps": sum(o["qualified_opp"] for o in outcomes)}


if __name__ == "__main__":
    print(build())
