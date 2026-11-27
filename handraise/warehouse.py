"""Runs the warehouse models in order (dbt-style: one SQL file per layer, rendered with the run's settings),
with entity resolution between staging and the account models."""

from __future__ import annotations

import time
from pathlib import Path

import duckdb

from . import resolve
from .sim import START

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "warehouse" / "models"
CUTOFF = 60  # last day of the observation window


def render(sql: str) -> str:
    return sql.replace("{raw}", str(ROOT / "data" / "raw")).replace("{start}", str(START)).replace("{cutoff}", str(CUTOFF))


def run_sql(con, name: str) -> float:
    t = time.perf_counter()
    for stmt in render((MODELS / name).read_text()).split(";"):
        if any(line.strip() and not line.strip().startswith("--") for line in stmt.splitlines()):
            con.execute(stmt)
    return round(time.perf_counter() - t, 2)


def build(con: duckdb.DuckDBPyConnection) -> dict:
    timings = {"01_staging": run_sql(con, "01_staging.sql"), "02_domains": run_sql(con, "02_domains.sql")}
    t = time.perf_counter()
    res = resolve.resolve(con)
    timings["resolve.py"] = round(time.perf_counter() - t, 2)
    timings["03_account_features"] = run_sql(con, "03_account_features.sql")
    return {"timings": timings, "resolution": res, "resolution_eval": resolve.evaluate(con, ROOT / "data" / "truth")}
