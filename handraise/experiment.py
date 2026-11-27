"""Readout of the sales-assist experiment, run days 61-90 and assigned by company (so a company sees one variant).

  control            pricing page only, as today
  limit_prompt       "Talk to sales" when someone hits the query limit
  contextual_assist  on SSO, admin and security pages: what Enterprise adds there, and a booking link

The decision metric is qualified opportunities per company, not clicks. A significant lift also has to show up in the
surface's own funnel: if most of the extra opportunities arrived some other way, the result is held for a re-run. Self-serve upgrades are a guardrail: a
variant that pulls teams away from buying on their own has to earn it in pipeline. Checks before reading results:
sample ratio (did assignment come out even?) and exposure (did people actually see the surface?).

Each effect is reported raw and adjusted for what the company looked like before the experiment (CUPED-style
regression adjustment on day 1-60 covariates, with robust standard errors). With a few hundred companies per arm, luck
in who sales happened to reach can move raw differences; the adjustment removes the part that pre-period behaviour
explains. Decisions use the adjusted numbers.
"""

from __future__ import annotations

import math

import duckdb
import numpy as np
from scipy import stats

VARIANTS = ["control", "limit_prompt", "contextual_assist"]
METRICS = [("surface_clicked", "Clicked the surface"), ("meeting_booked", "Meeting booked"),
           ("qualified_opp", "Qualified opportunity"), ("self_serve_upgrade", "Self-serve upgrade (guardrail)")]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(c - h, 4), round(c + h, 4)


def two_prop(k1, n1, k0, n0) -> float:
    p = (k1 + k0) / (n1 + n0)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0)) if 0 < p < 1 else 0
    return 1.0 if se == 0 else float(2 * (1 - stats.norm.cdf(abs((k1 / n1 - k0 / n0) / se))))


def holm(ps: dict[str, float]) -> dict[str, float]:
    order = sorted(ps, key=ps.get)
    out, prev = {}, 0.0
    for i, k in enumerate(order):
        prev = max(prev, min(1.0, ps[k] * (len(order) - i)))
        out[k] = prev
    return out


def readout(con: duckdb.DuckDBPyConnection) -> dict:
    rows = con.execute("""
        select a.variant, o.surface_clicked, o.meeting_booked, o.qualified_opp, o.self_serve_upgrade, coalesce(o.opp_amount_usd, 0)
        from stg_assignments a join stg_crm_outcomes o using (company_domain)""").fetchall()
    by = {v: [r for r in rows if r[0] == v] for v in VARIANTS}
    n = {v: len(by[v]) for v in VARIANTS}
    srm_p = float(stats.chisquare([n[v] for v in VARIANTS]).pvalue)
    # exposure: companies in a variant whose people reached the trigger at least once in the window
    exposure = dict(con.execute("""
        with trig as (
          select d.domain as company_domain,
                 bool_or(e.event = 'hit_query_limit') as hit_limit,
                 bool_or(e.event in ('viewed_sso_settings', 'viewed_admin_console', 'viewed_security_page')) as saw_enterprise_page
          from stg_events e join user_account ua using (user_id) join account_domains d on d.account_id = ua.account_id
          where e.day between 61 and 90 group by 1)
        select a.variant, avg(case when a.variant = 'limit_prompt' then coalesce(hit_limit, false)::int
                                   when a.variant = 'contextual_assist' then coalesce(saw_enterprise_page, false)::int end)
        from stg_assignments a left join trig using (company_domain) group by 1""").fetchall())
    table = []
    for i, (m, label) in enumerate(METRICS, start=1):
        base_k = sum(1 for r in by["control"] if r[i])
        row = {"metric": m, "label": label, "variants": {}}
        ps = {}
        for v in VARIANTS:
            k = sum(1 for r in by[v] if r[i])
            row["variants"][v] = {"k": k, "n": n[v], "rate": round(k / n[v], 4), "ci": wilson(k, n[v])}
            if v != "control":
                ps[v] = two_prop(k, n[v], base_k, n["control"])
                row["variants"][v]["lift_vs_control"] = round(k / n[v] - base_k / n["control"], 4)
        for v, p in holm(ps).items():
            row["variants"][v]["p_holm"] = round(p, 4)
        table.append(row)
    adjusted = adjust(con)
    for row in table:
        for v in VARIANTS[1:]:
            row["variants"][v]["adjusted"] = adjusted[row["metric"]][v]
    pipeline = {v: sum(r[5] for r in by[v] if r[3]) for v in VARIANTS}
    get = {r["metric"]: r["variants"] for r in table}
    # mechanism check: how much of the extra pipeline actually came through the surface itself?
    via = dict(con.execute("""
        select a.variant, count(*) filter (where o.qualified_opp and o.meeting_source = 'in_product')
        from stg_assignments a join stg_crm_outcomes o using (company_domain) group by 1""").fetchall())
    mechanism = {}
    for v in VARIANTS[1:]:
        extra = get["qualified_opp"][v]["adjusted"]["effect"] * n[v]
        mechanism[v] = {"extra_opps_vs_control": round(extra, 1), "opps_through_the_surface": via.get(v, 0),
                        "share_through_surface": round(via.get(v, 0) / extra, 2) if extra > 0 else None}
    decisions = {}
    for v in VARIANTS[1:]:
        opp, guard, click = get["qualified_opp"][v], get["self_serve_upgrade"][v], get["surface_clicked"][v]
        oa, ga, mech = opp["adjusted"], guard["adjusted"], mechanism[v]
        if oa["p_holm"] < 0.05 and oa["effect"] > 0 and (mech["share_through_surface"] or 0) < 0.5:
            decisions[v] = (f"hold: the lift is mostly outside the surface ({mech['opps_through_the_surface']} of about "
                            f"{mech['extra_opps_vs_control']:.0f} extra opportunities came through it); re-run before shipping")
        elif oa["p_holm"] < 0.05 and oa["effect"] > 0 and not (ga["effect"] < 0 and ga["p_holm"] < 0.05):
            decisions[v] = "ship: more qualified opportunities, through the surface itself, guardrail holds"
        elif click["rate"] > 0.05 and oa["p_holm"] >= 0.05:
            decisions[v] = "do not ship: clicks without a measurable change in qualified opportunities"
        else:
            decisions[v] = "inconclusive: keep running or redesign"
    # the in-product funnel: surface reached -> clicked -> meeting booked from the product -> qualified opportunity
    in_product = dict(con.execute("""
        select variant, count(distinct workspace_id) from stg_events
        where event = 'meeting_booked' and source = 'in_product' group by 1""").fetchall())
    funnel = {}
    for i, v in enumerate(VARIANTS[1:]):
        reached = round(exposure.get(v, 0) * n[v])
        clicked = get["surface_clicked"][v]["k"]
        booked = in_product.get(v, 0)
        opps, usd = con.execute("""
            select count(*), coalesce(sum(o.opp_amount_usd), 0) from stg_assignments a join stg_crm_outcomes o using (company_domain)
            where a.variant = ? and o.qualified_opp and o.meeting_source = 'in_product'""", [v]).fetchone()
        funnel[v] = [{"step": "Reached the surface", "n": reached}, {"step": "Clicked", "n": clicked},
                     {"step": "Booked a meeting from the product", "n": booked}, {"step": "Qualified opportunity", "n": opps},
                     {"step": "Pipeline (USD)", "n": int(usd)}]
    return {"companies": n, "srm_p": round(srm_p, 3), "srm_ok": srm_p > 0.01, "funnel": funnel, "mechanism": mechanism,
            "exposure": {k: round(v, 3) for k, v in exposure.items() if v is not None},
            "table": table, "pipeline_usd": pipeline,
            "pipeline_per_company": {v: round(pipeline[v] / n[v]) for v in VARIANTS}, "decisions": decisions}


COVARIATES = """
    select a.company_domain, a.variant,
           ln(1 + coalesce(f.employees, 0)) as log_employees,
           ln(1 + coalesce(x.active_users_28d, 0)) as log_active,
           coalesce(x.enterprise_page_views, 0) > 0 as had_intent,
           ln(1 + coalesce(x.queries_last_14d, 0)) as log_queries,
           o.surface_clicked, o.meeting_booked, o.qualified_opp, o.self_serve_upgrade
    from stg_assignments a
    join stg_crm_outcomes o using (company_domain)
    left join stg_firmographics f on f.domain = a.company_domain
    left join account_domains d on d.domain = a.company_domain
    left join fct_account_features x on x.account_id = d.account_id
"""


def adjust(con: duckdb.DuckDBPyConnection) -> dict:
    """Linear-probability regression of each outcome on variant dummies plus pre-period covariates (HC1 errors)."""
    rows = con.execute(COVARIATES).fetchall()
    v = np.array([r[1] for r in rows])
    cov = np.array([[float(x) for x in r[2:6]] for r in rows])
    cov = (cov - cov.mean(0)) / (cov.std(0) + 1e-9)
    X = np.column_stack([np.ones(len(rows)), v == "limit_prompt", v == "contextual_assist", cov]).astype(float)
    out = {}
    for j, m in enumerate(["surface_clicked", "meeting_booked", "qualified_opp", "self_serve_upgrade"]):
        y = np.array([float(r[6 + j]) for r in rows])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        e = y - X @ beta
        n, k = X.shape
        xtx = np.linalg.inv(X.T @ X)
        V = xtx @ (X.T * e ** 2) @ X @ xtx * n / (n - k)
        ps = {}
        res = {}
        for i, name in ((1, "limit_prompt"), (2, "contextual_assist")):
            se = math.sqrt(V[i, i])
            ps[name] = float(2 * (1 - stats.norm.cdf(abs(beta[i] / se)))) if se else 1.0
            res[name] = {"effect": round(float(beta[i]), 4), "ci": [round(float(beta[i] - 1.96 * se), 4), round(float(beta[i] + 1.96 * se), 4)]}
        for name, p in holm(ps).items():
            res[name]["p_holm"] = round(p, 4)
        out[m] = res
    return out
