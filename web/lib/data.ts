// What the warehouse published (python -m handraise.pipeline): PQL scores, briefs, the experiment readout.
import { readFileSync } from "node:fs";
import { join } from "node:path";

export interface Account {
  account_id: string; name: string | null; industry: string | null; score: number; tier: "hot" | "warm" | "cold"; reasons: string[];
  employees: number; work_email_users: number; label: boolean; meeting: boolean; opp_amount: number;
  raw_ep: number; raw_pv: number; raw_lh: number; api_keys: number; active_share_7d: number;
}
export interface Brief { account_id: string; headline: string; who: string; what: string; why_now: string[]; opener: string; writer: string }

type AppData = { report: any; accounts: Account[]; briefs: Brief[]; handraise_events: any[] }; // eslint-disable-line

let cache: AppData | null = null;
export function data(): AppData {
  if (!cache) cache = JSON.parse(readFileSync(join(process.cwd(), "..", "data", "out", "app_data.json"), "utf8")) as AppData;
  return cache;
}
export const account = (domain: string) => data().accounts.find(a => a.account_id === domain) ?? null;
export const FREE = new Set(["gmail.com", "outlook.com", "yahoo.com", "icloud.com", "proton.me", "hotmail.com"]);
export const domainOf = (email: string) => email.split("@")[1]?.toLowerCase() ?? "";
