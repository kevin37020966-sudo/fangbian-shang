-- 方便上｜高雄找廁所 Supabase Postgres Schema
-- 請於 Supabase Dashboard -> SQL Editor 執行此腳本

create table if not exists public.toilets (
    id text primary key,
    name text not null,
    address text not null default '',
    city text not null default '高雄市',
    district text not null default '',
    lat double precision not null,
    lng double precision not null,
    grade text,
    toilet_type text,
    is_accessible boolean,
    has_family boolean,
    is_gender_friendly boolean,
    is_24h boolean,
    seat_types text[],
    updated_at timestamptz not null default now()
);

create index if not exists idx_toilets_lat_lng
    on public.toilets (lat, lng);

create index if not exists idx_toilets_district
    on public.toilets (district);

create table if not exists public.reports (
    id uuid primary key default gen_random_uuid(),
    toilet_id text not null references public.toilets(id) on delete cascade,
    category text not null check (category in ('cleanliness', 'tissue', 'out_of_order', 'tag_suggestion')),
    value text not null,
    note text,
    reporter_hash text not null,
    created_at timestamptz not null default now()
);

create index if not exists idx_reports_toilet_created
    on public.reports (toilet_id, created_at desc);

create index if not exists idx_reports_cooldown
    on public.reports (toilet_id, reporter_hash, created_at desc);

-- Row Level Security（建議開啟：公開可讀、匿名可新增回報、只有 service_role 可寫入公廁主表）
alter table public.toilets enable row level security;
alter table public.reports enable row level security;

drop policy if exists "toilets_public_read" on public.toilets;
create policy "toilets_public_read"
    on public.toilets for select
    using (true);

drop policy if exists "reports_public_read" on public.reports;
create policy "reports_public_read"
    on public.reports for select
    using (true);

drop policy if exists "reports_public_insert" on public.reports;
create policy "reports_public_insert"
    on public.reports for insert
    with check (char_length(coalesce(note, '')) <= 120);
