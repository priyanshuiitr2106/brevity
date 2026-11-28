import type { DataMode } from "./types";

export function money(currency: string, value: number): string {
  const digits = Math.abs(value) >= 1000 ? 2 : 2;
  const body = value.toLocaleString(currency === "INR" ? "en-IN" : "en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return currency === "INR" ? `Rs ${body}` : `$${body}`;
}

export function signedPct(value: number | null): string {
  if (value == null || Number.isNaN(value)) return "";
  const body = `${Math.abs(value).toFixed(2)}%`;
  return value < 0 ? `−${body}` : `+${body}`;
}

export function ageLabel(iso: string | null, fallback?: string): string {
  if (!iso) return fallback ?? "";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return fallback ?? "";
  const minutes = Math.max(1, Math.round((Date.now() - then) / 60000));
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 36) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`${response.status} ${path}`);
  }
  return response.json() as Promise<T>;
}

function staticPath(file: string): string {
  const base = import.meta.env.BASE_URL || "/";
  return `${base}${file.replace(/^\//, "")}`;
}

export function feedPath(mode: DataMode): string {
  if (mode === "sample") return staticPath("data/feed.json");
  return "/api/feed?mode=live";
}

export function technicalsPath(symbol: string, mode: DataMode): string {
  if (mode === "sample") return staticPath(`data/technicals/${symbol}.json`);
  return `/api/technicals/${encodeURIComponent(symbol)}?mode=live`;
}
