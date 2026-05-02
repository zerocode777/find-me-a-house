import { useEffect, useState } from "react";
import { getListing, markSeen, setAction } from "../api";
import type { ListingDetail } from "../types";

interface Props {
  listingId: string;
  onClose: () => void;
}

const HEATING_LABEL: Record<string, string> = {
  central: "Centralno",
  gas: "Plinsko",
  electric: "Električno",
  etazno: "Etažno",
  heat_pump: "Dizalica topline",
  none: "Bez grijanja",
  unknown: "—",
};

const CONDITION_LABEL: Record<string, string> = {
  new_build: "Novogradnja",
  renovated: "Renovirano",
  good: "Dobro",
  needs_renovation: "Za adaptaciju",
  unknown: "—",
};

function priceFmt(n: number): string {
  return `€${n.toLocaleString("hr-HR")}`;
}

function formatFloor(floor: number | null, isAttic: boolean, total: number | null): string {
  if (isAttic) return "Potkrovlje";
  if (floor === null) return "—";
  if (floor === -2) return "Suteren";
  if (floor === -1) return "Visoko prizemlje";
  if (floor === 0) return "Prizemlje";
  return `${floor}.${total ? ` / ${total}` : ""}`;
}

function PriceSparkline({ points }: { points: { price_eur: number; observed_at: string }[] }) {
  if (points.length < 2) return null;
  const w = 280;
  const h = 50;
  const min = Math.min(...points.map((p) => p.price_eur));
  const max = Math.max(...points.map((p) => p.price_eur));
  const range = max - min || 1;
  const dxStep = w / (points.length - 1);
  const path = points
    .map((p, i) => {
      const x = i * dxStep;
      const y = h - ((p.price_eur - min) / range) * (h - 4) - 2;
      return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <path d={path} fill="none" stroke="var(--accent)" strokeWidth="2" />
    </svg>
  );
}

export function DetailModal({ listingId, onClose }: Props) {
  const [listing, setListing] = useState<ListingDetail | null>(null);
  const [activeImage, setActiveImage] = useState(0);
  const [lightbox, setLightbox] = useState(false);
  const [notes, setNotes] = useState("");

  useEffect(() => {
    void (async () => {
      const detail = await getListing(listingId);
      setListing(detail);
      setNotes(detail.notes ?? "");
      void markSeen(listingId);
    })();
  }, [listingId]);

  // Notes auto-save
  useEffect(() => {
    if (!listing) return;
    if (notes === (listing.notes ?? "")) return;
    const t = setTimeout(() => {
      void setAction(listingId, { notes });
    }, 800);
    return () => clearTimeout(t);
  }, [notes, listing, listingId]);

  // Close on Escape
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (lightbox) setLightbox(false);
        else onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lightbox, onClose]);

  if (!listing) {
    return (
      <div className="modal-backdrop" onClick={onClose}>
        <div className="modal" onClick={(e) => e.stopPropagation()}>
          <div className="head">
            <h2>Učitavam…</h2>
            <button className="close" onClick={onClose}>×</button>
          </div>
        </div>
      </div>
    );
  }

  const images = listing.images.length
    ? listing.images
    : [{ sequence: 1, url: `/images/${listing.id}/1.jpg` }];
  const lead = images[activeImage] ?? images[0];

  async function toggle(field: "is_favorited" | "is_contacted" | "is_rejected") {
    if (!listing) return;
    await setAction(listingId, { [field]: !listing[field] });
    const updated = await getListing(listingId);
    setListing(updated);
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="head">
          <h2>{listing.title}</h2>
          <button className="close" onClick={onClose}>×</button>
        </div>

        <div className="body">
          <div className="gallery">
            <div
              className="lead"
              style={{ backgroundImage: `url(${lead.url})` }}
              onClick={() => setLightbox(true)}
            />
            <div className="thumbs">
              {images.map((img, idx) => (
                <div
                  key={img.sequence}
                  className={`thumb${idx === activeImage ? " active" : ""}`}
                  style={{ backgroundImage: `url(${img.url})` }}
                  onClick={() => setActiveImage(idx)}
                />
              ))}
            </div>
          </div>

          <div className="info">
            <div>
              <div className="price">{priceFmt(listing.price_eur)}</div>
              {listing.price_drop_eur ? (
                <span className="price-drop">↓ €{listing.price_drop_eur.toLocaleString("hr-HR")}</span>
              ) : null}
            </div>

            <div className="specs">
              <div className="spec">
                <strong>Površina</strong>
                {listing.area_m2} m²
              </div>
              <div className="spec">
                <strong>Sobe</strong>
                {listing.rooms}
              </div>
              <div className="spec">
                <strong>Lokacija</strong>
                {listing.neighborhood ? `${listing.neighborhood}, ` : ""}
                {listing.municipality}
              </div>
              <div className="spec">
                <strong>Kat</strong>
                {formatFloor(listing.floor, listing.is_attic, listing.total_floors)}
              </div>
              <div className="spec">
                <strong>Stanje</strong>
                {CONDITION_LABEL[listing.condition]}
              </div>
              <div className="spec">
                <strong>Grijanje</strong>
                {HEATING_LABEL[listing.heating]}
              </div>
              <div className="spec">
                <strong>Energetski razred</strong>
                {listing.energy_class === "unknown" ? "—" : listing.energy_class}
              </div>
              <div className="spec">
                <strong>Godina izgradnje</strong>
                {listing.year_built ?? "—"}
              </div>
              <div className="spec">
                <strong>Cijena/m²</strong>
                {listing.area_m2 ? priceFmt(Math.round(listing.price_eur / listing.area_m2)) : "—"}
              </div>
              <div className="spec">
                <strong>Oglašava</strong>
                {listing.agency_name ?? (listing.listed_by === "private" ? "Privatno" : "—")}
              </div>
            </div>

            {listing.description ? (
              <div className="description">{listing.description}</div>
            ) : null}

            <div>
              <strong style={{ fontSize: 11, color: "var(--text-2)", textTransform: "uppercase" }}>
                Izvori
              </strong>
              <div className="sources" style={{ marginTop: 6 }}>
                {listing.sources.map((s) => (
                  <a key={s.id} href={s.source_url} target="_blank" rel="noopener noreferrer">
                    {s.source_site}
                  </a>
                ))}
              </div>
            </div>

            {listing.price_history.length > 1 ? (
              <div className="price-history">
                <strong style={{ color: "var(--text-2)", textTransform: "uppercase", fontSize: 11 }}>
                  Cjenovni trend
                </strong>
                <PriceSparkline points={listing.price_history} />
              </div>
            ) : null}

            <div>
              <strong style={{ fontSize: 11, color: "var(--text-2)", textTransform: "uppercase" }}>
                Bilješke
              </strong>
              <textarea
                className="notes"
                placeholder="Tvoje bilješke (auto-save)…"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="foot">
          <button
            className={listing.is_favorited ? "primary" : ""}
            onClick={() => toggle("is_favorited")}
          >
            ★ Favorit
          </button>
          <button
            className={listing.is_contacted ? "primary" : ""}
            onClick={() => toggle("is_contacted")}
          >
            ✉ Kontaktirano
          </button>
          <button
            className={listing.is_rejected ? "primary" : ""}
            onClick={() => toggle("is_rejected")}
          >
            ✕ Odbaci
          </button>
          <button onClick={onClose}>Zatvori</button>
        </div>

        {lightbox ? (
          <div className="lightbox" onClick={() => setLightbox(false)}>
            <img src={lead.url} alt="" />
          </div>
        ) : null}
      </div>
    </div>
  );
}
