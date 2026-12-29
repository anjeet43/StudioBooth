-- Run in the Supabase SQL editor.
create table if not exists public.booth_download_expirations (
  object_path text primary key,
  expires_at timestamptz not null
);
alter table public.booth_download_expirations enable row level security;
