# Handraise

**Self-serve product usage, turned into enterprise pipeline, and measured as pipeline rather than clicks.**

Built as a portfolio piece for Perplexity's *Member of Technical Staff, GTM Engineer (Growth)*. That role sits
upstream of RevOps: it owns how product usage becomes account signal, how the product itself opens paths to sales,
and whether those paths actually create pipeline. Handraise does each of those steps end to end:

```
product events ─► warehouse models ─► users → accounts ─► PQL score + reasons ─┬─► in-product surfaces (who sees what, when)
  (716,658)         (SQL, dbt-style)     (entity resolution)   (cross-validated)   │      │
                                                                                  │      ▼
                                                                                  │  experiment: control / limit prompt / contextual assist
                                                                                  │      │  readout on qualified opportunities, not clicks
                                                                                  ▼      ▼
                                                     Salesforce Account fields (by Domain__c) + hand-raise contract → RevOps router
                                                                                  │
                                                                                  ▼
                                                                     AE brief (Claude, number-checked)
```

## What a run shows

| | |
|---|---|
| Scale | 21,035 people, 11,930 workspaces, 716,658 events, resolved into **1,508 accounts** |
| Entity resolution | **100% precision, 93.1% recall** against ground truth; 0 accounts mixing two companies, 13 companies still split |
| PQL model | AUC **0.698** vs 0.689 for the best rule (employee count). Top 20% of scores hold 46% of next month's qualified opportunities; the SSO-visit rule alone holds 47% |
| Experiment | 473 / 485 / 515 companies per arm, sample ratio check p = 0.386 |
| Contextual assist | **+7.8 pts qualified opportunities** (adjusted, 95% CI 4.7 to 10.9, Holm p < 0.001). 55% of the extra opportunities came through the surface. **Ship** |
| Limit prompt | +2.9 pts and "significant", but only 1 of about 14 extra opportunities came through the prompt. **Hold and re-run** |
| Guardrail | Self-serve upgrades did not fall in either arm |
| In-product funnel (contextual) | 136 reached → 53 clicked → 27 booked → 22 qualified → **$1.54M pipeline** |

The limit prompt is the reason the readout looks the way it does. Its arm ended with more opportunities, and on
clicks it "won" by a mile (19.6% vs 10.3%). The mechanism check shows sales simply happened to reach more of those
companies. A readout on the headline number would have shipped it.

## The pieces

**Warehouse** (`warehouse/models/*.sql`, run by `handraise/warehouse.py`). Staging, domain normalisation and the
account feature mart. DuckDB stands in for Snowflake; the SQL is plain and ports over.

**Users → accounts** (`handraise/resolve.py`). Registrable domain first (eu.acme.com → acme.com). Two work domains
are one company when their people share at least two workspaces, or one plus a name stem of 4+ letters. Gmail users
join the company that holds the majority of their workspaces, or stay individuals.

**PQL score** (`handraise/pql.py`). Logistic regression on per-person rates (so size doesn't drown intent), 5-fold
CV repeated 4 times, compared against the rules sales would use without a model, with calibration by quintile. Each
account gets up to three reasons, written only from positive signals that are actually present.

**Surfaces** (`web/lib/surfaces.ts`, `web/app/api/events`). The server decides whether to show anything: variant +
trigger + hot/warm tier + work email, capped at once per 7 days and silenced for 30 days after a dismissal. Every
decision returns its reasons, visible in the product's debug panel.

**Assignment** (`web/lib/assign.ts`). sha256(`experiment:company_domain`) mod 10,000, as Eppo and most in-house
platforms do it. Everyone at a company sees the same arm.

**Instrumentation** (`web/lib/tracking-plan.ts`). The events API rejects anything not in the tracking plan.

**Readout** (`handraise/experiment.py`). Wilson intervals, two-proportion tests, Holm correction, then a
CUPED-style regression adjustment on day 1–60 behaviour (HC1 errors), a mechanism check, and a self-serve guardrail.

**Handoff to RevOps** (`handraise/handoff.py`, `contracts/handraise.schema.json`). Account fields upserted by
`Domain__c`, sending only changed rows; hand-raises posted to RevOps' router against a shared JSON contract. Growth
owns the score, reasons, surface and variant; RevOps owns routing and what happens next.

**AE brief** (`handraise/brief.py`). Claude writes it through a forced tool call; every number in the output must
exist in the product facts, otherwise the template is used.

## Run it

```bash
pip install -r requirements.txt
python -m handraise.pipeline demo      # simulate, build, score, read out, sync (dry run): about 15 s
python -m pytest -q tests              # 11 tests

cd web && npm install
npm test && npm run build && npm start # http://localhost:3000, internal tools at /internal
```

In the product, switch between Maya (hot account, SSO intent), Jon (hits the query limit), Ana (cold account) and
Sam (Gmail), force a variant, and watch the decision and events in the right-hand panel. **Reset demo** clears the
current person's events so the frequency caps start over.

## Honest notes

- **The product data is simulated.** 1,800 synthetic companies with known propensities and known surface effects,
  so the model and the readout can be checked against ground truth. The effects are tied to exposure: a surface only
  moves companies whose people reached its trigger.
- **Model gains are modest, and that is said plainly.** Even ranking by the hidden propensity only reaches an AUC of
  about 0.77; the model adds a little over the best rule, not a lot.
- **Simulated history vs live assignment.** The historical experiment in the warehouse was randomised by the
  simulator; the live app assigns by hash. Both are by company, but they are not the same draw.
- **Live adapters are written but not run against real systems.** Salesforce upsert, the routing webhook and the
  Claude brief run as dry runs or template fallbacks without credentials (see `.env.example`).
- **"Quarry" is a stand-in product.** The research workspace is a prop for the growth surfaces, not a search engine.
- PGlite (Postgres compiled to WASM) is the app database so it runs with no server; production would use Postgres.
