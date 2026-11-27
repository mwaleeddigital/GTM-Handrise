// Experiment assignment, the way Eppo and most in-house platforms do it: hash the experiment key with the subject and
// bucket the result. The subject is the company domain, so everyone at a company sees the same variant, and the
// answer never changes between requests or servers.
import { createHash } from "node:crypto";

export const EXPERIMENT = { key: "sales-assist-2026-q4", variants: ["control", "limit_prompt", "contextual_assist"] as const };
export type Variant = (typeof EXPERIMENT.variants)[number];

export function bucket(subject: string, key = EXPERIMENT.key): number {
  const h = createHash("sha256").update(`${key}:${subject}`).digest();
  return h.readUInt32BE(0) % 10_000;
}

export function assign(companyDomain: string, override?: string | null): Variant {
  if (override && (EXPERIMENT.variants as readonly string[]).includes(override)) return override as Variant;
  return EXPERIMENT.variants[Math.floor((bucket(companyDomain) / 10_000) * EXPERIMENT.variants.length)];
}
