// Who sees a sales-assist surface, when, and with what context. Every decision returns its reasons, so "why did
// this user see a sales prompt?" has an answer in the debug panel and in the event log.
import type { Variant } from "./assign";

export type Surface = "limit_prompt" | "contextual_assist";
export interface Context {
  variant: Variant;
  trigger: "hit_query_limit" | "viewed_sso_settings" | "viewed_admin_console" | "viewed_security_page" | "viewed_pricing";
  tier: "hot" | "warm" | "cold" | null;
  workEmail: boolean;
  shownInLast7Days: boolean;
  dismissedInLast30Days: boolean;
}

const ENTERPRISE_PAGES = new Set(["viewed_sso_settings", "viewed_admin_console", "viewed_security_page"]);

export function decide(c: Context): { show: Surface | null; reasons: string[] } {
  const r: string[] = [];
  const surface: Surface | null =
    c.trigger === "hit_query_limit" && c.variant === "limit_prompt" ? "limit_prompt" :
    ENTERPRISE_PAGES.has(c.trigger) && c.variant === "contextual_assist" ? "contextual_assist" : null;
  if (!surface) return { show: null, reasons: [`variant ${c.variant} shows nothing on ${c.trigger}`] };
  if (!c.workEmail) return { show: null, reasons: ["personal email: no company to route to"] };
  if (c.tier !== "hot" && c.tier !== "warm") return { show: null, reasons: [`account tier is ${c.tier ?? "unknown"}: self-serve path only`] };
  if (c.shownInLast7Days) return { show: null, reasons: ["already shown to this person in the last 7 days"] };
  if (c.dismissedInLast30Days) return { show: null, reasons: ["dismissed in the last 30 days"] };
  r.push(`variant ${c.variant}`, `trigger ${c.trigger}`, `account tier ${c.tier}`, "work email", "not shown recently");
  return { show: surface, reasons: r };
}
