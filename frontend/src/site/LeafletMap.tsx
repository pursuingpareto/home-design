/**
 * The site map (UI-006 §5.2; D173): Leaflet 1.9.4 with the configured tiles and a draggable pin. Its CSS is
 * bundled locally, never from a CDN. The view (center, zoom) is not stored anywhere (§5.6). The pin is a
 * CSS marker (no image), and the attribution is given as text.
 */

import { useEffect, useRef } from "react";
import L, { type LeafletMouseEvent, type Map as LeafletMapInstance, type Marker } from "leaflet";
import "leaflet/dist/leaflet.css";

import { DEFAULT_VIEW, type MapViewProps } from "./mapView";

const PIN_ZOOM = 17;

function escapeText(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export function LeafletMap({ config, pin, focus, onPick }: MapViewProps) {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMapInstance | null>(null);
  const marker = useRef<Marker | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;

  useEffect(() => {
    if (!element.current || !config.tilesUrl) return;
    const m = L.map(element.current, { attributionControl: true });
    // Leaflet renders attributions as HTML; the configured text is escaped so it stays text (§19).
    L.tileLayer(config.tilesUrl, { attribution: escapeText(config.attribution), maxZoom: 19 }).addTo(m);
    m.attributionControl.setPrefix(false);
    if (pin) m.setView([pin.latitude, pin.longitude], PIN_ZOOM);
    else m.setView([DEFAULT_VIEW.latitude, DEFAULT_VIEW.longitude], DEFAULT_VIEW.zoom);
    m.on("click", (e: LeafletMouseEvent) => pick.current({ latitude: e.latlng.lat, longitude: e.latlng.lng }));
    map.current = m;
    return () => {
      m.remove();
      map.current = null;
      marker.current = null;
    };
  }, [config.tilesUrl, config.attribution]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    if (!pin) {
      marker.current?.remove();
      marker.current = null;
      return;
    }
    if (!marker.current) {
      const icon = L.divIcon({ className: "site-pin", iconSize: [18, 18], iconAnchor: [9, 18] });
      const created = L.marker([pin.latitude, pin.longitude], { draggable: true, icon, keyboard: true, title: "The house's spot" }).addTo(m);
      created.on("dragend", () => {
        const at = created.getLatLng();
        pick.current({ latitude: at.lat, longitude: at.lng });
      });
      marker.current = created;
    } else {
      marker.current.setLatLng([pin.latitude, pin.longitude]);
    }
  }, [pin]);

  useEffect(() => {
    if (focus && map.current) map.current.setView([focus.latitude, focus.longitude], focus.zoom);
  }, [focus]);

  return <div ref={element} className="site-map" data-testid="site-map" role="application" aria-label="Map: click or drag the pin to the house's spot" />;
}

export default LeafletMap;
