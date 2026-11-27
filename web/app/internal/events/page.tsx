import { db } from "@/lib/db";
import { TRACKING_PLAN } from "@/lib/tracking-plan";
import s from "../internal.module.css";

export const dynamic = "force-dynamic";

export default async function Events() {
  const pg = await db();
  const recent = await pg.query<{ ts: string; user_email: string; event: string; props: Record<string, unknown> }>("select ts, user_email, event, props from events order by id desc limit 40");
  const counts = await pg.query<{ event: string; n: number }>("select event, count(*)::int as n from events group by 1 order by 2 desc");
  const rejected = await pg.query<{ n: number }>("select count(*)::int as n from rejected_events");
  return (
    <>
      <h1>Instrumentation</h1>
      <p className={s.lede}>The tracking plan the product is held to. The events API rejects anything not in it, so the warehouse never has to guess what an event
        means. Below, live events from this app's Postgres: use the product, then refresh.</p>
      <div className={`${s.grid} ${s.g2}`}>
        <div className={s.card} style={{ padding: 6 }}><table><thead><tr><th>Event</th><th>Must carry</th><th>Means</th><th className="r">Seen</th></tr></thead>
          <tbody>{Object.entries(TRACKING_PLAN).map(([k, v]) => (
            <tr key={k}><td className="mono">{k}</td><td className="mono">{v.props.join(", ") || "-"}</td><td>{v.what}</td><td className="r num">{counts.rows.find(c => c.event === k)?.n ?? 0}</td></tr>))}</tbody></table>
          <p className={s.note} style={{ padding: "0 10px" }}>Rejected for breaking the plan: {rejected.rows[0].n}</p></div>
        <div className={s.card} style={{ padding: 6 }}><table><thead><tr><th>When</th><th>Who</th><th>Event</th></tr></thead>
          <tbody>{recent.rows.map((r, i) => (
            <tr key={i}><td className="mono" style={{ whiteSpace: "nowrap" }}>{new Date(r.ts).toLocaleTimeString("en-GB")}</td><td>{r.user_email}</td><td><b>{r.event}</b>
              {Object.keys(r.props).length ? <div className="muted mono" style={{ fontSize: 11, overflowWrap: "anywhere" }}>{JSON.stringify(r.props).slice(0, 110)}</div> : null}</td></tr>))}
            {!recent.rows.length && <tr><td colSpan={3} className="muted">No events yet. Open the product and click around.</td></tr>}</tbody></table></div>
      </div>
    </>
  );
}
