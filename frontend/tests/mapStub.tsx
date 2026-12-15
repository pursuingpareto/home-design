/**
 * UI-006 §5.2: the map stub Vitest uses in place of Leaflet, behind the same props (a pin in, a pick out). It
 * requests no tiles. `stub.next` is the point "Drop the pin" picks; `stub.mounted` counts mounts, so a test can
 * show the map was not loaded before Show the map.
 */

import type { MapViewProps } from "../src/site/mapView";

export const stub = { next: { latitude: 44.2622, longitude: -72.5809 }, mounted: 0, lastFocus: null as MapViewProps["focus"] };

export function MapStub({ pin, focus, onPick }: MapViewProps) {
  stub.mounted += 1;
  stub.lastFocus = focus;
  return (
    <div data-testid="map-stub" data-pinned={pin ? "yes" : "no"}>
      <button type="button" onClick={() => onPick({ ...stub.next })}>
        Drop the pin
      </button>
    </div>
  );
}
