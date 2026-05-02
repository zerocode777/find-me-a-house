import { setAction } from "../api";
import type { ListingCard as ListingCardType } from "../types";

interface Props {
  listing: ListingCardType;
  onOpen: () => void;
  onUpdated: () => void;
}

const PROPERTY_LABEL: Record<string, string> = {
  apartment: "Stan",
  house: "Kuća",
  studio: "Garsonijera",
  land: "Zemljište",
  commercial: "Posl. prostor",
  vacation_home: "Vikendica",
};

function formatPrice(n: number): string {
  return `€${n.toLocaleString("hr-HR")}`;
}

function formatRooms(rooms: number): string {
  return rooms % 1 === 0 ? `${rooms}-soban` : `${rooms.toString().replace(".", ",")}-soban`;
}

export function ListingCard({ listing, onOpen, onUpdated }: Props) {
  const photoUrl = `/images/${listing.id}/1.jpg`;
  const className = `card${listing.is_seen ? "" : " unseen"}`;

  async function toggle(field: "is_favorited" | "is_contacted" | "is_rejected") {
    await setAction(listing.id, { [field]: !listing[field] });
    onUpdated();
  }

  return (
    <div className={className} onClick={onOpen}>
      <div className="photo" style={{ backgroundImage: `url(${photoUrl})` }} />
      <div className="body">
        <div className="price-row">
          <span className="price">{formatPrice(listing.price_eur)}</span>
          {listing.price_drop_eur ? (
            <span className="price-drop">↓ €{listing.price_drop_eur.toLocaleString("hr-HR")}</span>
          ) : null}
        </div>
        <div className="title">{listing.title}</div>
        <div className="meta">
          <span>
            <strong>{listing.area_m2}</strong> m²
          </span>
          <span>{formatRooms(listing.rooms)}</span>
          <span>
            {listing.neighborhood ?? listing.municipality}
            {listing.neighborhood && listing.municipality !== listing.neighborhood
              ? `, ${listing.municipality}`
              : ""}
          </span>
          <span style={{ color: "var(--text-2)" }}>{PROPERTY_LABEL[listing.property_type]}</span>
        </div>
      </div>
      <div className="footer" onClick={(e) => e.stopPropagation()}>
        <div className="sources">
          {listing.source_sites.slice(0, 4).map((s) => (
            <span key={s} className="source-badge">
              {s}
            </span>
          ))}
          {listing.source_sites.length > 4 ? (
            <span className="source-badge">+{listing.source_sites.length - 4}</span>
          ) : null}
        </div>
        <div className="actions">
          <button
            className={listing.is_favorited ? "active fav" : ""}
            title="Favorit"
            onClick={() => toggle("is_favorited")}
          >
            ★
          </button>
          <button
            className={listing.is_contacted ? "active contacted" : ""}
            title="Kontaktirano"
            onClick={() => toggle("is_contacted")}
          >
            ✉
          </button>
          <button
            className={listing.is_rejected ? "active rejected" : ""}
            title="Odbaci"
            onClick={() => toggle("is_rejected")}
          >
            ✕
          </button>
        </div>
      </div>
    </div>
  );
}
