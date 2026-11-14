-- GridTrust lake schema (D-36, owner p2). Idempotent: run by gridtrust.db.migrate().
-- bronze = files as received (bytes stay on disk under data/lake/bronze/, rows here index them)
-- silver = every source normalised to one Observation shape, plus the source registry
-- gold   = engine output: discrepancies, decisions (append-only, hash-chained), trust snapshots
create extension if not exists postgis;
create schema if not exists bronze;
create schema if not exists silver;
create schema if not exists gold;

create table if not exists bronze.files (
    id           bigserial primary key,
    source_id    text not null,
    uri          text not null unique,
    sha256       text not null,
    bytes        bigint not null,
    content_type text,
    received_at  timestamptz not null default now()
);

create table if not exists silver.sources (
    id               text primary key,
    kind             text not null,
    label            text not null,
    synthetic        boolean not null,
    prior            double precision not null check (prior > 0 and prior < 1),
    alpha0           double precision not null,
    beta0            double precision not null,
    alpha            double precision not null,
    beta             double precision not null,
    half_life_days   double precision not null,
    position_sigma_m double precision,
    lineage_rule     text,
    n_decisions      integer not null default 0,
    updated_at       timestamptz not null default now()
);

create sequence if not exists silver.observation_seq;

create table if not exists silver.observations (
    id                   text primary key,
    source_id            text not null references silver.sources(id),
    lineage_id           text not null,
    observed_at          timestamptz not null,
    ingested_at          timestamptz not null default now(),
    target_asset_id      text,
    geom                 geometry(Geometry, 4326),
    claim                text not null check (claim in ('exists','absent','position','attribute','connectivity')),
    value                jsonb not null default '{}'::jsonb,
    extractor_confidence double precision not null check (extractor_confidence between 0 and 1),
    position_sigma_m     double precision check (position_sigma_m > 0),
    status               text not null default 'active' check (status in ('active','accepted','refuted')),
    raw_ref              jsonb not null
);
create index if not exists observations_asset_idx on silver.observations (target_asset_id);
create index if not exists observations_source_idx on silver.observations (source_id);
create index if not exists observations_geom_idx on silver.observations using gist (geom);

create table if not exists gold.discrepancies (
    id              text primary key,
    kind            text not null,
    asset_id        text,
    zone_id         text,
    proposed_change jsonb,
    supporting      text[] not null default '{}',
    contradicting   text[] not null default '{}',
    confidence      double precision not null,
    lane            text not null check (lane in ('batch','desk','field')),
    status          text not null default 'open',
    impact_clients  integer not null default 0,
    updated_at      timestamptz not null default now()
);

create table if not exists gold.decisions (
    seq            bigserial primary key,
    id             text not null unique,
    discrepancy_id text not null,
    actor          text not null,
    role           text not null check (role in ('reviewer','field')),
    outcome        text not null check (outcome in ('approve','reject','field_check')),
    method         text not null check (method in ('desk','field')),
    note           text not null default '',
    ts             timestamptz not null,
    ts_text        text not null,
    prev_hash      text not null,
    hash           text not null unique
);

-- Audit log is append-only: the database refuses UPDATE, DELETE and TRUNCATE.
create or replace function gold.forbid_change() returns trigger language plpgsql as $$
begin
    raise exception 'gold.decisions is append-only';
end $$;
drop trigger if exists decisions_append_only on gold.decisions;
create trigger decisions_append_only before update or delete on gold.decisions
    for each row execute function gold.forbid_change();
drop trigger if exists decisions_no_truncate on gold.decisions;
create trigger decisions_no_truncate before truncate on gold.decisions
    for each statement execute function gold.forbid_change();

create table if not exists gold.trust_snapshots (
    id            bigserial primary key,
    ts            timestamptz not null default now(),
    avg_trust     double precision,
    zones_by_band jsonb not null default '{}'::jsonb,
    detail        jsonb not null default '{}'::jsonb
);

create table if not exists gold.events (
    id            bigserial primary key,
    ts            timestamptz not null default now(),
    type          text not null check (type in ('decision','observation','rescore')),
    text          text not null,
    assets_changed integer not null default 0
);
