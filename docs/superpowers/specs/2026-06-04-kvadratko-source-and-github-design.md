# Design: kvadratko.hr Source Adapter + GitHub Repo

**Date:** 2026-06-04  
**Status:** Approved

---

## Scope

Two independent tasks:

1. Add `kvadratko.hr` as a scraper source across all relevant layers.
2. Create a public GitHub repository and push the project.

---

## Task 1: kvadratko.hr Source Adapter

### Touch points

| File | Change |
|---|---|
| `shared/schema.py` | Add `KVADRATKO = "kvadratko"` to `SourceSite` enum |
| `scraper/sources/kvadratko.py` | New `KvadratkoAdapter` — HTTPX-based |
| `scraper/main.py` | Import + append to `HTTPX_ADAPTER_CLASSES` |
| `dashboard/web/src/reference.ts` | Add `{ value: "kvadratko", label: "Kvadratko" }` to `SOURCES` |

### Adapter design

- **Fetcher:** HTTPX (plain HTML). Switch to Playwright only if bot protection is discovered during testing.
- **Pattern:** Identical to `CrozillaAdapter` — `list_search_urls()` → `fetch_listing_urls()` (paginated) → `fetch_listing()` → `parse()`.
- **Search scope:** PGŽ region buy listings (apartments, houses, land, commercial) for both Rijeka and the wider Primorsko-goranska county — same geographic scope as all other adapters.
- **Search URL patterns:** Determined by live inspection of kvadratko.hr before writing the adapter. The adapter file will contain module-level `BASE` and `SEARCH_PATHS` constants following the existing convention.
- **Listing ID extraction:** Regex on the detail URL, same as other adapters.
- **RawListing fields:** Populate all fields available from the site's detail page HTML. Fields not present on the site are left `None`.

### What "everywhere" means

- Backend schema (`SourceSite` enum) — the canonical identifier used in the DB and API.
- Scraper pipeline registration — so the adapter runs with `--once` and `--source kvadratko`.
- Frontend source filter dropdown (`reference.ts`) — so users can filter by this source in the dashboard.

---

## Task 2: GitHub Repository

- **Visibility:** Public
- **Name:** `find-me-a-house`
- **Command:** `gh repo create find-me-a-house --public --source=. --remote=origin --push`
- Pushes the current branch (`feat/phase-1-foundation`) to the new remote.
- No branch renaming or force-push to `main`/`master` — the repo's default branch will be whatever GitHub sets on creation; the user can adjust that via GitHub UI if needed.

---

## Out of scope

- Normalization rule changes (the existing `normalize.py` already handles Croatian text patterns).
- Tests for the new adapter (can be added in a follow-up).
- Switching to Playwright unless HTTPX is confirmed broken for this site.
