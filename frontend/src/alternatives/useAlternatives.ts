/**
 * The project's alternatives for the panel and the history (UI-007 §5, §8, §12): the list (first page, then Show
 * earlier), the ready-made offers on the head, and the records the client already holds. Read with the workspace and
 * after every change to an alternative, a commit, or a keep. Nothing is polled; nothing is read for the comparison.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, withKeyRetry, type Api } from "../api/client";
import type { Alternative, AlternativeSummary, CreateAlternativeRequest, ReadyMadeOffers } from "../api/types";
import { OPEN_LIMIT } from "./words";

export type Known = AlternativeSummary | Alternative;

export const hasDetail = (error: unknown, code: string): boolean => error instanceof ApiError && error.details.some((d) => d.code === code);

export interface AlternativesOptions {
  api: Api;
  projectId: string;
  /** The ready-made offers are read on the head only (alternatives are built on the head). */
  onHead: boolean;
  onError: (error: unknown) => void;
}

export function useAlternatives({ api, projectId, onHead, onError }: AlternativesOptions) {
  const [list, setList] = useState<AlternativeSummary[] | null>(null);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [listError, setListError] = useState<unknown>(null);
  const [byId, setById] = useState<Record<string, Known>>({});
  const [offers, setOffers] = useState<ReadyMadeOffers | null>(null);
  const [offersError, setOffersError] = useState<unknown>(null);

  const remember = useCallback((items: Known[]) => setById((m) => ({ ...m, ...Object.fromEntries(items.map((k) => [k.alternative_id, k])) })), []);

  const refreshList = useCallback(async () => {
    try {
      const page = await api.listAlternatives(projectId);
      setList(page.alternatives);
      setNextBefore(page.next_before);
      setListError(null);
      remember(page.alternatives);
    } catch (error) {
      setListError(error);
      onError(error);
    }
  }, [api, projectId, remember, onError]);

  const refreshOffers = useCallback(async () => {
    if (!onHead) return;
    try {
      setOffers(await api.readyMadeOffers(projectId));
      setOffersError(null);
    } catch (error) {
      setOffersError(error);
      onError(error);
    }
  }, [api, projectId, onHead, onError]);

  const refresh = useCallback(async () => {
    await Promise.all([refreshList(), refreshOffers()]);
  }, [refreshList, refreshOffers]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const showEarlier = useCallback(async () => {
    if (!nextBefore) return;
    try {
      const page = await api.listAlternatives(projectId, { before: nextBefore });
      setList((current) => [...(current ?? []), ...page.alternatives.filter((a) => !(current ?? []).some((c) => c.alternative_id === a.alternative_id))]);
      setNextBefore(page.next_before);
      remember(page.alternatives);
    } catch (error) {
      setListError(error);
      onError(error);
    }
  }, [api, projectId, nextBefore, remember, onError]);

  /** Create with a fresh request key, retried on a network failure with the same key (§12; D109). */
  const create = useCallback(
    async (body: Omit<CreateAlternativeRequest, "request_key">): Promise<Alternative> => {
      const request: CreateAlternativeRequest = { ...body, request_key: crypto.randomUUID() };
      try {
        const { body: record } = await withKeyRetry(() => api.createAlternative(projectId, request));
        remember([record]);
        void refreshList();
        return record;
      } catch (error) {
        if (hasDetail(error, "ALTERNATIVE_LIMIT")) void refreshList();
        if (hasDetail(error, "READY_MADE_NOT_OFFERED")) void refreshOffers();
        throw error;
      }
    },
    [api, projectId, remember, refreshList, refreshOffers],
  );

  const discard = useCallback(
    async (alternativeId: string): Promise<Alternative> => {
      const record = await api.discardAlternative(projectId, alternativeId);
      remember([record]);
      void refreshList();
      return record;
    },
    [api, projectId, remember, refreshList],
  );

  const recreate = useCallback(
    async (alternativeId: string): Promise<Alternative> => {
      const key = crypto.randomUUID();
      const { body: record } = await withKeyRetry(() => api.recreateAlternative(projectId, alternativeId, { request_key: key, label: null }));
      remember([record]);
      void refreshList();
      return record;
    },
    [api, projectId, remember, refreshList],
  );

  /** A record with its stored steps (summaries carry none). */
  const getRecord = useCallback(
    async (alternativeId: string, version?: number): Promise<Alternative> => {
      const record = await api.getAlternative(projectId, alternativeId, version);
      if (version === undefined) remember([record]);
      return record;
    },
    [api, projectId, remember],
  );

  const openCount = useMemo(() => (list ?? []).filter((a) => a.status === "open").length, [list]);
  const labelOf = useCallback((id: string) => byId[id]?.label, [byId]);

  return {
    list,
    nextBefore,
    listError,
    showEarlier,
    byId,
    remember,
    labelOf,
    offers,
    offersError,
    refresh,
    refreshList,
    refreshOffers,
    create,
    discard,
    recreate,
    getRecord,
    openCount,
    atLimit: list !== null && openCount >= OPEN_LIMIT,
  };
}

export type Alternatives = ReturnType<typeof useAlternatives>;
