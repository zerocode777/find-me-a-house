import { useEffect, useState } from "react";
import { cancelScrape, getScrapeStatus, triggerRefresh } from "../api";
import type { ScrapeRunInfo, ScrapeStatusResponse } from "../types";

interface Props {
  onRefreshFinished: () => void;
}

function formatRelative(iso: string | null | undefined): string {
  if (!iso) return "nikad";
  const t = new Date(iso).getTime();
  const diffSec = Math.floor((Date.now() - t) / 1000);
  if (diffSec < 60) return `prije ${diffSec}s`;
  if (diffSec < 3600) return `prije ${Math.floor(diffSec / 60)}m`;
  if (diffSec < 86400) return `prije ${Math.floor(diffSec / 3600)}h`;
  return `prije ${Math.floor(diffSec / 86400)}d`;
}

export function RefreshButton({ onRefreshFinished }: Props) {
  const [status, setStatus] = useState<ScrapeStatusResponse | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setStatus(await getScrapeStatus());
    } catch {
      // ignore — usually transient between runs
    }
  }

  useEffect(() => {
    void load();
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, []);

  // When running clears, fire onRefreshFinished
  useEffect(() => {
    if (status && status.running.length === 0 && busy) {
      setBusy(false);
      onRefreshFinished();
    }
  }, [status, busy, onRefreshFinished]);

  async function onClick() {
    if (busy || (status && status.running.length > 0)) return;
    try {
      setBusy(true);
      await triggerRefresh();
      await load();
    } catch (err) {
      console.error(err);
      setBusy(false);
    }
  }

  async function onCancel() {
    try {
      await cancelScrape();
      await load();
    } catch (err) {
      console.error(err);
    }
  }

  const running = status?.running ?? [];
  const lastCompleted: ScrapeRunInfo | null =
    status?.recent.find((r) => r.completed_at) ?? null;

  return (
    <div className="refresh">
      <span className="last">
        last: {formatRelative(lastCompleted?.completed_at)}
      </span>
      {running.length > 0 ? (
        <>
          <span className="progress">
            {running.map((r) => (
              <span key={r.source_site}>
                <span className="dot running" />
                {r.source_site}
              </span>
            ))}
          </span>
          <button onClick={onCancel}>Cancel</button>
        </>
      ) : (
        <button className="primary" onClick={onClick} disabled={busy}>
          {busy ? "Pokreće…" : "↻ Refresh"}
        </button>
      )}
    </div>
  );
}
