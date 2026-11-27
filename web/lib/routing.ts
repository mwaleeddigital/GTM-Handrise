// A stand-in for the router Revenue Operations owns (Default, Chili Piper or their own). Growth sends the context;
// the router picks the owner. Here: an existing account owner wins, otherwise segment by employees, then round robin.
export interface Owner { name: string; segment: string; reason: string }

const TEAM = {
  Enterprise: ["Dana Whitfield", "Ravi Menon"],
  "Mid-market": ["Sofia Lindqvist", "Marcus Osei", "Hana Park"],
  Commercial: ["Leo Duarte", "Ines Moreau"],
} as const;

export function segmentOf(employees: number): keyof typeof TEAM {
  return employees >= 2000 ? "Enterprise" : employees >= 200 ? "Mid-market" : "Commercial";
}

export function route(domain: string, employees: number, existingOwner?: string | null): Owner {
  const seg = segmentOf(employees);
  if (existingOwner) return { name: existingOwner, segment: seg, reason: "account already has an owner in Salesforce" };
  let h = 0;
  for (const ch of domain) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const reps = TEAM[seg];
  return { name: reps[h % reps.length], segment: seg, reason: `${seg} by employee count (${employees.toLocaleString("en-US")}), round robin in the segment` };
}

export function slots(now: Date, n = 3): string[] {
  const out: string[] = [];
  const d = new Date(now);
  const hours = [10, 14, 11, 15];
  while (out.length < n) {
    d.setUTCDate(d.getUTCDate() + 1);
    if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
    const s = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), hours[out.length % hours.length] + 5, 0));
    out.push(s.toISOString());
  }
  return out;
}
