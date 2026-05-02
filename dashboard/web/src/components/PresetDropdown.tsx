import { useEffect, useState } from "react";
import { deletePreset, listPresets, savePreset } from "../api";
import type { Filter, Preset } from "../types";

interface Props {
  currentFilter: Filter;
  onApply: (filter: Filter) => void;
}

export function PresetDropdown({ currentFilter, onApply }: Props) {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  async function load() {
    const list = await listPresets();
    setPresets(list);
  }

  useEffect(() => {
    void load();
  }, []);

  async function onSaveNew() {
    const name = prompt("Naziv preseta?");
    if (!name) return;
    const created = await savePreset(name, currentFilter);
    setSelectedId(created.id);
    await load();
  }

  async function onDelete() {
    if (!selectedId) return;
    const preset = presets.find((p) => p.id === selectedId);
    if (!preset || preset.name === "Default") return;
    if (!confirm(`Obriši preset "${preset.name}"?`)) return;
    await deletePreset(selectedId);
    setSelectedId(null);
    await load();
  }

  function onSelect(id: string) {
    setSelectedId(id);
    const preset = presets.find((p) => p.id === id);
    if (preset) onApply(preset.filter_json);
  }

  return (
    <div className="preset-row">
      <select
        value={selectedId ?? ""}
        onChange={(e) => e.target.value && onSelect(e.target.value)}
      >
        <option value="">— Odaberi preset —</option>
        {presets.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
      <button onClick={onSaveNew} title="Spremi trenutne filtere kao novi preset">
        +
      </button>
      <button
        onClick={onDelete}
        disabled={!selectedId || presets.find((p) => p.id === selectedId)?.name === "Default"}
        title="Obriši preset"
      >
        🗑
      </button>
    </div>
  );
}
