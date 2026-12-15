/** The site's words (UI-006 §5.1, §5.3): states, reasons, and the disclosure, built from the status route and the map configuration. */

import type { Site, SiteElevation, SiteLookupStatus, SiteSnow } from "../api/types";
import type { MapConfig } from "./mapConfig";

export const SNOW_REASON: Record<string, string> = {
  not_configured: "the snow-load lookup is not set up on this server",
  service_failed: "the lookup failed",
  limit_at_service: "the lookup failed",
  no_value: "the lookup gave no usable snow load",
  unrecognized_reply: "the lookup gave no usable snow load",
};
export const ELEVATION_REASON: Record<string, string> = {
  not_configured: "the elevation lookup is not set up on this server",
  service_failed: "the lookup failed",
  no_value: "the lookup gave no usable elevation",
  unrecognized_reply: "the lookup gave no usable elevation",
};

/** The date part of an RFC 3339 timestamp ("2026-11-19"). */
export const dateOf = (timestamp: string | null | undefined) => (timestamp ?? "").slice(0, 10);

/** "50 psf (2.39 kPa)": as reported, with the other system's value in brackets (§5.1). */
export function snowValue(snow: Pick<SiteSnow, "reported" | "ground_snow_load_kpa">): string {
  const reported = snow.reported ? `${snow.reported.value} ${snow.reported.unit}` : "";
  const kpa = snow.ground_snow_load_kpa;
  return kpa === null ? reported : `${reported} (${kpa.toLocaleString("en-US", { maximumFractionDigits: 2 })} kPa)`;
}

/** "150 m (492 ft)". */
export function elevationValue(elevation: Pick<SiteElevation, "reported" | "elevation_m">): string {
  const reported = elevation.reported ? `${elevation.reported.value} ${elevation.reported.unit}` : "";
  const m = elevation.elevation_m;
  return m === null ? reported : `${reported} (${Math.round(m / 0.3048).toLocaleString("en-US")} ft)`;
}

/** The snow line of the panel; `retry` when Try again applies (D143; not for `not_configured`). */
export function snowLine(snow: SiteSnow): { text: string; retry: boolean } {
  if (snow.status === "found")
    return { text: `Ground snow load: ${snowValue(snow)} (ASCE 7-22, Risk Category II), looked up ${dateOf(snow.retrieved_at)}.`, retry: false };
  if (snow.status === "unsupported" && snow.reason === "alaska_local_values")
    return { text: "Alaska's local snow values are not supported, so members that carry the roof are not checked.", retry: false };
  if (snow.status === "unsupported") return { text: "This site needs a site-specific snow study, so members that carry the roof are not checked.", retry: false };
  return { text: `Snow load not available: ${SNOW_REASON[snow.reason ?? ""] ?? "the lookup failed"}.`, retry: snow.reason !== "not_configured" };
}

export function elevationLine(elevation: SiteElevation): string {
  if (elevation.status === "found") return `Elevation: ${elevationValue(elevation)}.`;
  return `Elevation not available (${ELEVATION_REASON[elevation.reason ?? ""] ?? "the lookup failed"}).`;
}

/** Five decimals, about 1 m (§5.1). */
export const coordinateText = (site: Pick<Site, "latitude" | "longitude">) => `${site.latitude.toFixed(5)}, ${site.longitude.toFixed(5)}`;

/**
 * The disclosure's two paragraphs (§5.3), as plain strings after their bold lead. The provider names come
 * from the status route and the configuration, never from constants. Null for a paragraph with nothing to say.
 */
export function disclosure(status: SiteLookupStatus | null, config: MapConfig): { site: string; map: string | null } {
  let site = "It is stored only with this project, never in the design, its history, or anything you share, and you can remove it.";
  if (status) {
    const services = [
      { s: status.snow, what: "for the snow load" },
      { s: status.elevation, what: "for the elevation" },
    ].filter(({ s }) => s.available);
    if (services.length > 0 && services.every(({ s }) => s.test_values)) site += " Test values, not real data: the location is not sent anywhere.";
    else {
      const clauses = services.filter(({ s }) => !s.test_values).map(({ s, what }) => `to ${s.provider_name ?? s.provider}, ${what}`);
      if (clauses.length > 0) site += ` When you set it, its coordinates are sent once ${clauses.join(", and ")}.`;
    }
  }
  const parts: string[] = [];
  if (config.tilesUrl) parts.push(`The map is shown by ${config.tilesName}, which sees the areas you view.`);
  if (config.search) parts.push(`The search sends what you type to ${config.searchName}.`);
  if (parts.length === 2) parts.push("Neither receives the pin's position from this product.");
  else if (parts.length === 1) parts.push("It does not receive the pin's position from this product.");
  return { site, map: parts.length > 0 ? parts.join(" ") : null };
}

/** "60 minutes" or "45 seconds" for a Retry-After (§5.4). */
export function waitText(seconds: number | null): string {
  if (seconds === null) return "a while";
  if (seconds < 60) return `${seconds} second${seconds === 1 ? "" : "s"}`;
  const minutes = Math.ceil(seconds / 60);
  return `${minutes} minute${minutes === 1 ? "" : "s"}`;
}
