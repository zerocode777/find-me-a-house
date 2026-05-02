import { useState } from "react";
import {
  AMENITIES,
  CONDITIONS,
  ENERGY_CLASSES,
  HEATINGS,
  LISTED_BY,
  PGZ_MUNICIPALITIES,
  PROPERTY_TYPES,
  RIJEKA_KVARTS,
} from "../reference";
import type {
  Amenity,
  Condition,
  EnergyClass,
  Filter,
  Heating,
  ListedBy,
  PropertyType,
} from "../types";

interface Props {
  value: Filter;
  onChange: (next: Filter) => void;
}

function MultiSelect<T extends string>({
  options,
  value,
  onChange,
}: {
  options: readonly { value: T; label: string }[];
  value: T[];
  onChange: (next: T[]) => void;
}) {
  return (
    <div className="checkboxes">
      {options.map((opt) => {
        const checked = value.includes(opt.value);
        return (
          <label key={opt.value}>
            <input
              type="checkbox"
              checked={checked}
              onChange={() =>
                onChange(checked ? value.filter((v) => v !== opt.value) : [...value, opt.value])
              }
            />
            {opt.label}
          </label>
        );
      })}
    </div>
  );
}

function StringMultiSelect({
  options,
  value,
  onChange,
}: {
  options: readonly string[];
  value: string[];
  onChange: (next: string[]) => void;
}) {
  return (
    <div className="checkboxes">
      {options.map((opt) => {
        const checked = value.includes(opt);
        return (
          <label key={opt}>
            <input
              type="checkbox"
              checked={checked}
              onChange={() =>
                onChange(checked ? value.filter((v) => v !== opt) : [...value, opt])
              }
            />
            {opt}
          </label>
        );
      })}
    </div>
  );
}

function NumberPair({
  min,
  max,
  onMinChange,
  onMaxChange,
  step,
}: {
  min: number | null | undefined;
  max: number | null | undefined;
  onMinChange: (n: number | null) => void;
  onMaxChange: (n: number | null) => void;
  step?: number;
}) {
  return (
    <div className="field">
      <div>
        <label>Min</label>
        <input
          type="number"
          step={step ?? 1}
          value={min ?? ""}
          onChange={(e) => onMinChange(e.target.value === "" ? null : Number(e.target.value))}
        />
      </div>
      <div>
        <label>Max</label>
        <input
          type="number"
          step={step ?? 1}
          value={max ?? ""}
          onChange={(e) => onMaxChange(e.target.value === "" ? null : Number(e.target.value))}
        />
      </div>
    </div>
  );
}

export function FilterSidebar({ value, onChange }: Props) {
  const [excludeInput, setExcludeInput] = useState("");

  function update(patch: Partial<Filter>) {
    onChange({ ...value, ...patch });
  }

  function reset() {
    onChange({});
  }

  const exclude = value.exclude_keywords ?? [];

  return (
    <div>
      <details className="filter-section" open>
        <summary>Imovina</summary>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Tip</label>
          <MultiSelect<PropertyType>
            options={PROPERTY_TYPES}
            value={value.property_types ?? []}
            onChange={(next) => update({ property_types: next })}
          />
        </div>
        <NumberPair
          min={value.price_min}
          max={value.price_max}
          onMinChange={(n) => update({ price_min: n })}
          onMaxChange={(n) => update({ price_max: n })}
          step={5000}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", marginTop: 8, display: "block" }}>
          Cijena (€)
        </label>
        <NumberPair
          min={value.area_min}
          max={value.area_max}
          onMinChange={(n) => update({ area_min: n })}
          onMaxChange={(n) => update({ area_max: n })}
          step={5}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>
          Površina (m²)
        </label>
        <NumberPair
          min={value.rooms_min}
          max={value.rooms_max}
          onMinChange={(n) => update({ rooms_min: n })}
          onMaxChange={(n) => update({ rooms_max: n })}
          step={0.5}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>Sobe</label>
      </details>

      <details className="filter-section" open>
        <summary>Lokacija</summary>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Općina</label>
          <StringMultiSelect
            options={PGZ_MUNICIPALITIES}
            value={value.municipalities ?? []}
            onChange={(next) => update({ municipalities: next })}
          />
        </div>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Rijeka kvart</label>
          <StringMultiSelect
            options={RIJEKA_KVARTS}
            value={value.neighborhoods ?? []}
            onChange={(next) => update({ neighborhoods: next })}
          />
        </div>
      </details>

      <details className="filter-section">
        <summary>Stanje & gradnja</summary>
        <NumberPair
          min={value.year_built_min}
          max={value.year_built_max}
          onMinChange={(n) => update({ year_built_min: n })}
          onMaxChange={(n) => update({ year_built_max: n })}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>
          Godina izgradnje
        </label>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Stanje</label>
          <MultiSelect<Condition>
            options={CONDITIONS}
            value={value.conditions ?? []}
            onChange={(next) => update({ conditions: next })}
          />
        </div>
        <NumberPair
          min={value.floor_min}
          max={value.floor_max}
          onMinChange={(n) => update({ floor_min: n })}
          onMaxChange={(n) => update({ floor_max: n })}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>Kat</label>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Energetski razred</label>
          <StringMultiSelect
            options={ENERGY_CLASSES}
            value={value.energy_classes ?? []}
            onChange={(next) =>
              update({ energy_classes: next as EnergyClass[] })
            }
          />
        </div>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Grijanje</label>
          <MultiSelect<Heating>
            options={HEATINGS}
            value={value.heatings ?? []}
            onChange={(next) => update({ heatings: next })}
          />
        </div>
      </details>

      <details className="filter-section">
        <summary>Pogodnosti</summary>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Mod</label>
          <select
            value={value.amenities_mode ?? "AND"}
            onChange={(e) =>
              update({ amenities_mode: e.target.value as "AND" | "OR" })
            }
            style={{ width: "100%" }}
          >
            <option value="AND">Sve odabrane (AND)</option>
            <option value="OR">Bilo koja (OR)</option>
          </select>
        </div>
        <MultiSelect<Amenity>
          options={AMENITIES}
          value={value.amenities_required ?? []}
          onChange={(next) => update({ amenities_required: next })}
        />
      </details>

      <details className="filter-section">
        <summary>Filteri liste</summary>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Tko oglašava</label>
          <MultiSelect<ListedBy>
            options={LISTED_BY}
            value={value.listed_by ?? []}
            onChange={(next) => update({ listed_by: next })}
          />
        </div>
        <NumberPair
          min={value.posted_within_days}
          max={null}
          onMinChange={(n) => update({ posted_within_days: n })}
          onMaxChange={() => undefined}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>
          Posljednjih X dana
        </label>
        <NumberPair
          min={value.price_per_m2_min}
          max={value.price_per_m2_max}
          onMinChange={(n) => update({ price_per_m2_min: n })}
          onMaxChange={(n) => update({ price_per_m2_max: n })}
          step={50}
        />
        <label style={{ fontSize: 11, color: "var(--text-2)", display: "block" }}>
          Cijena/m² (€)
        </label>
        <div className="single">
          <label style={{ fontSize: 11, color: "var(--text-2)" }}>Isključi ključne riječi</label>
          <input
            type="text"
            placeholder="enter za dodaj"
            value={excludeInput}
            onChange={(e) => setExcludeInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && excludeInput.trim()) {
                update({ exclude_keywords: [...exclude, excludeInput.trim()] });
                setExcludeInput("");
              }
            }}
            style={{ width: "100%" }}
          />
          <div className="tags">
            {exclude.map((kw) => (
              <span key={kw} className="tag">
                {kw}
                <button
                  onClick={() =>
                    update({ exclude_keywords: exclude.filter((x) => x !== kw) })
                  }
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        </div>
      </details>

      <details className="filter-section">
        <summary>Workflow</summary>
        <div className="checkboxes">
          <label>
            <input
              type="checkbox"
              checked={value.only_unseen ?? false}
              onChange={(e) => update({ only_unseen: e.target.checked })}
            />
            Samo neviđeni
          </label>
          <label>
            <input
              type="checkbox"
              checked={value.only_favorited ?? false}
              onChange={(e) => update({ only_favorited: e.target.checked })}
            />
            Samo favoriti
          </label>
          <label>
            <input
              type="checkbox"
              checked={value.include_rejected ?? false}
              onChange={(e) => update({ include_rejected: e.target.checked })}
            />
            Uključi odbačene
          </label>
        </div>
      </details>

      <button className="reset-all" onClick={reset}>
        Resetiraj filtere
      </button>
    </div>
  );
}
