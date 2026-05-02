import { useEffect, useState } from "react";
import { listListings, updatePreset, listPresets } from "./api";
import { DetailModal } from "./components/DetailModal";
import { FilterSidebar } from "./components/FilterSidebar";
import { ListingGrid } from "./components/ListingGrid";
import { MapView } from "./components/MapView";
import { NeighborhoodStats } from "./components/NeighborhoodStats";
import { PresetDropdown } from "./components/PresetDropdown";
import { RefreshButton } from "./components/RefreshButton";
import type { Filter, ListingCard } from "./types";

type View = "list" | "map";

export function App() {
  const [filter, setFilter] = useState<Filter>({});
  const [view, setView] = useState<View>("list");
  const [openListing, setOpenListing] = useState<ListingCard | null>(null);
  const [unseenCount, setUnseenCount] = useState(0);
  const [refreshNonce, setRefreshNonce] = useState(0);

  // Load unseen count
  async function reloadUnseen() {
    try {
      const r = await listListings({ only_unseen: true }, 1, 0);
      setUnseenCount(r.total);
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    void reloadUnseen();
  }, [refreshNonce, openListing]);

  // Persist filter changes into the Default preset (debounced)
  useEffect(() => {
    const t = setTimeout(async () => {
      try {
        const presets = await listPresets();
        const def = presets.find((p) => p.name === "Default");
        if (def) {
          await updatePreset(def.id, { filter_json: filter });
        }
      } catch {
        // ignore
      }
    }, 1500);
    return () => clearTimeout(t);
  }, [filter]);

  return (
    <div className="app">
      <div className="topbar">
        <span className="brand">
          find-me-a-<span className="accent">house</span>
        </span>
        <div className="views">
          <button
            className={view === "list" ? "active" : ""}
            onClick={() => setView("list")}
          >
            Lista
          </button>
          <button
            className={view === "map" ? "active" : ""}
            onClick={() => setView("map")}
          >
            Karta
          </button>
        </div>
        <div className="spacer" />
        {unseenCount > 0 ? (
          <span className="unseen">
            <strong>{unseenCount}</strong> neviđenih
          </span>
        ) : null}
        <RefreshButton onRefreshFinished={() => setRefreshNonce((n) => n + 1)} />
      </div>

      <div className="body-row">
        <div className="sidebar">
          <PresetDropdown currentFilter={filter} onApply={setFilter} />
          <FilterSidebar value={filter} onChange={setFilter} />
        </div>
        <div className="main">
          <NeighborhoodStats currentFilter={filter} onPickKvart={(_, f) => setFilter(f)} />
          {view === "list" ? (
            <ListingGrid
              filter={filter}
              onOpen={(l) => setOpenListing(l)}
              refreshNonce={refreshNonce}
            />
          ) : (
            <MapView
              filter={filter}
              onOpen={(l) => setOpenListing(l)}
              refreshNonce={refreshNonce}
            />
          )}
        </div>
      </div>

      {openListing ? (
        <DetailModal
          listingId={openListing.id}
          onClose={() => {
            setOpenListing(null);
            setRefreshNonce((n) => n + 1);
          }}
        />
      ) : null}
    </div>
  );
}
