-- Repertoire Live baseline schema.
-- Apply with the Supabase SQL editor before deploying the API changes.
-- The API must use SUPABASE_SECRET_KEY (or legacy service_role where enabled);
-- browser clients never write directly to protected tables.
-- directly to these tables.

begin;

create extension if not exists pgcrypto;
create extension if not exists pg_trgm;

create table if not exists public.artists (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  search_name text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.artists
  add column if not exists search_name text not null default '',
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

create table if not exists public.songs (
  id uuid primary key default gen_random_uuid(),
  artist_id uuid not null references public.artists(id) on delete cascade,
  title text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.songs
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

create table if not exists public.song_requests (
  id uuid primary key default gen_random_uuid(),
  artist_id uuid null references public.artists(id) on delete set null,
  song_id uuid null references public.songs(id) on delete set null,
  artist_name text not null,
  song_title text not null,
  viewer_name text,
  note text,
  source text not null default 'tiktok',
  status text not null default 'open'
    check (status in ('open', 'singing', 'done', 'skipped')),
  votes integer not null default 1 check (votes >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index if not exists artists_name_unique_idx
  on public.artists (lower(btrim(name)));

create unique index if not exists songs_artist_title_unique_idx
  on public.songs (artist_id, lower(btrim(title)));

create index if not exists artists_name_search_idx
  on public.artists using gin (name gin_trgm_ops);

create index if not exists artists_search_name_idx
  on public.artists using gin (search_name gin_trgm_ops);

create index if not exists songs_title_search_idx
  on public.songs using gin (title gin_trgm_ops);

create index if not exists songs_artist_id_idx
  on public.songs (artist_id);

create index if not exists song_requests_status_created_idx
  on public.song_requests (status, created_at desc);

create index if not exists song_requests_active_votes_idx
  on public.song_requests (votes desc, created_at)
  where status in ('open', 'singing');

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists artists_set_updated_at on public.artists;
create trigger artists_set_updated_at
before update on public.artists
for each row execute function public.set_updated_at();

drop trigger if exists songs_set_updated_at on public.songs;
create trigger songs_set_updated_at
before update on public.songs
for each row execute function public.set_updated_at();

drop trigger if exists song_requests_set_updated_at on public.song_requests;
create trigger song_requests_set_updated_at
before update on public.song_requests
for each row execute function public.set_updated_at();

create or replace function public.increment_song_request_votes(
  p_request_id uuid
)
returns setof public.song_requests
language sql
security definer
set search_path = public, pg_temp
as $$
  update public.song_requests
  set votes = votes + 1
  where id = p_request_id
    and status in ('open', 'singing')
  returning *;
$$;

revoke all on function public.increment_song_request_votes(uuid) from public;
revoke all on function public.increment_song_request_votes(uuid) from anon;
revoke all on function public.increment_song_request_votes(uuid) from authenticated;
grant execute on function public.increment_song_request_votes(uuid) to service_role;

alter table public.artists enable row level security;
alter table public.songs enable row level security;
alter table public.song_requests enable row level security;

-- Catalog reads may be served with an anon key if needed. All writes and all
-- request-queue access remain API-only through the service role.
drop policy if exists artists_public_read on public.artists;
create policy artists_public_read
on public.artists for select
to anon, authenticated
using (true);

drop policy if exists songs_public_read on public.songs;
create policy songs_public_read
on public.songs for select
to anon, authenticated
using (true);

commit;
