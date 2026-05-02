import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { listListings } from "../api";
import type { Filter, ListingCard as ListingCardType } from "../types";

interface Props {
  filter: Filter;
  onOpen: (listing: ListingCardType) => void;
  refreshNonce: number;
}

// Fix default marker icon resolution under bundlers
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const RIJEKA_CENTER: [number, number] = [45.328, 14.444];

function priceColor(pricePerM2: number, median: number): string {
  if (median === 0) return "#60a5fa";
  const ratio = pricePerM2 / median;
  if (ratio < 0.85) return "#34d399"; // green — below market
  if (ratio < 1.15) return "#fbbf24"; // yellow — at market
  return "#f87171"; // red — above market
}

export function MapView({ filter, onOpen, refreshNonce }: Props) {
  const [items, setItems] = useState<ListingCardType[]>([]);

  useEffect(() => {
    void (async () => {
      const r = await listListings(filter, 500, 0);
      setItems(r.items);
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(filter), refreshNonce]);

  const geocoded = items.filter((i) => i.latitude !== null && i.longitude !== null);
  const median = useMemo(() => {
    const ratios = geocoded
      .map((i) => i.price_eur / i.area_m2)
      .sort((a, b) => a - b);
    if (!ratios.length) return 0;
    return ratios[Math.floor(ratios.length / 2)] ?? 0;
  }, [geocoded]);

  return (
    <div className="map">
      <MapContainer center={RIJEKA_CENTER} zoom={11} scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://osm.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {geocoded.map((listing) => {
          const ppm2 = listing.price_eur / listing.area_m2;
          return (
            <CircleMarker
              key={listing.id}
              center={[listing.latitude!, listing.longitude!]}
              radius={8}
              pathOptions={{
                color: priceColor(ppm2, median),
                fillColor: priceColor(ppm2, median),
                fillOpacity: 0.7,
                weight: 1.5,
              }}
            >
              <Popup>
                <div className="marker-popup">
                  <div className="title">{listing.title}</div>
                  <div className="price">€{listing.price_eur.toLocaleString("hr-HR")}</div>
                  <div>
                    {listing.area_m2} m² • {listing.rooms} sobe •{" "}
                    {listing.neighborhood ?? listing.municipality}
                  </div>
                  <button onClick={() => onOpen(listing)}>Otvori detalj</button>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
