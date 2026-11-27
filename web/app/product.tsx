"use client";

import { useCallback, useEffect, useState } from "react";
import styles from "./product.module.css";

type Persona = { email: string; label: string; note: string };
type Session = {
  email: string; domain: string; workEmail: boolean;
  account: { name: string; tier: "hot" | "warm" | "cold"; score: number; reasons: string[]; employees: number; users: number } | null;
  experiment: { key: string; variant: string; bucket: number; overridden: boolean };
};
type Decision = { show: "limit_prompt" | "contextual_assist" | null; reasons: string[] };
type View = "search" | "sso" | "admin" | "security" | "pricing";
type Logged = { at: string; event: string; props?: Record<string, unknown>; note?: string };

const LIMIT = 20;
const ANSWERS = [
  { q: "Summarise the Q3 vendor risk reviews and flag anything unresolved", a: "Twelve reviews closed in Q3. Two remain open: the data-retention terms with a payments vendor, and a SOC 2 bridge letter that expired in September." },
  { q: "Compare the three shortlisted CRM migration plans on cost and risk", a: "Plan B is cheapest over three years but moves historical activity last, which leaves reporting gaps for a quarter. Plan A costs more and avoids that gap." },
];
const TRIGGER: Record<Exclude<View, "search">, string> = {
  sso: "viewed_sso_settings", admin: "viewed_admin_console", security: "viewed_security_page", pricing: "viewed_pricing",
};

export default function Product({ personas }: { personas: Persona[] }) {
  const [email, setEmail] = useState(personas[0].email);
  const [override, setOverride] = useState<string>("contextual_assist");
  const [session, setSession] = useState<Session | null>(null);
  const [view, setView] = useState<View>("search");
  const [used, setUsed] = useState(LIMIT - 2);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [surface, setSurface] = useState<Decision["show"]>(null);
  const [booking, setBooking] = useState<null | "form" | "slots" | "done">(null);
  const [log, setLog] = useState<Logged[]>([]);
  const [answers, setAnswers] = useState(ANSWERS.slice(0, 1));
  const [q, setQ] = useState("");

  const track = useCallback(async (event: string, props: Record<string, unknown> = {}) => {
    const r = await fetch("/api/events", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, event, props, override: override || null }) });
    const j = await r.json();
    setLog(l => [{ at: new Date().toLocaleTimeString(), event, props, note: j.errors?.join("; ") }, ...l].slice(0, 30));
    if (j.decision) {
      setDecision(j.decision);
      if (j.decision.show) {
        setSurface(j.decision.show);
        setLog(l => [{ at: new Date().toLocaleTimeString(), event: "sales_surface_shown", props: { surface: j.decision.show }, note: "decided on the server" }, ...l]);
      }
    }
    return j;
  }, [email, override]);

  useEffect(() => {
    fetch("/api/session", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email, override: override || null }) })
      .then(r => r.json()).then(setSession);
    setUsed(LIMIT - 2); setSurface(null); setDecision(null); setBooking(null); setView("search"); setAnswers(ANSWERS.slice(0, 1));
  }, [email, override]);

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    if (!q.trim()) return;
    if (used >= LIMIT) { await track("hit_query_limit"); return; }
    const n = used + 1;
    setUsed(n);
    setAnswers(a => [{ q, a: "Here is what the sources say, with citations to each document. (Demo answer: the product side is a prop for the growth surfaces.)" }, ...a]);
    setQ("");
    await track("queries_run", { n: 1 });
    if (n >= LIMIT) await track("hit_query_limit");
  }

  async function go(v: View) {
    setView(v); setSurface(null);
    if (v !== "search") await track(TRIGGER[v]);
  }

  async function resetDemo() {
    await fetch(`/api/events?email=${encodeURIComponent(email)}`, { method: "DELETE" });
    setUsed(LIMIT - 2); setSurface(null); setDecision(null); setBooking(null); setView("search"); setLog([]);
  }

  async function dismiss() {
    if (surface) await track("sales_surface_dismissed", { surface, variant: session?.experiment.variant });
    setSurface(null);
  }

  async function startBooking() {
    await track("sales_surface_clicked", { surface, variant: session?.experiment.variant });
    setBooking("form");
  }

  const acct = session?.account;
  const variant = session?.experiment.variant;

  return (
    <div className={styles.shell}>
      <header className={styles.top}>
        <div className={styles.brand}><span className={styles.mark} aria-hidden>Q</span>Quarry <span className="muted">research workspace</span></div>
        <div className={styles.demo}>
          <label>Signed in as
            <select value={email} onChange={e => setEmail(e.target.value)}>
              {personas.map(p => <option key={p.email} value={p.email}>{p.label}</option>)}
            </select>
          </label>
          <label>Variant
            <select value={override} onChange={e => setOverride(e.target.value)}>
              <option value="">assigned by hash</option>
              <option value="control">control</option>
              <option value="limit_prompt">limit_prompt</option>
              <option value="contextual_assist">contextual_assist</option>
            </select>
          </label>
          <button className="btn small secondary" onClick={resetDemo} title="Clear this person's events so the frequency caps start over">Reset demo</button>
          <a className="btn small secondary" href="/internal">Internal tools</a>
        </div>
      </header>

      <div className={styles.body}>
        <nav className={styles.nav} aria-label="Product">
          <button aria-current={view === "search"} onClick={() => go("search")}>Research</button>
          <div className={styles.navLabel}>Workspace settings</div>
          <button aria-current={view === "admin"} onClick={() => go("admin")}>Members and admin</button>
          <button aria-current={view === "sso"} onClick={() => go("sso")}>Single sign-on</button>
          <button aria-current={view === "security"} onClick={() => go("security")}>Security and data</button>
          <button aria-current={view === "pricing"} onClick={() => go("pricing")}>Plans and pricing</button>
          <div className={styles.quota}>
            <div className={styles.quotaBar}><i style={{ width: `${Math.min(100, (used / LIMIT) * 100)}%` }} /></div>
            <span>{Math.max(0, LIMIT - used)} of {LIMIT} free queries left today</span>
          </div>
        </nav>

        <main className={styles.main}>
          {view === "search" && (
            <>
              <form className={styles.ask} onSubmit={ask}>
                <input value={q} onChange={e => setQ(e.target.value)} placeholder="Ask anything across your team's documents" aria-label="Ask a question" />
                <button className="btn brand" type="submit">Ask</button>
              </form>
              {used >= LIMIT && !surface && (
                <div className={styles.limit}>
                  <b>You've used today's free queries.</b> Team plans start at $30 per seat a month.
                  <button className="btn small secondary" onClick={() => track("upgraded", { plan: "team" })}>Upgrade to Team</button>
                </div>
              )}
              {answers.map((a, i) => (
                <article key={i} className={styles.answer}><h3>{a.q}</h3><p>{a.a}</p></article>
              ))}
            </>
          )}
          {view !== "search" && (
            <section className={styles.settings}>
              <h2>{{ sso: "Single sign-on", admin: "Members and admin", security: "Security and data", pricing: "Plans and pricing" }[view]}</h2>
              {surface === "contextual_assist" && acct && (
                <div className={styles.assist} role="region" aria-label="Enterprise">
                  <div>
                    <b>{view === "sso" ? "SSO, SCIM provisioning and audit logs" : view === "admin" ? "Central admin across all workspaces" : "Data retention controls and a security review"} come with Enterprise.</b>
                    <p>{acct.users} people at {acct.name} already use Quarry. Your account team can walk through rollout and the security questionnaire in 20 minutes.</p>
                  </div>
                  <div className={styles.assistActs}>
                    <button className="btn brand" onClick={startBooking}>Book 20 minutes</button>
                    <button className="btn small secondary" onClick={dismiss}>Not now</button>
                  </div>
                </div>
              )}
              <div className={styles.placeholder}>
                {view === "sso" && <p>Connect Okta, Entra ID or Google Workspace. Available on Enterprise.</p>}
                {view === "admin" && <p>Members, roles and workspace ownership.</p>}
                {view === "security" && <p>Retention, model training opt-out, and our security documentation.</p>}
                {view === "pricing" && <p>Free, Team and Enterprise. <a href="#" onClick={e => { e.preventDefault(); setBooking("form"); }}>Contact sales</a></p>}
              </div>
            </section>
          )}
        </main>

        <aside className={styles.debug} aria-label="What the growth system sees">
          <h4>What Growth sees</h4>
          {session && (
            <dl>
              <dt>Account</dt><dd>{acct ? <>{acct.name} <span className={`pill ${acct.tier}`}>{acct.tier} · {acct.score}</span></> : session.workEmail ? "not in the warehouse yet" : "personal email, no account"}</dd>
              <dt>Experiment</dt><dd className="mono">{session.experiment.key}<br />{variant} {session.experiment.overridden ? "(forced)" : `(bucket ${session.experiment.bucket})`}</dd>
              {acct && <><dt>Why this score</dt><dd>{acct.reasons.join("; ") || "no strong signal"}</dd></>}
              <dt>Last surface decision</dt><dd>{decision ? <>{decision.show ? <span className="pill good">show {decision.show}</span> : <span className="pill plain">no surface</span>}<br /><span className="muted">{decision.reasons.join("; ")}</span></> : "none yet"}</dd>
            </dl>
          )}
          <h4>Events sent</h4>
          <ol className={styles.log}>
            {log.map((l, i) => <li key={i}><span className="mono">{l.at}</span> <b>{l.event}</b>{l.note ? <span className="muted"> {l.note}</span> : null}</li>)}
            {!log.length && <li className="muted">Open a settings page or run out of queries.</li>}
          </ol>
        </aside>
      </div>

      {surface === "limit_prompt" && view === "search" && acct && (
        <div className={styles.scrim} role="dialog" aria-modal="true" aria-labelledby="lp">
          <div className={styles.modal}>
            <h3 id="lp">Your team at {acct.name} asks a lot of questions</h3>
            <p>Enterprise has no daily limit, plus SSO and central admin. Talk to us, or keep going on a Team plan.</p>
            <div className={styles.row}><button className="btn brand" onClick={startBooking}>Talk to sales</button>
              <button className="btn secondary" onClick={() => { track("upgraded", { plan: "team" }); setSurface(null); }}>Upgrade to Team</button>
              <button className="btn small secondary" onClick={dismiss}>Not now</button></div>
          </div>
        </div>
      )}
      {booking && <Booking email={email} override={override} surface={surface ?? (view === "pricing" ? "pricing_page" : "contextual_assist")}
        stage={booking} setStage={setBooking} onEvent={(e, p) => setLog(l => [{ at: new Date().toLocaleTimeString(), event: e, props: p }, ...l])} />}
    </div>
  );
}

function Booking({ email, override, surface, stage, setStage, onEvent }: {
  email: string; override: string; surface: string; stage: "form" | "slots" | "done";
  setStage: (s: null | "form" | "slots" | "done") => void; onEvent: (e: string, p?: Record<string, unknown>) => void;
}) {
  const [role, setRole] = useState("IT / security");
  const [seats, setSeats] = useState("50");
  const [message, setMessage] = useState("");
  const [route, setRoute] = useState<{ owner: { name: string; segment: string; reason: string }; slots: string[] } | null>(null);
  const [result, setResult] = useState<{ ok: boolean; errors: string[]; payload: Record<string, unknown> } | null>(null);

  async function next(e: React.FormEvent) {
    e.preventDefault();
    setRoute(await (await fetch(`/api/routing?email=${encodeURIComponent(email)}`)).json());
    setStage("slots");
  }
  async function book(slot: string) {
    const r = await fetch("/api/handraise", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, override: override || null, surface, role, seats, message, slot }) });
    const j = await r.json();
    setResult(j);
    onEvent("contact_sales_submitted", { surface }); onEvent("meeting_booked", { slot });
    setStage("done");
  }
  const fmt = (s: string) => new Date(s).toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  return (
    <div className={styles.scrim} role="dialog" aria-modal="true" aria-labelledby="bk">
      <div className={styles.modal}>
        <button className={styles.close} onClick={() => setStage(null)} aria-label="Close">×</button>
        {stage === "form" && (
          <form onSubmit={next}>
            <h3 id="bk">Talk to the Enterprise team</h3>
            <p className="muted">Two questions, then pick a time. We already know your company from your work email.</p>
            <label className={styles.field}>Your role<select value={role} onChange={e => setRole(e.target.value)}>
              {["IT / security", "Team lead", "Operations", "Finance", "Executive"].map(r => <option key={r}>{r}</option>)}</select></label>
            <label className={styles.field}>Roughly how many people would use it?<input value={seats} onChange={e => setSeats(e.target.value)} inputMode="numeric" /></label>
            <label className={styles.field}>Anything we should know? <span className="muted">(optional)</span><textarea rows={2} value={message} onChange={e => setMessage(e.target.value)} /></label>
            <button className="btn brand" type="submit">See times</button>
          </form>
        )}
        {stage === "slots" && route && (
          <div>
            <h3 id="bk">Pick a time with {route.owner.name}</h3>
            <p className="muted">{route.owner.segment} team. Routed because: {route.owner.reason}.</p>
            <div className={styles.slots}>{route.slots.map(s => <button key={s} className="btn secondary" onClick={() => book(s)}>{fmt(s)}</button>)}</div>
          </div>
        )}
        {stage === "done" && result && (
          <div>
            <h3 id="bk">{result.ok ? "Booked. A calendar invite is on its way." : "Something was missing"}</h3>
            {!result.ok && <p className="muted">{result.errors.join("; ")}</p>}
            <p className="muted">This is the hand-raise RevOps' router receives, checked against <span className="mono">contracts/handraise.schema.json</span>:</p>
            <pre className={styles.payload}>{JSON.stringify(result.payload, null, 2)}</pre>
            <button className="btn" onClick={() => setStage(null)}>Done</button>
          </div>
        )}
      </div>
    </div>
  );
}
