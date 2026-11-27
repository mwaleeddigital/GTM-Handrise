// The hand-raise payload Growth sends to the routing webhook RevOps runs, checked against the shared contract in
// contracts/handraise.schema.json before it leaves.
import { readFileSync } from "node:fs";
import { join } from "node:path";

const schema = JSON.parse(readFileSync(join(process.cwd(), "..", "contracts", "handraise.schema.json"), "utf8"));

export function validate(p: Record<string, unknown>): string[] {
  const errs: string[] = schema.required.filter((k: string) => p[k] === undefined).map((k: string) => `missing ${k}`);
  for (const [k, spec] of Object.entries(schema.properties as Record<string, { enum?: unknown[]; type?: string; minimum?: number; maximum?: number }>)) {
    if (p[k] === undefined) continue;
    if (spec.enum && !spec.enum.includes(p[k])) errs.push(`${k} must be one of ${spec.enum.join(", ")}`);
    if (spec.type === "integer" && !Number.isInteger(p[k])) errs.push(`${k} must be an integer`);
    if (spec.minimum !== undefined && (p[k] as number) < spec.minimum) errs.push(`${k} below ${spec.minimum}`);
    if (spec.maximum !== undefined && (p[k] as number) > spec.maximum) errs.push(`${k} above ${spec.maximum}`);
  }
  return errs;
}
