// The tracking plan: every event the product may send, and the properties it must carry. The events API rejects
// anything not in here, so the warehouse never has to guess what an event means.

export const TRACKING_PLAN = {
  queries_run: { props: ["n"], what: "a user ran queries (batched per request)" },
  hit_query_limit: { props: [], what: "the free query limit was reached" },
  viewed_pricing: { props: [], what: "opened the pricing page" },
  viewed_sso_settings: { props: [], what: "opened SSO settings" },
  viewed_admin_console: { props: [], what: "opened the admin console" },
  viewed_security_page: { props: [], what: "opened the security page" },
  sales_surface_shown: { props: ["surface", "variant"], what: "a sales-assist surface was shown" },
  sales_surface_clicked: { props: ["surface", "variant"], what: "a sales-assist surface was clicked" },
  sales_surface_dismissed: { props: ["surface", "variant"], what: "a sales-assist surface was dismissed" },
  contact_sales_submitted: { props: ["surface", "variant"], what: "the contact-sales form was sent" },
  meeting_booked: { props: ["surface", "variant", "slot"], what: "a meeting was booked from the product" },
  upgraded: { props: ["plan"], what: "upgraded to a paid self-serve plan" },
} as const;

export type EventName = keyof typeof TRACKING_PLAN;

export function validateEvent(e: { event?: string; props?: Record<string, unknown> }): string[] {
  if (!e.event || !(e.event in TRACKING_PLAN)) return [`unknown event "${e.event}"`];
  const need = TRACKING_PLAN[e.event as EventName].props as readonly string[];
  return need.filter(p => e.props?.[p] === undefined).map(p => `${e.event} needs "${p}"`);
}
