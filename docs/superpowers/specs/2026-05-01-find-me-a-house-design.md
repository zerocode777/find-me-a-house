u# find-me-a-house — Design Document

**Date:** 2026-05-01
**Status:** Approved (awaiting spec review)
**Owner:** Niko

## 1. Purpose

A personal real estate aggregation and reporting application for purchase ("prodaja") listings in Primorsko-goranska županija (PGŽ), Croatia, with priority for the City of Rijeka.

The app aggregates listings from multiple Croatian real estate sources, normalizes them into a single canonical schema, deduplicates the same property listed across sites, and surfaces matches against detailed user-defined filters via a local web dashboard. Runs on the user's Windows machine; no cloud hosting.

## 2. Scope

### In scope (v1)

- Daily background scrape of nine target sources (see §4).
- Manual on-demand "Refresh now" trigger from dashboard.
- Normalization to canonical `Listing` schema across heterogeneous source formats.
- Soft deduplication: group same listings from multiple sources into one card with all source links.
- Local web dashboard at `localhost:4567` with detailed filtering, list view, map view, detail modal.
- Image caching (download first 5 photos per listing, resize to 1024px max-width).
- Workflow state per listing: favorited / contacted / rejected / unseen / notes.
- Saved filter presets.
- Price drop tracker: highlight listings whose price decreased since first seen.
- Map view (Leaflet + OpenStreetMap, no API key).
- Neighborhood price stats: median €/m² per Rijeka kvart and per PGŽ town.

### Out of scope (v1, by explicit decision)

- Facebook group scraping (rejected: high effort, account ban risk, fragile).
- Rental listings ("najam") — buy-only.
- Telegram / email / push notifications — dashboard-only delivery.
- CSV / Excel export.
- Cloud hosting; remote access; multi-user; auth (binds to `127.0.0.1`).
- Mobile app.
- ML-based duplicate detection (heuristic fingerprint only).

## 3. User Decisions Locked

| # | Decision | Choice |
|---|---|---|
| 1 | Delivery channel | Local web dashboard only |
| 2 | Hosting | Local Windows machine (runs when on) |
| 3 | Sources | Tier 1 + Tier 2; no Facebook |
| 4 | Buy or rent | Buy only |
| 5 | Filter dimensions | All proposed (see §6) |
| 6 | Dedup strategy | Soft dedup (group, show all sources) |
| 7 | Image handling | Download & cache first 5 photos, resize to 1024px |
| 8 | Scrape cadence | Once per day (08:00) + on-demand refresh button |
| 9 | Bonus features | Price drop tracker (A), Map view (B), Neighborhood stats (D); skip CSV (C) |
| 10 | Tech stack | Python (httpx, BeautifulSoup, Playwright, FastAPI) + React/Vite/TypeScript |
| 11 | Architecture | Decoupled: scraper (Windows Scheduled Task) + dashboard (FastAPI on `localhost:4567`) sharing one SQLite DB |
| 12 | Ports | Dashboard `4567`; scraper refresh endpoint `4568` |

## 4. Target Sources

**Tier 1 (high-value, public, structured):**

1. Njuškalo — `njuskalo.hr`
2. Index Oglasi — `oglasi.index.hr`
3. Crozilla Nekretnine — `crozilla-nekretnine.com`
4. Plavi Oglasnik — `plavioglasnik.hr`

**Tier 2 (niche / local PGŽ agencies):**

5. Burza Nekretnina — `burza-nekretnina.com`
6. Nekretnine.hr — `nekretnine.hr` (aggregator)
7. Spatium Nekretnine
8. Dux Nekretnine
9. Dogma Nekretnine

Adding new sources later requires only one new file under `scraper/sources/<site>.py` plus a fixture-based test.

## 5. Architecture

### 5.1 Process Topology

Two independent processes share a single SQLite database:

- **Scraper service** — runs as Windows Scheduled Task `FindMeAHouse-DailyScrape` (daily 08:00; missed runs trigger on next boot). Also runs a small HTTP server on `localhost:4568` to receive on-demand refresh requests from the dashboard.
- **Dashboard service** — FastAPI process on `localhost:4567`, launched manually (and optionally on user login). Serves both the JSON API and the built React static files. Reads/writes the same SQLite DB.

Failure isolation: scraper crash never affects dashboard, and vice versa.

### 5.2 Scraper Pipeline

```
[Scheduler]
    ↓
[Source Adapter (per site)]  →  [RawListing]  →  [Normalizer]  →  [Dedup]  →  [Image Fetcher]  →  [DB write]
                                                                                                    ↓
                                                                                          [scrape_run audit log]
```

Each adapter implements the `SourceAdapter` ABC:

```python
class SourceAdapter:
    site_id: str
    def list_search_urls(self, region_filter) -> list[str]: ...
    def fetch_listing_urls(self, search_url) -> list[str]: ...   # paginated
    def fetch_listing(self, url) -> RawListing: ...
    def parse(self, html: str, url: str) -> RawListing: ...      # pure, testable
```

Adapters output a common `RawListing` Pydantic model — this is the "common denominator" across sources. Each is wrapped in its own try/except: one adapter failing never aborts the rest of the run.

### 5.3 Fetching Strategy

Per site, picked from cheapest workable option:

- **Static HTML** (`httpx` + `BeautifulSoup`) — preferred. Used for Plavi Oglasnik, Crozilla, agency sites.
- **JSON API** (`httpx`, parse JSON) — when discoverable (e.g. Njuškalo's listing endpoints often return JSON).
- **Headless browser** (`Playwright` + Chromium) — last resort for JS-heavy or Cloudflare-protected sites.

### 5.4 Politeness Controls (shared HTTP client)

- Per-host rate limit: 1 request per 2–4 s (random jitter). Njuškalo gets 4–6 s.
- Rotating User-Agent from a pool of real browser strings.
- Honors `Retry-After` headers on 429s.
- Hard ceiling: 500 requests per source per run.
- Sites that explicitly issue takedowns or hard-block are dropped.

### 5.5 Normalization

`scraper/normalize.py` converts each `RawListing` into the canonical `Listing` schema. Handles:

- **Currency**: convert any HRK prices to EUR at fixed 7.5345 rate.
- **Rooms**: parse "2-soban", "2.5", "2 + 1", "garsonijera" → float (studio = 1.0).
- **Floor**: parse "prizemlje", "visoko prizemlje", "suteren", "1. kat", "potkrovlje" → int with sentinels (-2 = basement, -1 = high ground, 0 = ground, 1+ = numbered) plus orthogonal `is_attic` boolean.
- **Neighborhood**: match against curated kvart list (`scraper/reference/kvarts.yaml`); unmatched values stored verbatim.
- **Heating, condition**: keyword matching against `synonyms.yaml`.
- **HTML stripping**, whitespace normalization.
- **Geocoding**: address → lat/lon via Nominatim, results cached in `data/geocode_cache.json`.

`raw_data` (the verbatim scraped JSON/HTML extract) is preserved on every `listing_source` row, so future normalizer improvements can be re-applied without re-scraping (`scraper --repair` flag).

### 5.6 Soft Deduplication

A canonical `listing` may have 1+ `listing_source` rows. After normalization, before write:

- **Fingerprint**: `(rounded_lat_3dp, rounded_lon_3dp, area_m2 ±5%, rooms exact, price_eur ±5%)`.
- **Fallback fingerprint** (when coordinates missing): `(municipality, neighborhood, area_m2, rooms, price)`.
- **Match** → attach as new `listing_source` row to existing canonical `listing`. Update `last_seen_at`. Append to `price_history` if price differs.
- **No match** → create new canonical `listing`.

Every merge is logged with the matching fingerprint values; the dashboard exposes manual unmerge / merge buttons for corrections.

**Honest limitation**: the heuristic produces both false negatives (rare missed merges → 2 cards for same property) and false positives (rare wrongful merges). False negatives are tolerable; false positives are surfaced through manual unmerge.

### 5.7 Image Fetching

- Triggered per **canonical listing** (deduped, not per source).
- First source's image set wins; later sources don't replace.
- First 5 images downloaded in async pool, resized to max-width 1024 px (preserving aspect ratio), saved as JPEG quality 85.
- Stored at `data/images/<listing_id>/<sequence>.jpg` (1..5).
- Per-image failures logged to `scrape_run.error_message` but never fail the listing.
- Re-fetched on next run if local file missing (resilience).

## 6. Data Model (SQLite)

### `listing` — canonical, normalized property

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| title | TEXT | |
| description | TEXT | |
| price_eur | INTEGER | |
| area_m2 | REAL | living area |
| lot_m2 | REAL NULL | for houses |
| rooms | REAL | float (1.0, 1.5, 2.0…) |
| bedrooms | INTEGER NULL | |
| property_type | TEXT | enum: apartment, house, studio, land, commercial, vacation_home |
| municipality | TEXT | e.g. "Rijeka", "Opatija" |
| neighborhood | TEXT NULL | e.g. "Trsat" — kvart for Rijeka |
| latitude | REAL NULL | |
| longitude | REAL NULL | |
| year_built | INTEGER NULL | |
| condition | TEXT | enum: new_build, renovated, good, needs_renovation, unknown |
| floor | INTEGER NULL | sentinels: -2=basement, -1=high ground, 0=ground, 1+=numbered |
| total_floors | INTEGER NULL | |
| is_attic | BOOLEAN | orthogonal to floor |
| energy_class | TEXT | enum: A+, A, B, C, D, E, F, G, unknown |
| heating | TEXT | enum: central, gas, electric, etažno, heat_pump, none, unknown |
| amenities | JSON | array of: sea_view, balcony, terrace, garden, parking, garage, elevator, ac, pool |
| listed_by | TEXT | enum: private, agency, unknown |
| agency_name | TEXT NULL | |
| first_seen_at | TIMESTAMP | |
| last_seen_at | TIMESTAMP | |
| status | TEXT | enum: active, removed |

### `listing_source` — per-site listing pointing to canonical

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| listing_id | UUID | FK → listing.id |
| source_site | TEXT | enum: njuskalo, index_oglasi, crozilla, plavi_oglasnik, burza, nekretnine_hr, spatium, dux, dogma |
| source_url | TEXT UNIQUE | |
| source_listing_id | TEXT | site's own ID, when discoverable |
| raw_data | JSON | verbatim scrape; never deleted |
| first_seen_at | TIMESTAMP | |
| last_seen_at | TIMESTAMP | |

### `price_history` — append-only price log

| Column | Type |
|---|---|
| id | UUID PK |
| listing_id | UUID FK |
| price_eur | INTEGER |
| observed_at | TIMESTAMP |

### `image` — local image cache

| Column | Type |
|---|---|
| id | UUID PK |
| listing_id | UUID FK |
| source_url | TEXT |
| local_path | TEXT |
| sequence | INTEGER (1..5) |
| downloaded_at | TIMESTAMP |

### `user_action` — workflow state per listing

| Column | Type | Notes |
|---|---|---|
| listing_id | UUID PK FK | one row per listing (1:1) |
| is_favorited | BOOLEAN | default false |
| is_contacted | BOOLEAN | default false |
| is_rejected | BOOLEAN | default false |
| is_seen | BOOLEAN | default false; set true on detail-modal open |
| notes | TEXT | |
| last_viewed_at | TIMESTAMP NULL | |

### `filter_preset` — saved filter configs

| Column | Type |
|---|---|
| id | UUID PK |
| name | TEXT |
| filter_json | JSON |
| created_at | TIMESTAMP |

A "Default" preset always exists; persists last-used filter state.

### `scrape_run` — audit log

| Column | Type |
|---|---|
| id | UUID PK |
| source_site | TEXT |
| started_at | TIMESTAMP |
| completed_at | TIMESTAMP NULL |
| status | TEXT (success, partial, failed, running) |
| listings_found | INTEGER |
| listings_new | INTEGER |
| error_message | TEXT NULL |

## 7. Filter Dimensions (all in v1)

**Property basics:** type, price (min/max), area_m2 (min/max), lot_m2 (min/max), rooms (min/max), bedrooms (min/max).

**Location:** municipality (multi-select from PGŽ list), neighborhood (multi-select from Rijeka kvart list); **Rijeka priority** is enforced by default sort `ORDER BY (municipality = 'Rijeka') DESC, first_seen_at DESC`.

**Building & condition:** year_built (min/max), condition (multi-select), floor (min/max incl. sentinels), energy_class (multi-select), heating (multi-select).

**Amenities:** sea_view, balcony, terrace, garden, parking, garage, elevator, ac, pool — multi-select with AND/OR mode.

**Listing meta:** posted within last N days, price_per_m2 (min/max, derived), listed_by (private/agency/both), exclude_keywords (free-text list, applied to title + description).

Filters are stored as JSON; the API translates them into parameterized SQL `WHERE` clauses against `listing` joined with `user_action` and `listing_source`.

## 8. Dashboard Architecture

### 8.1 Backend API (`dashboard/api/`, FastAPI)

```
GET    /api/listings?filter=<json>     paginated, server-side filtered
GET    /api/listings/{id}              full detail incl. all sources + images + price history
POST   /api/listings/{id}/action       toggle favorited/contacted/rejected, edit notes
POST   /api/listings/{id}/seen         mark as viewed
POST   /api/listings/{id}/merge        manual merge another listing into this one
POST   /api/listings/{id}/unmerge      split off a listing_source into its own canonical listing

GET    /api/filters                    list saved presets
POST   /api/filters                    save new preset
PUT    /api/filters/{id}               update
DELETE /api/filters/{id}               delete

GET    /api/stats/neighborhoods        median €/m² per kvart + per PGŽ town (cached 1h)
GET    /api/scrape-status              last run per source + error counts
POST   /api/scrape/refresh             proxies to scraper at localhost:4568
POST   /api/scrape/cancel              cancels an in-flight scrape run

GET    /images/<listing_id>/<n>.jpg    serves cached image files (n = image.sequence 1..5)
```

Filter engine: JSON `Filter` model → SQL `WHERE` with parameterized values (no string concat). Pagination via cursor (last `first_seen_at` + `id`).

### 8.2 Frontend (`dashboard/web/`, React + Vite + TypeScript)

Built once with `npm run build`; FastAPI serves the resulting `dist/` as static files at `/`.

**Three views:**

1. **List view** (home): filter sidebar (every dimension); result grid of cards. Card shows 1st photo, title, price (with ↓ badge if dropped), area, rooms, location, source-site icons (badges if multi-sourced), workflow buttons (★ ✉ ✕), unseen indicator. Click → detail modal.
2. **Map view**: Leaflet + OpenStreetMap. Markers colored by €/m² (green = below median, red = above). Filter sidebar shared with list view. Click → mini-card overlay → "open detail."
3. **Detail modal**: full description, photo gallery (5 cached images, full-size on click), all source links side-by-side, price history sparkline, notes editor, action buttons.

**Saved presets:** dropdown above the filter sidebar, with "Default" auto-tracking last filter state.

**Refresh now button:** calls `POST /api/scrape/refresh`; dashboard polls `/api/scrape-status` every 3 s while running, shows live progress per-source. Cancel button available for stuck runs.

**Honest limitation — geocoding accuracy**: the map uses Nominatim with cached results; many listings will land at the kvart's centroid rather than the exact address. Adequate for "where is this generally?" but not "is it this exact building?"

### 8.3 Unseen Tracking

A listing is "unseen" if `user_action.is_seen = false`. New listings are inserted with no `user_action` row (treated as unseen). Opening the detail modal POSTs `/seen`, creating/updating `user_action`. Sidebar shows unseen count: "12 unseen". This replaces the "daily push" — opening the dashboard makes new listings obvious.

## 9. Directory Layout

```
find-me-a-house/
├── README.md
├── pyproject.toml             # uv-managed
├── .env                       # ports, paths (gitignored)
├── data/
│   ├── findmeahouse.db
│   ├── images/<listing_id>/   # cached photos
│   ├── geocode_cache.json
│   ├── config.json            # runtime user config
│   ├── logs/                  # daily-rotated log files (14-day retention)
│   └── backups/<timestamp>/   # weekly snapshots (last 7 retained)
├── scraper/
│   ├── __init__.py
│   ├── main.py                # CLI entrypoint
│   ├── server.py              # HTTP server on :4568
│   ├── http_client.py         # rate-limited polite wrapper
│   ├── normalize.py
│   ├── dedup.py
│   ├── images.py
│   ├── sources/
│   │   ├── base.py            # SourceAdapter ABC
│   │   ├── njuskalo.py
│   │   ├── index_oglasi.py
│   │   ├── crozilla.py
│   │   ├── plavi_oglasnik.py
│   │   ├── burza.py
│   │   ├── nekretnine_hr.py
│   │   ├── spatium.py
│   │   ├── dux.py
│   │   └── dogma.py
│   └── reference/
│       ├── kvarts.yaml
│       ├── municipalities.yaml
│       ├── synonyms.yaml
│       └── user_agents.txt
├── dashboard/
│   ├── api/
│   │   ├── main.py            # FastAPI app
│   │   ├── routes/
│   │   ├── filters.py
│   │   ├── stats.py
│   │   └── models.py          # SQLAlchemy
│   └── web/
│       ├── package.json
│       ├── src/
│       └── dist/              # built static (served by FastAPI)
├── shared/
│   ├── schema.py              # Pydantic: RawListing, Listing, Filter
│   └── db.py                  # SQLAlchemy engine + sessionmaker
├── scripts/
│   ├── install_task.ps1
│   ├── uninstall_task.ps1
│   ├── start_dashboard.ps1
│   └── backup.ps1
└── tests/
    ├── fixtures/<site>/       # captured HTML + expected JSON
    ├── test_normalize.py
    ├── test_dedup.py
    ├── test_filters.py
    └── sources/test_<site>.py
```

## 10. Configuration

- `.env` — ports (4567, 4568), data path, scrape time-of-day, source enable/disable flags.
- `data/config.json` — runtime user config editable from dashboard (default preset, scrape schedule, rate-limit overrides).

## 11. Setup Flow

1. `uv sync` — install Python deps.
2. `cd dashboard/web && npm install && npm run build` — build frontend once.
3. `playwright install chromium` — for sites that require it.
4. `.\scripts\install_task.ps1` — register `FindMeAHouse-DailyScrape` Windows Scheduled Task (daily 08:00, runs at next boot if missed; runs as user, no admin required).
5. `.\scripts\start_dashboard.ps1` — start dashboard on `localhost:4567`. Optionally added to user startup.

## 12. Testing Strategy

- **Unit tests** (no network): `tests/test_normalize.py`, `tests/test_dedup.py`, `tests/test_filters.py`, plus one parser test per adapter under `tests/sources/`.
- **Fixtures**: real captured HTML stored in `tests/fixtures/<site>/sample_listing.html`; parser tests run `adapter.parse(html)` against them and assert expected `RawListing`.
- **Live smoke**: manual `python -m scraper --source njuskalo --max-pages 1 --dry-run` — never in CI.
- **Verification per global CLAUDE.md**: `ruff check . --fix && ruff format . && pyright && pytest tests/ -v`.

## 13. Error Handling & Recovery

- Each source wrapped in `try/except`; failures isolated and logged to `scrape_run`.
- Dashboard banner surfaces broken adapters: "⚠ Njuškalo adapter failed in last run."
- DB writes wrapped in transactions; partial-listing failures roll back cleanly.
- Image download failures don't fail the listing; retried on next run.
- Dashboard handles missing images (placeholder) and missing geocode (listing in list view, absent from map).
- `python -m scraper --repair` re-runs normalization against stored `raw_data` for all listings — used after parser improvements without re-scraping.
- `scripts/backup.ps1` snapshots `data/findmeahouse.db` + `data/images/` weekly; last 7 retained.

## 14. Honest Caveats

- Sites *will* break their HTML. Expect ~30 min/quarter to fix one or two adapters; fixture-based tests speed this up.
- Some sites may serve different HTML to "bot-looking" requests (Cloudflare etc.). Fallback path: switch that site to Playwright; if still hard-blocked, drop from source list.
- Geocoding via Nominatim has rate limits (~1 req/s); local cache absorbs almost all of that, but the *first* full scrape will be slow.
- Dedup heuristic is not perfect — false negatives (rare missed merges) and false positives (rare wrongful merges) both occur. Manual merge/unmerge UI mitigates.
- Most sites' `robots.txt` technically disallows scraping listings. We are respectful (polite rate limits, low volume) but functionally we crawl. If any site issues a takedown, we comply and drop them.
- This is a personal-use tool, not a commercial product. No SLA, no auth, no remote access.

## 15. Tech Stack Summary

| Layer | Technology |
|---|---|
| Language | Python 3.12+ (scraper + API), TypeScript (frontend) |
| Package mgr | `uv` (Python), `npm` (frontend) |
| HTTP scraping | `httpx` |
| HTML parsing | `BeautifulSoup4` |
| JS rendering | `Playwright` (Chromium) |
| ORM | `SQLAlchemy` 2.x |
| Schema models | `Pydantic` v2 |
| Database | `SQLite` (single file) |
| API framework | `FastAPI` |
| Frontend framework | `React` 18 + `Vite` |
| Map | `Leaflet` + OpenStreetMap |
| Image processing | `Pillow` |
| Scheduler | Windows Task Scheduler |
| Linting | `ruff` |
| Type-checking | `pyright` |
| Tests | `pytest` |

## 16. Ports

| Service | Port | Bind |
|---|---|---|
| Dashboard | 4567 | 127.0.0.1 |
| Scraper refresh endpoint | 4568 | 127.0.0.1 |

Both bind exclusively to loopback — no external network exposure.

## 17. Out of Scope (Explicit)

- Rental listings.
- Facebook scraping.
- Telegram / email / push notifications.
- CSV / Excel export.
- Auth, multi-user, remote access.
- Mobile app.
- ML-based dedup.
- Cloud hosting.
