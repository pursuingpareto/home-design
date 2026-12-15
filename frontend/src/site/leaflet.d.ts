/**
 * The few Leaflet 1.9.4 declarations the site map uses (UI-006 §5.2). Leaflet ships no types, and D173
 * allows one new dependency only, so these are written here rather than adding `@types/leaflet`.
 */
declare module "leaflet" {
  type LatLngTuple = [number, number];
  interface LatLng {
    lat: number;
    lng: number;
  }
  interface LeafletMouseEvent {
    latlng: LatLng;
  }
  interface Control {
    setPrefix(prefix: string | false): this;
  }
  interface Map {
    setView(center: LatLngTuple, zoom: number): this;
    on(type: "click", handler: (event: LeafletMouseEvent) => void): this;
    remove(): this;
    attributionControl: Control;
  }
  interface Layer {
    addTo(map: Map): this;
    remove(): this;
  }
  interface Marker extends Layer {
    getLatLng(): LatLng;
    setLatLng(latlng: LatLngTuple): this;
    on(type: "dragend", handler: () => void): this;
  }
  interface DivIcon {
    readonly divIcon: true;
  }
  interface Leaflet {
    map(element: HTMLElement, options?: { attributionControl?: boolean }): Map;
    tileLayer(url: string, options?: { attribution?: string; maxZoom?: number }): Layer;
    marker(latlng: LatLngTuple, options?: { draggable?: boolean; icon?: DivIcon; keyboard?: boolean; title?: string }): Marker;
    divIcon(options: { className?: string; iconSize?: LatLngTuple; iconAnchor?: LatLngTuple }): DivIcon;
  }
  const L: Leaflet;
  export default L;
  export type { Map, Marker, LeafletMouseEvent };
}
