// The product's Postgres. PGlite is real Postgres compiled to WebAssembly, so the app runs with no database server;
// point DATABASE_URL at a managed Postgres and swap this module for a pg Pool in production.
import { PGlite } from "@electric-sql/pglite";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const DIR = process.env.PGLITE_DIR ?? join(process.cwd(), "..", "data", "pglite");

const SCHEMA = `
create table if not exists events (
  id bigserial primary key, ts timestamptz not null default now(), user_email text not null, account_domain text,
  event text not null, props jsonb not null default '{}'::jsonb
);
create index if not exists events_user_event on events (user_email, event, ts desc);
create table if not exists rejected_events (id bigserial primary key, ts timestamptz not null default now(), body jsonb, errors text[]);
create table if not exists handraise_outbox (
  id bigserial primary key, created_at timestamptz not null default now(), payload jsonb not null,
  status text not null default 'pending', errors text[]
);
`;

const g = globalThis as unknown as { __pg?: Promise<PGlite> };

export function db(): Promise<PGlite> {
  if (!g.__pg) {
    g.__pg = (async () => {
      mkdirSync(DIR, { recursive: true });
      const pg = await PGlite.create(DIR);
      await pg.exec(SCHEMA);
      return pg;
    })();
  }
  return g.__pg;
}
