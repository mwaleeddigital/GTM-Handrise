import { readFileSync } from "node:fs";
import { join } from "node:path";
import { data } from "@/lib/data";
import { db } from "@/lib/db";
import s from "../internal.module.css";

export const dynamic = "force-dynamic";

export default async function Sync() {
  const { report: r } = data();
  const csv = readFileSync(join(process.cwd(), "..", "data", "out", "salesforce_account_upsert.csv"), "utf8").trim().split("\n");
  const head = csv[0].split(","), rows = csv.slice(1).map(l => l.match(/("([^"]|"")*"|[^,]*)(,|$)/g)!.map(c => c.replace(/,$/, "").replace(/^"|"$/g, "")).slice(0, head.length))
    .sort((a, b) => Number(b[1]) - Number(a[1])).slice(0, 8);
  const pg = await db();
  const outbox = await pg.query<{ created_at: string; payload: Record<string, unknown>; status: string; errors: string[] }>("select created_at, payload, status, errors from handraise_outbox order by id desc limit 5");
  return (
    <>
      <h1>Handoff to Revenue Operations</h1>
      <p className={s.lede}>RevOps owns Salesforce, CPQ and routing. Growth stays upstream: it publishes account fields sales can sort and route on, and posts each
        in-product hand-raise to RevOps' router against a shared contract. Both run as dry runs here, writing files; with credentials they go live.</p>
      <div className={`${s.grid} ${s.g3}`}>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{r.sync.changed.toLocaleString("en-US")}</div><div className="l">Account rows to upsert by Domain__c (only changed rows are sent)</div></div>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{r.handraises.sent}</div><div className="l">hand-raises from the experiment window, all valid against the contract</div></div>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{outbox.rows.length ? outbox.rows.length : 0}</div><div className="l">hand-raises from this app session, in the outbox</div></div>
      </div>
      <section className={s.block}><div className={s.card} style={{ padding: 6, overflowX: "auto" }}><table>
        <thead><tr>{head.map(h => <th key={h} className="mono">{h}</th>)}</tr></thead>
        <tbody>{rows.map((c, i) => <tr key={i}>{c.map((x, j) => <td key={j} style={{ fontSize: 13 }}>{x}</td>)}</tr>)}</tbody></table></div></section>
      <section className={s.block}><div className={s.card}><h3>Latest hand-raise payload</h3>
        <pre style={{ background: "var(--sunk)", padding: 12, borderRadius: 10, fontSize: 12, overflowX: "auto" }}>{JSON.stringify(outbox.rows[0]?.payload ?? data().handraise_events[0], null, 2)}</pre>
        <p className={s.note}>Contract: contracts/handraise.schema.json. Fields Growth owns: score, tier, reasons, surface, variant. Fields RevOps owns: who it routes to and what happens next.</p></div></section>
    </>
  );
}
