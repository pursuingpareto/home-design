import { createContext, useContext } from "react";

import type { Api } from "../api/client";
import type { UnitSystem } from "../units/length";

/**
 * What one page hands the next when it returns to the workspace (UI-007 §7.7, §8): held in the page's state, never in the
 * URL or in storage, so a reload or any other navigation shows the current design (D177).
 */
export type Handoff =
  | { kind: "show"; projectId: string; alternativeId: string; version: number; label: string }
  | { kind: "chosen"; projectId: string; sequence: number; label: string; baseRevisionId: string };

export interface AppContextValue {
  api: Api;
  units: UnitSystem;
  setUnits: (units: UnitSystem) => void;
  /** Called on 401: drop the token and return to sign-in. */
  signOut: () => void;
  /** Optional, so a page rendered alone (in a test) needs none. */
  handoff?: Handoff | null;
  setHandoff?: (handoff: Handoff | null) => void;
}

export const AppContext = createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const value = useContext(AppContext);
  if (!value) throw new Error("AppContext is missing");
  return value;
}
