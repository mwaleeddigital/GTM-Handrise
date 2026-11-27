"""The AE's brief when an account raises its hand: who uses the product, what for, and why now, from product facts.

Claude writes it (forced tool call) when ANTHROPIC_API_KEY is set; a template writes it otherwise. Either way every
number in the brief must come from the facts, or the template is used.
"""

from __future__ import annotations

import json
import os
import re


def facts(s: dict, f: dict) -> dict:
    return {"account": s["name"] or s["account_id"], "domain": s["account_id"], "industry": s["industry"], "employees": int(s["employees"]),
            "users": f["users"], "work_email_users": f["work_email_users"], "active_users_7d": f["active_users_7d"],
            "workspaces": f["workspaces"], "queries_last_14d": f["queries_last_14d"], "computer_tasks": f["computer_tasks"],
            "enterprise_page_views": f["enterprise_page_views"], "pricing_views": f["pricing_views"], "api_keys": f["api_keys"],
            "limit_hits": f["limit_hits"], "paid_team_plan": bool(f["upgrades"]), "pql_score": round(s["score"] * 100), "reasons": s["reasons"]}


def template(x: dict) -> dict:
    why = []
    if x["enterprise_page_views"]:
        why.append(f"{x['enterprise_page_views']} visits to SSO, admin or security pages: someone is checking whether it can be rolled out")
    if x["limit_hits"]:
        why.append(f"hit the query limit {x['limit_hits']} times")
    if x["api_keys"]:
        why.append(f"created {x['api_keys']} API keys, so engineering is building on it")
    return {"headline": f"{x['account']}: {x['active_users_7d']} active this week, PQL score {x['pql_score']}",
            "who": f"{x['users']} people across {x['workspaces']} workspaces, {x['work_email_users']} on work email; {x['employees']:,} employees, {x['industry']}.",
            "what": f"{x['queries_last_14d']:,} queries in the last two weeks and {x['computer_tasks']} agent tasks" + ("; already on a paid team plan." if x["paid_team_plan"] else "."),
            "why_now": why or x["reasons"],
            "opener": ("Ask who owns the security review, and offer the SSO and admin walkthrough." if x["enterprise_page_views"]
                       else "Ask what they hit the limit doing, and show the Enterprise usage terms." if x["limit_hits"]
                       else "Ask which team uses it most and what they would need to roll it out wider."),
            "writer": "template"}


NUM = re.compile(r"\d[\d,]*")


def grounded(b: dict, x: dict) -> bool:
    allowed = {str(v).replace(",", "") for v in x.values() if isinstance(v, (int, float))} | {"7", "14", "2"}
    allowed |= {n.replace(",", "") for r in x["reasons"] for n in NUM.findall(r)}
    text = json.dumps({k: v for k, v in b.items() if k != "writer"})
    return all(n.replace(",", "") in allowed for n in NUM.findall(text))


def write(x: dict) -> dict:
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model=os.getenv("HR_MODEL", "claude-sonnet-5-5"), max_tokens=600,
            tools=[{"name": "brief", "description": "An AE's brief on a product-qualified account.", "input_schema": {"type": "object",
                    "required": ["headline", "who", "what", "why_now", "opener"], "properties": {
                        "headline": {"type": "string"}, "who": {"type": "string"}, "what": {"type": "string"},
                        "why_now": {"type": "array", "items": {"type": "string"}, "maxItems": 3}, "opener": {"type": "string"}}}}],
            tool_choice={"type": "tool", "name": "brief"},
            messages=[{"role": "user", "content": "Write the brief from these product facts only; use no number not in them.\n" + json.dumps(x)}])
        b = {**next(c for c in r.content if c.type == "tool_use").input, "writer": "claude"}
        if grounded(b, x):
            return b
    return template(x)
