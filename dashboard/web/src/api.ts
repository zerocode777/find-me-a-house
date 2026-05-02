// Typed fetch wrappers around the FastAPI backend.

import type {
  Filter,
  ListingDetail,
  ListingsResponse,
  NeighborhoodStats,
  Preset,
  ScrapeStatusResponse,
} from "./types";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!r.ok) {
    const text = await r.text();
    throw new Error(`${r.status} ${r.statusText}: ${text}`);
  }
  return r.json() as Promise<T>;
}

function filterToQuery(filter: Filter): URLSearchParams {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(filter)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      for (const item of v) p.append(k, String(item));
    } else if (typeof v === "boolean") {
      p.set(k, v ? "true" : "false");
    } else {
      p.set(k, String(v));
    }
  }
  return p;
}

export async function listListings(
  filter: Filter,
  limit = 50,
  offset = 0,
): Promise<ListingsResponse> {
  const q = filterToQuery(filter);
  q.set("limit", String(limit));
  q.set("offset", String(offset));
  return request<ListingsResponse>(`/api/listings?${q.toString()}`);
}

export async function getListing(id: string): Promise<ListingDetail> {
  return request<ListingDetail>(`/api/listings/${id}`);
}

export async function setAction(
  id: string,
  body: { is_favorited?: boolean; is_contacted?: boolean; is_rejected?: boolean; notes?: string },
): Promise<unknown> {
  return request(`/api/listings/${id}/action`, { method: "POST", body: JSON.stringify(body) });
}

export async function markSeen(id: string): Promise<unknown> {
  return request(`/api/listings/${id}/seen`, { method: "POST" });
}

export async function listPresets(): Promise<Preset[]> {
  return request<Preset[]>("/api/filters");
}

export async function savePreset(name: string, filter: Filter): Promise<Preset> {
  return request<Preset>("/api/filters", {
    method: "POST",
    body: JSON.stringify({ name, filter_json: filter }),
  });
}

export async function updatePreset(
  id: string,
  body: { name?: string; filter_json?: Filter },
): Promise<Preset> {
  return request<Preset>(`/api/filters/${id}`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export async function deletePreset(id: string): Promise<unknown> {
  return request(`/api/filters/${id}`, { method: "DELETE" });
}

export async function getStats(): Promise<NeighborhoodStats> {
  return request<NeighborhoodStats>("/api/stats/neighborhoods");
}

export async function getScrapeStatus(): Promise<ScrapeStatusResponse> {
  return request<ScrapeStatusResponse>("/api/scrape-status");
}

export async function triggerRefresh(): Promise<{ running: boolean; triggered: boolean }> {
  return request("/api/scrape/refresh", { method: "POST" });
}

export async function cancelScrape(): Promise<{ running: boolean; triggered: boolean }> {
  return request("/api/scrape/cancel", { method: "POST" });
}

export async function mergeListings(id: string, otherId: string): Promise<unknown> {
  return request(`/api/listings/${id}/merge`, {
    method: "POST",
    body: JSON.stringify({ other_id: otherId }),
  });
}

export async function unmergeListing(
  id: string,
  listingSourceId: string,
): Promise<unknown> {
  return request(`/api/listings/${id}/unmerge`, {
    method: "POST",
    body: JSON.stringify({ listing_source_id: listingSourceId }),
  });
}
