-- SpaceShipIO data-driven fleet loop — Supabase schema
-- Apply: docker exec -i supabase-db psql -U postgres -d postgres < db/schema.sql
create schema if not exists st;

-- Persistent secrets (account token lives here; only ST-BOOT reads it)
create table if not exists st.secrets (
  key        text primary key,
  value      text not null,
  updated_at timestamptz not null default now()
);

-- Reset-detection baseline + bootkeeping
create table if not exists st.meta (
  key        text primary key,
  value      text,
  updated_at timestamptz not null default now()
);

-- One row per callsign (agent). reset_date + needs_register drive idempotent re-registration.
create table if not exists st.agents (
  callsign       text primary key,
  token          text,
  faction        text not null default 'COSMIC',
  headquarters   text,
  system         text,
  reset_date     text,
  needs_register boolean not null default true,
  enabled        boolean not null default true,
  credits        bigint  not null default 0,
  ship_count     int     not null default 0,
  updated_at     timestamptz not null default now()
);

-- Per-ship mission state (replaces the in-memory Mission Control node)
create table if not exists st.ships (
  symbol         text primary key,
  callsign       text references st.agents(callsign) on delete cascade,
  role           text,
  nav_status     text,
  waypoint       text,
  system         text,
  fuel           int,
  fuel_capacity  int,
  cargo_units    int,
  cargo_capacity int,
  mission_state  text not null default 'IDLE',
  target_waypoint text,
  cooldown_until timestamptz,
  last_action    text,
  updated_at     timestamptz not null default now()
);

-- Cached waypoints per system (asteroids, markets, shipyards) — discovered, never hardcoded
create table if not exists st.waypoints (
  symbol      text primary key,
  system      text,
  type        text,
  x int, y int,
  traits      jsonb,
  is_market   boolean not null default false,
  is_shipyard boolean not null default false,
  updated_at  timestamptz not null default now()
);

-- Cached market goods + prices for best-margin sell decisions
create table if not exists st.markets (
  waypoint       text,
  good           text,
  trade_type     text,           -- IMPORT / EXPORT / EXCHANGE
  sell_price     int,
  purchase_price int,
  volume         int,
  updated_at     timestamptz not null default now(),
  primary key (waypoint, good)
);

create index if not exists ships_callsign_idx   on st.ships(callsign);
create index if not exists waypoints_system_idx on st.waypoints(system);
create index if not exists markets_good_idx      on st.markets(good);
