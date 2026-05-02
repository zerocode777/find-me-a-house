import { useEffect, useState } from "react";
import { getStats } from "../api";
import type { Filter, NeighborhoodStats as Stats } from "../types";

interface Props {
  onPickKvart: (name: string, filter: Filter) => void;
  currentFilter: Filter;
}

export function NeighborhoodStats({ onPickKvart, currentFilter }: Props) {
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        setStats(await getStats());
      } catch {
        // ignore
      }
    })();
  }, []);

  if (!stats) return null;
  if (stats.kvarts.length === 0 && stats.municipalities.length === 0) return null;

  return (
    <details className="stats">
      <summary>Statistike kvartova / općina po medianu €/m²</summary>
      <div className="grid2">
        <div>
          <h4>Rijeka — kvartovi</h4>
          {stats.kvarts.slice(0, 12).map((k) => (
            <div
              key={k.name}
              className="row"
              onClick={() =>
                onPickKvart(k.name, {
                  ...currentFilter,
                  municipalities: ["Rijeka"],
                  neighborhoods: [k.name],
                })
              }
            >
              <span className="name">{k.name}</span>
              <span className="median">€{Math.round(k.median_price_per_m2).toLocaleString("hr-HR")}/m²</span>
              <span className="count">{k.count}</span>
            </div>
          ))}
        </div>
        <div>
          <h4>PGŽ — općine</h4>
          {stats.municipalities.slice(0, 12).map((m) => (
            <div
              key={m.name}
              className="row"
              onClick={() =>
                onPickKvart(m.name, {
                  ...currentFilter,
                  municipalities: [m.name],
                  neighborhoods: [],
                })
              }
            >
              <span className="name">{m.name}</span>
              <span className="median">€{Math.round(m.median_price_per_m2).toLocaleString("hr-HR")}/m²</span>
              <span className="count">{m.count}</span>
            </div>
          ))}
        </div>
      </div>
    </details>
  );
}
