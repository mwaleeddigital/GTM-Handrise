import { describe, expect, it } from "vitest";
import { assign, bucket, EXPERIMENT } from "../lib/assign";
import { decide, type Context } from "../lib/surfaces";
import { validateEvent } from "../lib/tracking-plan";
import { validate } from "../lib/handraise";
import { route, slots } from "../lib/routing";

const base: Context = { variant: "contextual_assist", trigger: "viewed_sso_settings", tier: "hot", workEmail: true,
  shownInLast7Days: false, dismissedInLast30Days: false };

describe("assignment", () => {
  it("is stable for a company and lands in range", () => {
    expect(bucket("acme.example")).toBe(bucket("acme.example"));
    expect(bucket("acme.example")).toBeGreaterThanOrEqual(0);
    expect(bucket("acme.example")).toBeLessThan(10_000);
  });
  it("changes with the experiment key, so experiments don't share buckets", () => {
    const same = Array.from({ length: 200 }, (_, i) => `c${i}.example`).filter(d => bucket(d) === bucket(d, "other-key")).length;
    expect(same).toBeLessThan(5);
  });
  it("splits companies roughly evenly across the three arms", () => {
    const n: Record<string, number> = {};
    for (let i = 0; i < 6000; i++) { const v = assign(`co${i}.example`); n[v] = (n[v] ?? 0) + 1; }
    for (const v of EXPERIMENT.variants) expect(n[v] / 6000).toBeGreaterThan(0.3);
  });
  it("honours a valid override and ignores a bad one", () => {
    expect(assign("acme.example", "control")).toBe("control");
    expect(EXPERIMENT.variants).toContain(assign("acme.example", "nonsense"));
  });
});

describe("surface decisions", () => {
  it("shows the contextual surface to a hot account on an enterprise page", () => {
    expect(decide(base).show).toBe("contextual_assist");
  });
  it("shows the limit prompt only in its own arm and on the limit", () => {
    expect(decide({ ...base, variant: "limit_prompt", trigger: "hit_query_limit" }).show).toBe("limit_prompt");
    expect(decide({ ...base, variant: "limit_prompt" }).show).toBeNull();
    expect(decide({ ...base, trigger: "hit_query_limit" }).show).toBeNull();
  });
  it("never shows anything in control", () => {
    expect(decide({ ...base, variant: "control" }).show).toBeNull();
  });
  it("keeps cold accounts and personal email on the self-serve path", () => {
    expect(decide({ ...base, tier: "cold" }).reasons[0]).toMatch(/self-serve/);
    expect(decide({ ...base, workEmail: false }).reasons[0]).toMatch(/personal email/);
  });
  it("respects the 7-day shown cap and the 30-day dismissal cap", () => {
    expect(decide({ ...base, shownInLast7Days: true }).show).toBeNull();
    expect(decide({ ...base, dismissedInLast30Days: true }).show).toBeNull();
  });
});

describe("tracking plan", () => {
  it("accepts a planned event with its properties", () => {
    expect(validateEvent({ event: "queries_run", props: { n: 3 } })).toEqual([]);
  });
  it("rejects unknown events and missing properties", () => {
    expect(validateEvent({ event: "clicked_thing" })[0]).toMatch(/unknown event/);
    expect(validateEvent({ event: "meeting_booked", props: { surface: "contextual_assist" } })).toEqual(
      ['meeting_booked needs "variant"', 'meeting_booked needs "slot"']);
  });
});

describe("hand-raise contract", () => {
  const ok = { event_id: "hr_1", occurred_at: "2026-11-27T10:00:00Z", kind: "meeting_booked", account_domain: "acme.example",
    surface: "contextual_assist", variant: "contextual_assist", pql_score: 77, pql_tier: "hot" };
  it("passes a complete payload", () => expect(validate(ok)).toEqual([]));
  it("catches missing fields, bad enums and out-of-range scores", () => {
    const { pql_tier, ...missing } = ok; void pql_tier;
    expect(validate(missing)).toContain("missing pql_tier");
    expect(validate({ ...ok, surface: "popup" })[0]).toMatch(/surface must be one of/);
    expect(validate({ ...ok, pql_score: 140 })).toContain("pql_score above 100");
    expect(validate({ ...ok, pql_score: 7.5 })).toContain("pql_score must be an integer");
  });
});

describe("routing stand-in", () => {
  it("keeps an existing owner", () => expect(route("acme.example", 5000, "Pat Lee").name).toBe("Pat Lee"));
  it("segments by employee count and is stable", () => {
    expect(route("acme.example", 5000).segment).toBe("Enterprise");
    expect(route("acme.example", 500).segment).toBe("Mid-market");
    expect(route("acme.example", 50).segment).toBe("Commercial");
    expect(route("acme.example", 500).name).toBe(route("acme.example", 500).name);
  });
  it("offers weekday slots only", () => {
    const s = slots(new Date("2026-11-27T12:00:00Z"), 3); // a Friday
    expect(s).toHaveLength(3);
    for (const x of s) expect([0, 6]).not.toContain(new Date(x).getUTCDay());
  });
});
