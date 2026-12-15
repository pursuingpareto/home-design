/**
 * The place search (UI-006 §5.2; D173): only on submit (never while typing), at most one request per second,
 * the last 20 queries and their results cached in memory. It sends only the typed text, never the pin or the
 * project. Results are names and points; the map moves there, and the pin stays where the owner puts it.
 */

import type { MapConfig } from "./mapConfig";

export interface PlaceResult {
  name: string;
  latitude: number;
  longitude: number;
}

export interface PlaceSearch {
  search(query: string): Promise<PlaceResult[]>;
}

const CACHE_SIZE = 20;
const INTERVAL_MS = 1000;

export function createPlaceSearch(
  config: Pick<MapConfig, "search" | "searchUrl">,
  deps: { fetch?: typeof fetch; now?: () => number; sleep?: (ms: number) => Promise<void> } = {},
): PlaceSearch | null {
  if (!config.search || !config.searchUrl) return null;
  const endpoint = config.searchUrl;
  const doFetch = deps.fetch ?? ((input, init) => fetch(input, init));
  const now = deps.now ?? (() => Date.now());
  const sleep = deps.sleep ?? ((ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms)));
  const cache = new Map<string, PlaceResult[]>();
  let last = -Infinity;
  let queue: Promise<unknown> = Promise.resolve();

  async function request(query: string): Promise<PlaceResult[]> {
    const wait = last + INTERVAL_MS - now();
    if (wait > 0) await sleep(wait);
    last = now();
    const url = new URL(endpoint, window.location.href);
    url.searchParams.set("q", query);
    url.searchParams.set("format", "jsonv2");
    url.searchParams.set("limit", "5");
    const response = await doFetch(url.toString(), { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error(`The search failed (${response.status}).`);
    const body = (await response.json()) as { display_name?: unknown; lat?: unknown; lon?: unknown }[];
    return (Array.isArray(body) ? body : [])
      .map((r) => ({ name: String(r.display_name ?? ""), latitude: Number(r.lat), longitude: Number(r.lon) }))
      .filter((r) => r.name !== "" && Number.isFinite(r.latitude) && Number.isFinite(r.longitude));
  }

  return {
    search(text: string) {
      const query = text.trim();
      const cached = cache.get(query);
      if (cached) {
        cache.delete(query);
        cache.set(query, cached); // most recently used last
        return Promise.resolve(cached);
      }
      const result = queue.then(() => request(query));
      queue = result.catch(() => undefined);
      return result.then((results) => {
        cache.set(query, results);
        while (cache.size > CACHE_SIZE) cache.delete(cache.keys().next().value as string);
        return results;
      });
    },
  };
}
