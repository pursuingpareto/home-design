/**
 * The map's interface (UI-006 §5.2): a pin position in, a pick out. The real map is Leaflet (`LeafletMap`,
 * loaded only when the owner shows the map); Vitest replaces it with a stub behind the same props.
 */

import type { MapConfig } from "./mapConfig";

export interface LatLng {
  latitude: number;
  longitude: number;
}

export interface MapViewProps {
  config: MapConfig;
  /** Where the pin is, or null before it is placed. */
  pin: LatLng | null;
  /** A place to move the view to (a search result), with its zoom; the pin does not move. */
  focus: (LatLng & { zoom: number; key: number }) | null;
  /** The owner placed or dragged the pin. */
  onPick: (point: LatLng) => void;
}

/** The default view with no site: the contiguous United States. */
export const DEFAULT_VIEW = { latitude: 39.5, longitude: -98.35, zoom: 4 };
