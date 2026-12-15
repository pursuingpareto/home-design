/**
 * The map and place-search providers (UI-006 §5.2; D173), read once at build time from `VITE_*` settings.
 * With nothing set, the map and the search are off, and the site dialog offers typed coordinates only, so
 * nothing is sent to a provider nobody chose. `scripts/dev.sh` sets OpenStreetMap and Nominatim for
 * development only; production providers are chosen with hosting (open question 8).
 */

export interface MapConfig {
  /** A Leaflet tile URL template ("https://tile.example/{z}/{x}/{y}.png"), or null: the map is off. */
  tilesUrl: string | null;
  /** The attribution the provider requires, shown on the map, and its name in the disclosure. */
  attribution: string;
  /** The tile provider's name for the disclosure: the attribution's text, or the tile host. */
  tilesName: string | null;
  /** "nominatim", or null: the search is off. */
  search: "nominatim" | null;
  /** The search endpoint, for example "https://nominatim.openstreetmap.org/search". */
  searchUrl: string | null;
  /** The search provider's name for the disclosure: the endpoint's host. */
  searchName: string | null;
}

type Env = Record<string, string | boolean | undefined>;

const text = (value: string | boolean | undefined) => (typeof value === "string" && value.trim() !== "" ? value.trim() : null);

function host(url: string | null): string | null {
  if (!url) return null;
  try {
    return new URL(url.replace(/\{[^}]+\}/g, "a")).host;
  } catch {
    return null;
  }
}

export function readMapConfig(env: Env): MapConfig {
  const tilesUrl = text(env.VITE_MAP_TILES_URL);
  const attribution = text(env.VITE_MAP_ATTRIBUTION) ?? "";
  const kind = text(env.VITE_PLACE_SEARCH);
  const searchUrl = text(env.VITE_PLACE_SEARCH_URL);
  const search = kind === "nominatim" && searchUrl ? "nominatim" : null;
  return {
    tilesUrl,
    attribution,
    tilesName: tilesUrl ? (attribution.replace(/^©\s*/, "") || host(tilesUrl)) : null,
    search,
    searchUrl: search ? searchUrl : null,
    searchName: search ? host(searchUrl) : null,
  };
}

export const MAP_CONFIG: MapConfig = readMapConfig(import.meta.env as unknown as Env);
