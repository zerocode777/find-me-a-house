import { useEffect, useState } from "react";
import { listListings } from "../api";
import type { Filter, ListingCard as ListingCardType, ListingsResponse } from "../types";
import { ListingCard } from "./ListingCard";

interface Props {
  filter: Filter;
  onOpen: (listing: ListingCardType) => void;
  refreshNonce: number;
}

const PAGE = 50;

export function ListingGrid({ filter, onOpen, refreshNonce }: Props) {
  const [data, setData] = useState<ListingsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [offset, setOffset] = useState(0);

  async function load(off: number, replace: boolean) {
    setLoading(true);
    try {
      const r = await listListings(filter, PAGE, off);
      setData((prev) =>
        replace || !prev
          ? r
          : { ...r, items: [...prev.items, ...r.items] },
      );
    } finally {
      setLoading(false);
    }
  }

  // Reload when filter changes
  useEffect(() => {
    setOffset(0);
    void load(0, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(filter), refreshNonce]);

  if (!data && loading) {
    return <div className="empty">Učitavam…</div>;
  }
  if (!data || data.items.length === 0) {
    return (
      <div className="empty">
        <h3>Nema rezultata</h3>
        <p>Probajte rastegnuti filtere ili kliknuti Refresh u headeru.</p>
      </div>
    );
  }

  const hasMore = data.items.length < data.total;

  return (
    <>
      <div className="grid">
        {data.items.map((listing) => (
          <ListingCard
            key={listing.id}
            listing={listing}
            onOpen={() => onOpen(listing)}
            onUpdated={() => void load(0, true)}
          />
        ))}
      </div>
      {hasMore ? (
        <div className="pagination">
          <button
            disabled={loading}
            onClick={() => {
              const next = offset + PAGE;
              setOffset(next);
              void load(next, false);
            }}
          >
            {loading ? "Učitavam…" : `Učitaj još (${data.total - data.items.length})`}
          </button>
        </div>
      ) : null}
    </>
  );
}
