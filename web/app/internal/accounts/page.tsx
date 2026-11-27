import Link from "next/link";
import { data } from "@/lib/data";
import s from "../internal.module.css";

export default async function Accounts({ searchParams }: { searchParams: Promise<{ tier?: string }> }) {
  const { tier = "hot" } = await searchParams;
  const all = data().accounts;
  const rows = all.filter(a => tier === "all" || a.tier === tier).slice(0, 150);
  const briefs = new Set(data().briefs.map(b => b.account_id));
  return (
    <>
      <h1>Product-qualified accounts</h1>
      <p className={s.lede}>Scored daily from the first-party product data, published to Salesforce as fields sales can route and sort on.
        Every score carries the reasons behind it, in words an AE can repeat.</p>
      <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
        {["hot", "warm", "cold", "all"].map(t => <Link key={t} href={`?tier=${t}`} className={`btn small ${t === tier ? "" : "secondary"}`}>{t} ({t === "all" ? all.length : all.filter(a => a.tier === t).length})</Link>)}
      </div>
      <div className={s.card} style={{ padding: 6 }}><table>
        <thead><tr><th>Account</th><th>Tier</th><th className="r">Score</th><th>Why</th><th className="r">Employees</th><th>Brief</th></tr></thead>
        <tbody>{rows.map(a => (
          <tr key={a.account_id}><td><b>{a.name ?? a.account_id}</b><div className="muted mono">{a.account_id}</div></td>
            <td><span className={`pill ${a.tier}`}>{a.tier}</span></td><td className="r num">{Math.round(a.score * 100)}</td>
            <td style={{ maxWidth: 420 }}>{a.reasons.join("; ")}</td><td className="r num">{a.employees.toLocaleString("en-US")}</td>
            <td>{briefs.has(a.account_id) ? <Link href={`/internal/accounts/${encodeURIComponent(a.account_id)}`}>Open</Link> : <span className="muted">-</span>}</td></tr>
        ))}</tbody></table></div>
    </>
  );
}
