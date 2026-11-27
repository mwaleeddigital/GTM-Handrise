import { data } from "@/lib/data";
import s from "../internal.module.css";

const pct = (x: number) => `${(x * 100).toFixed(0)}%`;

export default function Model() {
  const m = data().report.model;
  const v = m.validation as Record<string, Record<string, { mean: number; sd: number }>>;
  const W = 460, H = 220, P = 40;
  const x = (t: number) => P + t * (W - P - 10) / 0.25, y = (t: number) => H - 30 - t * (H - 50) / 0.25;
  const cal = m.calibration as { predicted: number; observed: number; n: number }[];
  return (
    <>
      <h1>Is the PQL signal real?</h1>
      <p className={s.lede}>Features come from days 1 to 60; the label is a qualified opportunity in days 61 to 90, from the CRM. With {m.positives} positives
        across {m.accounts.toLocaleString("en-US")} accounts, one split is too noisy, so every number is the mean of {m.folds}-fold cross-validation repeated {m.repeats} times,
        next to the rules sales would use without a model.</p>
      <div className={s.card} style={{ padding: 6 }}><table>
        <thead><tr><th>Ranking</th><th className="r">AUC</th><th className="r">Lift in top 10%</th><th className="r">Opportunities caught in top 10%</th><th className="r">In top 20%</th></tr></thead>
        <tbody>{Object.entries(v).map(([k, r]) => (
          <tr key={k} style={k === "PQL model" ? { fontWeight: 600 } : undefined}><td>{k}</td><td className="r num">{r.auc.mean.toFixed(3)} <span className="muted">±{r.auc.sd.toFixed(2)}</span></td>
            <td className="r num">{r.lift_top10.mean.toFixed(1)}×</td><td className="r num">{pct(r.recall_top10.mean)}</td><td className="r num">{pct(r.recall_top20.mean)}</td></tr>
        ))}</tbody></table></div>
      <p className={s.note}>The simulation knows each company's hidden propensity; ranking by it directly would reach an AUC of about 0.77. That is the ceiling,
        because who buys also depends on things no product event shows. The model gains a little over the best rule, not a lot, and that is said plainly.</p>
      <section className={`${s.block} ${s.grid} ${s.g2}`}>
        <div className={s.card}><h3>Calibration (held-out folds)</h3>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Predicted against observed rate by score quintile">
            {[0, 0.05, 0.1, 0.15, 0.2, 0.25].map(t => <g key={t}><line x1={P} x2={W - 10} y1={y(t)} y2={y(t)} stroke="var(--rule)" /><text x={P - 6} y={y(t) + 4} fontSize="10" textAnchor="end" fill="var(--muted)">{pct(t)}</text>
              <text x={x(t)} y={H - 14} fontSize="10" textAnchor="middle" fill="var(--muted)">{pct(t)}</text></g>)}
            <line x1={x(0)} y1={y(0)} x2={x(0.25)} y2={y(0.25)} stroke="var(--muted)" strokeDasharray="4 4" />
            {cal.map((c, i) => <circle key={i} cx={x(c.predicted)} cy={y(c.observed)} r={6} fill="var(--brand)"><title>{`predicted ${pct(c.predicted)}, observed ${pct(c.observed)}, ${c.n} accounts`}</title></circle>)}
            <text x={W / 2} y={H - 1} fontSize="10" textAnchor="middle" fill="var(--muted)">predicted rate (by score quintile)</text>
          </svg>
          <p className={s.note}>On the dashed line, a score of 10% means about one in ten such accounts opens an opportunity.</p></div>
        <div className={s.card}><h3>What the model weighs</h3>
          {Object.entries(m.weights as Record<string, number>).map(([k, w]) => (
            <div className={s.bar} key={k} style={{ gridTemplateColumns: "190px 1fr 50px" }}><span className="mono">{k}</span>
              <div className={s.track}><div className={s.fill} style={{ width: `${Math.abs(w) / 0.6 * 100}%`, background: w < 0 ? "var(--amber)" : "var(--brand)" }} /></div>
              <span className="num" style={{ textAlign: "right" }}>{w > 0 ? "+" : ""}{w.toFixed(2)}</span></div>
          ))}
          <p className={s.note}>Standardised logistic regression weights. Amber pulls a score down. Reasons only ever cite positive signals that are present.</p></div>
      </section>
    </>
  );
}
