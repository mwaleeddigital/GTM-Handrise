import { data } from "@/lib/data";
import s from "../internal.module.css";

const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;
const V = ["control", "limit_prompt", "contextual_assist"] as const;
const NAME = { control: "Control: pricing page only", limit_prompt: "Limit prompt: talk to sales at the query limit", contextual_assist: "Contextual assist: on SSO, admin and security pages" };

export default function Experiments() {
  const e = data().report.experiment;
  return (
    <>
      <h1>sales-assist-2026-q4</h1>
      <p className={s.lede}>Three arms, assigned by company so everyone at a company sees the same thing, run for 30 days. Judged on qualified opportunities,
        with self-serve upgrades as the guardrail. Effects are adjusted for each company's pre-period behaviour (CUPED-style regression, robust errors,
        Holm-corrected across arms).</p>
      <div className={`${s.grid} ${s.g3}`}>
        {V.map(v => (
          <div key={v} className={s.card}><h3>{NAME[v]}</h3>
            <div className="muted">{e.companies[v]} companies{v !== "control" ? `; ${pct(e.exposure[v] ?? 0, 0)} reached the surface` : ""}</div>
            <div style={{ fontSize: 24, fontWeight: 700, marginTop: 8 }}>{`$${e.pipeline_per_company[v].toLocaleString("en-US")}`}</div>
            <div className="muted" style={{ fontSize: 13 }}>qualified pipeline per company</div></div>
        ))}
      </div>
      <section className={s.block}>
        <div className={s.card} style={{ padding: 6 }}><table>
          <thead><tr><th>Metric</th>{V.map(v => <th key={v} className="r">{v.replace("_", " ")}</th>)}</tr></thead>
          <tbody>{e.table.map((t: any) => ( // eslint-disable-line
            <tr key={t.metric}><td>{t.label}</td>{V.map(v => {
              const c = t.variants[v];
              return <td key={v} className="r num">{pct(c.rate)} <span className="muted">({c.k})</span>
                {c.adjusted && <div style={{ fontSize: 12 }} className={c.adjusted.p_holm < 0.05 ? "" : "muted"}>
                  {c.adjusted.effect >= 0 ? "+" : ""}{(c.adjusted.effect * 100).toFixed(1)} pts [{(c.adjusted.ci[0] * 100).toFixed(1)}, {(c.adjusted.ci[1] * 100).toFixed(1)}], p {c.adjusted.p_holm < 0.001 ? "<0.001" : c.adjusted.p_holm.toFixed(3)}</div>}</td>;
            })}</tr>
          ))}</tbody></table></div>
      </section>
      <section className={`${s.block} ${s.grid} ${s.g2}`}>
        <div className={s.card}><h3>Did the lift come through the surface?</h3>
          <table><thead><tr><th>Arm</th><th className="r">Extra opportunities vs control</th><th className="r">Came through the surface</th></tr></thead>
            <tbody>{(["limit_prompt", "contextual_assist"] as const).map(v => (
              <tr key={v}><td>{v.replace("_", " ")}</td><td className="r num">{e.mechanism[v].extra_opps_vs_control.toFixed(0)}</td>
                <td className="r num">{e.mechanism[v].opps_through_the_surface} ({pct(e.mechanism[v].share_through_surface ?? 0, 0)})</td></tr>))}</tbody></table>
          <p className={s.note}>The limit prompt's arm also ended with more opportunities, but almost none came through the prompt: sales happened to reach more of
            those companies. A readout on the headline number alone would have shipped it.</p></div>
        <div className={s.card}><h3>Decision</h3>
          {Object.entries(e.decisions as Record<string, string>).map(([k, d]) => (
            <div key={k} className={`${s.decision} ${d.startsWith("ship") ? s.ship : d.startsWith("hold") ? s.hold : s.stop}`}><b>{k.replace("_", " ")}</b><br />{d}</div>))}
          <p className={s.note}>Sample ratio check: p = {e.srm_p} ({e.srm_ok ? "assignment came out even" : "assignment is off; do not read results"}).</p></div>
      </section>
    </>
  );
}
