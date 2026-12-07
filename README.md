# SpaceShipIO

Automated, **reset-resilient** game loop for [SpaceTraders.io](https://spacetraders.io) v2, running on **n8n + Supabase**.

> Rebuilt 2026-06-28. The old design (54 forked workflows, hand-pasted per-reset tokens, hardcoded waypoints) earned ₡0 because the game **resets weekly (Sun 13:00 UTC)** and the loop ran on dead tokens. This version re-registers itself automatically after every reset and is data-driven — no hardcoded tokens or waypoints.

## How it works

All fleet state lives in the Supabase Postgres schema **`st`** (see [`db/schema.sql`](db/schema.sql)). Each workflow is `trigger → Postgres read → one Code node (calls the SpaceTraders API) → Postgres write`. Agent tokens are injected per-row from the DB, so there are **no per-agent credentials**.

| Workflow | Trigger | Purpose |
|----------|---------|---------|
| **ST-BOOT** | webhook `/webhook/st-boot`, Sun 13:05 UTC cron, manual | Idempotent (re)registration. Reads the **persistent account token** from `st.secrets`, `POST /v2/register` for any callsign whose stored `reset_date` ≠ current, seeds `st.agents` + `st.ships`. |
| **ST-LOOP** | every 30 s | The earner. Per-ship mine→haul→sell state machine: mine at the engineered asteroid, auto-discover which market buys each good (cached in `st.markets`), haul, sell, refuel, repeat. Self-heals on token-reset errors. |
| **ST-WATCH** | every 5 min | Detects a reset (`GET /v2/` `resetDate` vs `st.meta`) and triggers ST-BOOT. Replaces the old ST-09 Reset Watcher. |
| ST-06 Notifier / ST-00 Error Handler | webhook / on-error | Telegram alerts (reused from the old build). |

### The reset story
SpaceTraders wipes everything weekly. **ST-WATCH** notices the new `resetDate` within ~5 min → calls **ST-BOOT** → ST-BOOT re-registers every enabled callsign from the persistent account token and reseeds the DB → **ST-LOOP** resumes. Zero manual steps. (A Sun 13:05 UTC cron is a backstop, and any agent API call that returns a reset/subject error flags `needs_register` for self-heal.)

## Credentials / secrets
- **Persistent account token** (survives resets; `sub:"account-token"`) lives in `st.secrets`, key `account_token`. It is used **only** for `POST /v2/register`.
- n8n Postgres credential: `SpaceShip Supabase DB` (`spaceshipdb01`) → `192.168.40.15:54322`.
- Stale per-reset agent tokens are **not** kept in the repo (`tokens.txt`, `.token_*`, `.env` are gitignored/blanked).

## Operating it
```sql
-- scale up: enable more callsigns (then ST-WATCH/ST-BOOT register them next reset)
update st.agents set enabled = true where callsign in ('HERMES-CHARLIE','HERMES-DELTA');
-- check earnings
select callsign, credits, ship_count from st.agents where enabled;
select symbol, mission_state, waypoint, cargo_units, last_action from st.ships;
```
Re-apply schema: `docker exec -i supabase-db psql -U postgres -d postgres < db/schema.sql`

## Roadmap (not yet built)
- **ST-CONTRACTS** — accept best contract, deliver matching cargo, fulfill, negotiate next (major income).
- **ST-FLEET** — buy mining drones when flush, fleet-wide refuel/repair.
- **ST-DASH** — periodic Telegram summary (credits / ships / contracts).

MIT
