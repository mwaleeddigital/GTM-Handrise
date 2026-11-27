import { NextResponse } from "next/server";
import { assign, bucket, EXPERIMENT } from "@/lib/assign";
import { account, domainOf, FREE } from "@/lib/data";

export async function POST(req: Request) {
  const { email, override } = await req.json();
  const domain = domainOf(email ?? "");
  const work = !!domain && !FREE.has(domain);
  const a = work ? account(domain) : null;
  return NextResponse.json({
    email, domain, workEmail: work,
    account: a && { name: a.name, tier: a.tier, score: Math.round(a.score * 100), reasons: a.reasons, employees: a.employees, users: a.work_email_users },
    experiment: { key: EXPERIMENT.key, variant: assign(domain, override), bucket: bucket(domain), overridden: !!override },
  });
}
