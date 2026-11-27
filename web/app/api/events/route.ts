import { NextResponse } from "next/server";
import { assign } from "@/lib/assign";
import { account, domainOf, FREE } from "@/lib/data";
import { db } from "@/lib/db";
import { decide, type Context } from "@/lib/surfaces";
import { validateEvent } from "@/lib/tracking-plan";

const TRIGGERS = new Set(["hit_query_limit", "viewed_sso_settings", "viewed_admin_console", "viewed_security_page", "viewed_pricing"]);

export async function POST(req: Request) {
  const body = await req.json();
  const pg = await db();
  const errors = validateEvent(body);
  if (errors.length) {
    await pg.query("insert into rejected_events (body, errors) values ($1, $2)", [body, errors]);
    return NextResponse.json({ ok: false, errors }, { status: 422 });
  }
  const email: string = body.email;
  const domain = domainOf(email);
  await pg.query("insert into events (user_email, account_domain, event, props) values ($1, $2, $3, $4)", [email, domain, body.event, body.props ?? {}]);
  if (!TRIGGERS.has(body.event)) return NextResponse.json({ ok: true });

  const recent = await pg.query<{ event: string }>(
    `select event from events where user_email = $1 and event in ('sales_surface_shown', 'sales_surface_dismissed')
       and ((event = 'sales_surface_shown' and ts > now() - interval '7 days') or (event = 'sales_surface_dismissed' and ts > now() - interval '30 days'))`,
    [email]);
  const a = account(domain);
  const ctx: Context = {
    variant: assign(domain, body.override), trigger: body.event, tier: a?.tier ?? null, workEmail: !FREE.has(domain),
    shownInLast7Days: recent.rows.some(r => r.event === "sales_surface_shown"),
    dismissedInLast30Days: recent.rows.some(r => r.event === "sales_surface_dismissed"),
  };
  const decision = decide(ctx);
  if (decision.show) {
    await pg.query("insert into events (user_email, account_domain, event, props) values ($1, $2, 'sales_surface_shown', $3)",
      [email, domain, { surface: decision.show, variant: ctx.variant, reasons: decision.reasons }]);
  }
  return NextResponse.json({ ok: true, decision, context: ctx });
}

// Demo only: forget one person's events so the frequency caps start over.
export async function DELETE(req: Request) {
  const email = new URL(req.url).searchParams.get("email");
  if (!email) return NextResponse.json({ ok: false, errors: ["email is required"] }, { status: 400 });
  const pg = await db();
  const r = await pg.query("delete from events where user_email = $1", [email]);
  return NextResponse.json({ ok: true, deleted: r.affectedRows ?? 0 });
}
