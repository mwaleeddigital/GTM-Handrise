import { data } from "@/lib/data";
import Product from "./product";

// Demo personas, picked from the published scores so each one exercises a different path.
export default function Page() {
  const acc = data().accounts;
  const pick = (f: (a: (typeof acc)[number]) => boolean) => acc.find(f)!;
  const intent = pick(a => a.tier === "hot" && a.raw_ep > 0 && !!a.name);
  const limit = pick(a => a.tier !== "cold" && a.raw_lh > 20 && a.account_id !== intent.account_id && !!a.name);
  const cold = pick(a => a.tier === "cold" && !!a.name && a.employees < 100);
  const personas = [
    { email: `maya@${intent.account_id}`, label: `Maya at ${intent.name}`, note: `hot account, ${intent.raw_ep} SSO/admin/security visits` },
    { email: `jon@${limit.account_id}`, label: `Jon at ${limit.name}`, note: `${limit.tier} account, hits the query limit` },
    { email: `ana@${cold.account_id}`, label: `Ana at ${cold.name}`, note: "cold account: self-serve path only" },
    { email: "sam@gmail.com", label: "Sam on Gmail", note: "personal email: no company to route" },
  ];
  return <Product personas={personas} />;
}
