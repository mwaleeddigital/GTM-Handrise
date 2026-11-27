"""Product-qualified accounts: which self-serve accounts are about to become enterprise deals.

Features come from the first 60 days (fct_account_features plus firmographic enrichment). The label is a qualified
opportunity in days 61-90, from the CRM. Validation holds out 40% of accounts the model never sees, and compares the
model with two rules a sales team would use without it. The published score carries its reasons in plain words.
"""

from __future__ import annotations

import json
import math
import random

import duckdb
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

FEATURES = {  # name -> (sql expression, plain-words template for a reason); rates per person so size doesn't drown intent
    "employees": ("coalesce(f.employees, 0)", "about {v:,.0f} employees"),
    "work_email_users": ("work_email_users", "{v:.0f} people on work email"),
    "active_share_7d": ("active_users_7d / greatest(users, 1)", "{pct100:.0f}% of its people active last week"),
    "enterprise_intent": ("enterprise_page_views / greatest(active_users_28d, 1)", "{raw_ep:.0f} visit{s_ep} to SSO, admin or security pages"),
    "pricing_intent": ("pricing_views / greatest(active_users_28d, 1)", "{raw_pv:.0f} pricing page view{s_pv}"),
    "queries_per_active": ("queries_last_14d / greatest(active_users_7d, 1)", "{v:.0f} queries per active person in two weeks"),
    "limit_hits_per_active": ("limit_hits / greatest(active_users_28d, 1)", "hit the query limit {raw_lh:.0f} time{s_lh}"),
    "query_growth": ("(queries_last_14d + 5.0) / (queries_prior_14d + 5.0)", "usage up {pct:.0f}% on the two weeks before"),
    "api_keys": ("api_keys", "created {v:.0f} API key{s_v}"),
    "upgraded": ("least(upgrades, 1)", "already on a paid team plan"),
    "regulated_industry": ("case when f.industry in ('Financial services', 'Legal', 'Consulting') then 1 else 0 end", "{industry}: buys with security review"),
}
RAW = {"raw_ep": "enterprise_page_views", "raw_pv": "pricing_views", "raw_lh": "limit_hits"}


def frame(con: duckdb.DuckDBPyConnection):
    cols = ", ".join(f"{expr} as {k}" for k, (expr, _) in FEATURES.items()) + ", " + ", ".join(f"{v} as {k}" for k, v in RAW.items())
    rows = con.execute(f"""
        select a.account_id, f.name, f.industry, {cols},
               coalesce(bool_or(o.qualified_opp), false) as label, coalesce(max(o.opp_amount_usd), 0) as opp_amount,
               coalesce(bool_or(o.meeting_booked), false) as meeting
        from fct_account_features a
        left join stg_firmographics f on f.domain = a.account_id
        left join account_domains d on d.account_id = a.account_id
        left join stg_crm_outcomes o on o.company_domain = d.domain
        group by all order by a.account_id""").fetchall()
    keys = ["account_id", "name", "industry", *FEATURES, *RAW, "label", "opp_amount", "meeting"]
    return [dict(zip(keys, r)) for r in rows]


def matrix(rows):
    return np.array([[math.log1p(max(0.0, float(r[k]))) if k in ("employees", "work_email_users", "api_keys", "queries_per_active") else float(r[k])
                      for k in FEATURES] for r in rows])


def lift_at(scores, labels, frac):
    order = np.argsort(-scores)
    k = max(1, int(len(scores) * frac))
    top = labels[order[:k]]
    return float(top.mean() / max(labels.mean(), 1e-9)), float(top.sum() / max(labels.sum(), 1)), float(top.mean())


def evaluate(scores, labels):
    l10 = lift_at(scores, labels, 0.10)
    l20 = lift_at(scores, labels, 0.20)
    return {"auc": round(float(roc_auc_score(labels, scores)), 3), "lift_top10": round(l10[0], 2), "precision_top10": round(l10[2], 3),
            "recall_top10": round(l10[1], 3), "recall_top20": round(l20[1], 3)}


def train(con: duckdb.DuckDBPyConnection, seed: int = 3, folds: int = 5, repeats: int = 4) -> dict:
    """Validated with repeated 5-fold cross-validation by account (positives are few, so one split is too noisy)."""
    rows = frame(con)
    X = matrix(rows)
    y = np.array([r["label"] for r in rows], dtype=int)
    rules = {
        "Seat count (5+ people on work email)": np.array([r["work_email_users"] >= 5 for r in rows], float),
        "Intent rule (any SSO, admin or security visit)": np.array([r["raw_ep"] >= 1 for r in rows], float),
        "Employee count (firmographics only)": np.array([float(r["employees"]) for r in rows]),
    }
    tiebreak = np.array([r["work_email_users"] for r in rows], float) * 1e-6
    res: dict[str, list[dict]] = {"PQL model": [], **{k: [] for k in rules}}
    oof = np.zeros(len(rows))
    for rep in range(repeats):
        idx = list(range(len(rows)))
        random.Random(seed + rep).shuffle(idx)
        for f in range(folds):
            te = np.array(sorted(idx[f::folds]))
            tr = np.array(sorted(set(idx) - set(te.tolist())))
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
            m = LogisticRegression(C=1.0, max_iter=2000).fit((X[tr] - mu) / sd, y[tr])
            p = m.predict_proba((X[te] - mu) / sd)[:, 1]
            if rep == 0:
                oof[te] = p
            res["PQL model"].append(evaluate(p, y[te]))
            for k, v in rules.items():
                res[k].append(evaluate(v[te] + tiebreak[te], y[te]))
    validation = {k: {m: {"mean": round(float(np.mean([x[m] for x in v])), 3), "sd": round(float(np.std([x[m] for x in v])), 3)}
                      for m in v[0]} for k, v in res.items()}
    order = np.argsort(oof)
    calib = [{"predicted": round(float(oof[i].mean()), 3), "observed": round(float(y[i].mean()), 3), "n": int(len(i))}
             for i in np.array_split(order, 5)]
    te = None

    # publish: refit on every account, score every account, explain each score
    mu, sd = X.mean(0), X.std(0) + 1e-9
    m = LogisticRegression(C=1.0, max_iter=2000).fit((X - mu) / sd, y)
    Z = (X - mu) / sd
    score = m.predict_proba(Z)[:, 1]
    hot, warm = np.quantile(score, 0.9), np.quantile(score, 0.7)
    coef = dict(zip(FEATURES, m.coef_[0]))
    out = []
    for r, z, s in zip(rows, Z, score):
        contrib = sorted(((k, c * zi) for (k, c), zi in zip(coef.items(), z)), key=lambda kv: -kv[1])
        reasons = []
        for k, v in contrib:
            val = r[k]
            # a reason is a positive signal that is actually present, never "0 invites"
            if v <= 0.05 or coef[k] <= 0 or not val or (k == "query_growth" and val <= 1.1) or len(reasons) == 3:
                continue
            plural = {f"s_{x[4:]}": "" if round(r[x]) == 1 else "s" for x in RAW}
            reasons.append(FEATURES[k][1].format(s_v="" if round(val) == 1 else "s", **plural, v=val, pct=(val - 1) * 100, pct100=val * 100, industry=r["industry"], **{x: r[x] for x in RAW}))
        out.append({"account_id": r["account_id"], "name": r["name"], "industry": r["industry"], "score": round(float(s), 4),
                    "tier": "hot" if s >= hot else "warm" if s >= warm else "cold", "reasons": reasons,
                    **{k: r[k] for k in FEATURES}, **{k: r[k] for k in RAW}, "label": bool(r["label"]), "meeting": bool(r["meeting"]), "opp_amount": r["opp_amount"]})
    con.execute("create or replace table pql_scores (account_id varchar, score double, tier varchar, reasons varchar[])")
    con.executemany("insert into pql_scores values (?, ?, ?, ?)", [(o["account_id"], o["score"], o["tier"], o["reasons"]) for o in out])
    return {"accounts": len(rows), "positives": int(y.sum()), "folds": folds, "repeats": repeats,
            "validation": validation, "calibration": calib,
            "weights": {k: round(float(v), 3) for k, v in sorted(coef.items(), key=lambda kv: -abs(kv[1]))},
            "tiers": {t: sum(1 for o in out if o["tier"] == t) for t in ("hot", "warm", "cold")}, "scored": out}
