import { NextResponse } from "next/server";
import { account, domainOf } from "@/lib/data";
import { route, slots } from "@/lib/routing";

export async function GET(req: Request) {
  const email = new URL(req.url).searchParams.get("email") ?? "";
  const domain = domainOf(email);
  const a = account(domain);
  return NextResponse.json({ owner: route(domain, a?.employees ?? 0), slots: slots(new Date()) });
}
