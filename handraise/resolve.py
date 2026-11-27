"""Users and workspaces to accounts.

1. A work email's registrable domain is the first guess at the company (eu.acme.example -> acme.example).
2. Two work domains are the same company when their people keep sharing workspaces: at least two shared workspaces,
   or one shared workspace and the same name stem (acmehq.example and acmeanalytics.example).
3. A personal-email user (gmail and so on) joins the account that holds most of the work-email members of their
   workspaces, if that account has the majority. Otherwise they stay an individual, not an account.
The account key is the domain with the most users.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

import duckdb


class UF:
    def __init__(self):
        self.p: dict[str, str] = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def stem(domain: str) -> str:
    return domain.split(".")[0]


def resolve(con: duckdb.DuckDBPyConnection) -> dict:
    dom = {u: (r, free) for u, r, free in con.execute("select user_id, registrable, is_free_mail from int_user_domain").fetchall()}
    ws_users: dict[str, list[str]] = defaultdict(list)
    for w, u in con.execute("select workspace_id, user_id from stg_memberships").fetchall():
        ws_users[w].append(u)

    uf = UF()
    work_count = Counter(r for r, free in dom.values() if not free)
    for d in work_count:
        uf.find(d)
    shared = Counter()
    for us in ws_users.values():
        ds = sorted({dom[u][0] for u in us if not dom[u][1]})
        for i in range(len(ds)):
            for j in range(i + 1, len(ds)):
                shared[(ds[i], ds[j])] += 1
    links = 0
    for (a, b), n in shared.items():
        common = len(next((p for p in [stem(a)[:k] for k in range(len(stem(a)), 3, -1)] if stem(b).startswith(p)), ""))
        if n >= 2 or (n >= 1 and common >= 4):
            uf.union(a, b)
            links += 1
    # account key: the domain in the group with the most users
    groups: dict[str, list[str]] = defaultdict(list)
    for d in work_count:
        groups[uf.find(d)].append(d)
    key = {d: max(ds, key=lambda x: (work_count[x], -len(x))) for ds in groups.values() for d in ds}

    account: dict[str, tuple[str, str]] = {}
    for u, (r, free) in dom.items():
        if not free:
            account[u] = (key[r], "work email domain")
    joined = 0
    for u, (r, free) in dom.items():
        if not free:
            continue
        votes = Counter(account[m][0] for w, us in ws_users.items() if u in us for m in us if m in account)
        if votes:
            top, n = votes.most_common(1)[0]
            if n / sum(votes.values()) > 0.5:
                account[u] = (top, "personal email, joined a company workspace")
                joined += 1
    con.execute("create or replace table user_account (user_id varchar, account_id varchar, how varchar)")
    _bulk(con, [(u, a, h) for u, (a, h) in account.items()])
    con.execute("create or replace table account_domains (account_id varchar, domain varchar)")
    con.executemany("insert into account_domains values (?, ?)", [(k, d) for d, k in key.items()])
    return {"users": len(dom), "work_email_users": sum(1 for _, f in dom.values() if not f),
            "personal_email_users_joined": joined, "domains": len(work_count), "domain_links": links,
            "accounts": len(set(key.values()))}


def _bulk(con, rows):
    con.executemany("insert into user_account values (?, ?, ?)", rows)


def evaluate(con: duckdb.DuckDBPyConnection, truth_dir) -> dict:
    user_company = json.loads((truth_dir / "user_company.json").read_text())
    comps = {c["company_id"]: c for c in json.loads((truth_dir / "companies.json").read_text())}

    def domains(c):
        ds = {c["domain"], *c["alias_domains"]}
        return ds | {".".join(s.split(".")[-2:]) for s in c["subdomains"]}

    pred = dict(con.execute("select user_id, account_id from user_account").fetchall())
    assigned = correct = 0
    for u, a in pred.items():
        c = user_company.get(u)
        assigned += 1
        correct += bool(c and a in domains(comps[c]))
    with_company = sum(1 for c in user_company.values() if c)
    by_company = defaultdict(set)
    for u, a in pred.items():
        if user_company.get(u):
            by_company[user_company[u]].add(a)
    by_account = defaultdict(set)
    for u, a in pred.items():
        by_account[a].add(user_company.get(u))
    return {"precision": round(correct / assigned, 4), "recall": round(correct / with_company, 4),
            "users_with_a_company": with_company, "assigned": assigned,
            "companies_split": sum(1 for v in by_company.values() if len(v) > 1),
            "accounts_mixing_companies": sum(1 for v in by_account.values() if len(v - {None}) > 1)}
