import { NextResponse } from "next/server";
import { assign } from "@/lib/assign";
import { account, domainOf } from "@/lib/data";
import { db } from "@/lib/db";
import { validate } from "@/lib/handraise";
import { route } from "@/lib/routing";

export async function POST(req: Request) {
  const b = await req.json();
  const domain = domainOf(b.email);
  const a = account(domain);
  const variant = assign(domain, b.override);
  const owner = route(domain, a?.employees ?? 0);
  const payload = {
    event_id: `hr_${Date.now().toString(36)}`, occurred_at: new Date().toISOString(),
    kind: b.slot ? "meeting_booked" : "contact_sales_submitted", account_domain: domain, surface: b.surface, variant,
    pql_score: a ? Math.round(a.score * 100) : 0, pql_tier: a?.tier ?? "cold", reasons: a?.reasons ?? [],
    requester_role: b.role, seats_interested: Number(b.seats) || undefined, message: b.message || undefined,
    routed_to: owner.name, slot: b.slot,
  };
  const errors = validate(payload);
  const pg = await db();
  await pg.query("insert into handraise_outbox (payload, status, errors) values ($1, $2, $3)", [payload, errors.length ? "rejected" : "pending", errors]);
  if (!errors.length) {
    await pg.query("insert into events (user_email, account_domain, event, props) values ($1, $2, 'contact_sales_submitted', $3)",
      [b.email, domain, { surface: b.surface, variant }]);
    if (b.slot) await pg.query("insert into events (user_email, account_domain, event, props) values ($1, $2, 'meeting_booked', $3)",
      [b.email, domain, { surface: b.surface, variant, slot: b.slot }]);
  }
  return NextResponse.json({ ok: !errors.length, errors, owner, payload }, { status: errors.length ? 422 : 200 });
}
