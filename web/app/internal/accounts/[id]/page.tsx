import { notFound } from "next/navigation";
import { account, data } from "@/lib/data";
import s from "../../internal.module.css";

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const domain = decodeURIComponent(id);
  const b = data().briefs.find(x => x.account_id === domain);
  const a = account(domain);
  if (!b || !a) notFound();
  return (
    <>
      <div className="muted mono">{domain}</div>
      <h1>{b.headline}</h1>
      <p className={s.lede}>The brief an AE gets when this account raises its hand. Written by {b.writer === "claude" ? "Claude" : "the template (no API key in this run)"};
        every number in it is checked against the product facts before it is shown.</p>
      <div className={`${s.grid} ${s.g2}`}>
        <div className={s.card}><h3>Who uses it</h3><p style={{ margin: 0 }}>{b.who}</p></div>
        <div className={s.card}><h3>What they do with it</h3><p style={{ margin: 0 }}>{b.what}</p></div>
        <div className={s.card}><h3>Why now</h3><ul style={{ margin: 0, paddingLeft: 18 }}>{b.why_now.map(w => <li key={w}>{w}</li>)}</ul></div>
        <div className={s.card}><h3>How to open</h3><p style={{ margin: 0 }}>{b.opener}</p>
          <p className={s.note}>PQL score {Math.round(a.score * 100)}, tier {a.tier}. Score reasons: {a.reasons.join("; ")}.</p></div>
      </div>
    </>
  );
}
