-- Additive only. Run in Supabase SQL Editor. Server-side service role required.
create table if not exists public.coffee_catalog_v2 (name text primary key, profile jsonb not null);
create table if not exists public.roast_batches_v2 (id uuid primary key, created_at timestamptz not null default now(), profile jsonb not null);
alter table public.coffee_catalog_v2 enable row level security;
alter table public.roast_batches_v2 enable row level security;
revoke all on public.coffee_catalog_v2, public.roast_batches_v2 from anon, authenticated;
grant select, insert, update, delete on public.coffee_catalog_v2, public.roast_batches_v2 to service_role;
