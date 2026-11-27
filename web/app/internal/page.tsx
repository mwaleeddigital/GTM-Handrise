import { data } from "@/lib/data";
import s from "./internal.module.css";

const fmt = (n: number) => n.toLocaleString("en-US");
const usd = (n: number) => (n >= 1e6 ? `$${(n / 1e6).toFixed(1)}M` : `$${Math.round(n / 1000)}k`);

export default function Overview() {
  const { report: r, accounts } = data();
  const e = r.experiment, v = r.model.validation, res = r.warehouse.resolution_eval;
  const f = e.funnel.contextual_assist as { step: string; n: number }[];
  const max = f[0].n;
  const hot = accounts.filter(a => a.tier === "hot");
  return (
    <>
      <h1>Self-serve usage, turned into enterprise pipeline</h1>
      <p className={s.lede}>{fmt(r.volume[0])} people signed up on their own across {fmt(r.volume[1])} workspaces and sent {fmt(r.volume[2])} events.
        Handraise resolves them into {fmt(accounts.length)} company accounts, scores which are about to buy Enterprise, decides who sees a sales surface
        inside the product, and measures each surface down to qualified pipeline.</p>
      <div className={`${s.grid} ${s.g4}`}>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{(res.precision * 100).toFixed(1)}%</div><div className="l">of people placed in an account placed correctly; {(res.recall * 100).toFixed(1)}% of company users placed</div></div>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{(v["PQL model"].recall_top20.mean * 100).toFixed(0)}%</div><div className="l">of next month's qualified opportunities in the top 20% of PQL scores (best rule: {(Math.max(...Object.entries(v).filter(([k]) => k !== "PQL model").map(([, x]: [string, any]) => x.recall_top20.mean)) * 100).toFixed(0)}%)</div></div>
        <div className={`${s.card} ${s.kpi}`}><div className="v">+{(e.table[2].variants.contextual_assist.adjusted.effect * 100).toFixed(1)} pts</div><div className="l">qualified opportunities per company from the contextual surface, adjusted, vs {(e.table[2].variants.control.rate * 100).toFixed(1)}% in control</div></div>
        <div className={`${s.card} ${s.kpi}`}><div className="v">{hot.length}</div><div className="l">hot accounts published to Salesforce with their reasons</div></div>
      </div>
      <section className={`${s.block} ${s.grid} ${s.g2}`}>
        <div className={s.card}><h3>The winning surface, end to end</h3>
          {f.slice(0, 4).map(x => (
            <div className={s.bar} key={x.step}><span>{x.step}</span><div className={s.track}><div className={s.fill} style={{ width: `${(x.n / max) * 100}%` }} /></div><span className="num" style={{ textAlign: "right" }}>{fmt(x.n)}</span></div>
          ))}
          <p className={s.note}>Contextual assist on SSO, admin and security pages: {usd(f[4].n)} of qualified pipeline came through the surface itself.</p></div>
        <div className={s.card}><h3>Decisions this quarter</h3>
          {Object.entries(e.decisions as Record<string, string>).map(([k, d]) => (
            <div key={k} className={`${s.decision} ${d.startsWith("ship") ? s.ship : d.startsWith("hold") ? s.hold : s.stop}`}><b>{k.replace("_", " ")}</b><br />{d}</div>
          ))}
          <p className={s.note}>Assignment by company; sample ratio check p = {e.srm_p}. Clicks alone would have picked the limit prompt.</p></div>
      </section>
    </>
  );
}
