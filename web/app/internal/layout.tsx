import Link from "next/link";
import { data } from "@/lib/data";
import s from "./internal.module.css";

export default function InternalLayout({ children }: { children: React.ReactNode }) {
  const r = data().report;
  return (
    <div className={s.wrap}>
      <nav className={s.side} aria-label="Internal tools">
        <div className="brand"><span style={{ width: 22, height: 22, borderRadius: 6, background: "var(--brand)", display: "inline-block" }} />Handraise</div>
        <Link href="/internal">Overview</Link>
        <Link href="/internal/accounts">PQL accounts</Link>
        <Link href="/internal/model">Signal validation</Link>
        <Link href="/internal/experiments">Experiments</Link>
        <Link href="/internal/events">Instrumentation</Link>
        <Link href="/internal/sync">Handoff to RevOps</Link>
        <Link href="/">Back to the product</Link>
        <div className={s.foot}>Warehouse run {String(r.run_at).slice(0, 16).replace("T", " ")} UTC<br />Window {r.window.start} to {r.window.end_date}<br />Simulated product data</div>
      </nav>
      <main className={s.main}>{children}</main>
    </div>
  );
}
