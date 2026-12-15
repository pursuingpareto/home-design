/**
 * Typed API client (openapi-fetch over the generated paths; UI-001 §8, item 2). Every error becomes an
 * ApiError carrying the interfaces.md §7 envelope, so callers branch on stable codes only.
 */

import createClient from "openapi-fetch";

import type { paths } from "./schema";
import type {
  AiStatus,
  Alternative,
  AlternativeList,
  AlternativeStep,
  AlternativeStepPreview,
  AlternativeViews,
  Comparison,
  CreateAlternativeRequest,
  DataReadiness,
  ReadyMadeOffers,
  StoredTargets,
  Targets,
  TargetsSet,
  ArtifactType,
  Command,
  CarbonBook,
  CarbonBookSet,
  CommitResponse,
  ErrorBody,
  ErrorDetail,
  Manifest,
  PayloadByType,
  PreviewResponse,
  PriceBook,
  PriceBookSet,
  ProjectResponse,
  ProjectSummary,
  ProposalList,
  ProposalRecord,
  ProposalViews,
  RevisionSummary,
  SetSiteResponse,
  Site,
  SiteLookupStatus,
  Snapshot,
  StoredCarbonBook,
  StoredPriceBook,
  TypedEnvelope,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ErrorDetail[];
  readonly requestId: string | null;
  /** A 429's `Retry-After`, in whole seconds, or null (UI-005 §11). */
  readonly retryAfterSeconds: number | null;

  constructor(status: number, body: Partial<ErrorBody> | null, fallback: string, retryAfterSeconds: number | null = null) {
    super(body?.message ?? fallback);
    this.name = "ApiError";
    this.status = status;
    this.code = body?.code ?? (status === 0 ? "NETWORK" : "INTERNAL");
    this.details = body?.details ?? [];
    this.requestId = body?.request_id ?? null;
    this.retryAfterSeconds = retryAfterSeconds;
  }

  get isNetwork(): boolean {
    return this.status === 0;
  }
}

type Fetch = typeof fetch;

export interface ApiOptions {
  baseUrl?: string;
  token: () => string | null;
  fetch?: Fetch;
}

interface Result<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

async function unwrap<T>(request: Promise<Result<T>>): Promise<{ data: T; status: number }> {
  let result: Result<T>;
  try {
    result = await request;
  } catch (error) {
    throw new ApiError(0, null, error instanceof Error ? error.message : "Network error");
  }
  const { data, error, response } = result;
  if (!response.ok) {
    const body = (error as { error?: Partial<ErrorBody> } | undefined)?.error ?? null;
    const retryAfter = response.headers.get("retry-after");
    const seconds = retryAfter !== null && /^\d+$/.test(retryAfter.trim()) ? Number(retryAfter.trim()) : null;
    throw new ApiError(response.status, { request_id: response.headers.get("x-request-id") ?? undefined, ...body }, response.statusText, seconds);
  }
  return { data: data as T, status: response.status };
}

export function createApi(options: ApiOptions) {
  const client = createClient<paths>({ baseUrl: options.baseUrl ?? "", fetch: options.fetch });
  client.use({
    onRequest({ request }) {
      const token = options.token();
      if (token) request.headers.set("Authorization", `Bearer ${token}`);
      return request;
    },
  });
  const project = (project_id: string) => ({ params: { path: { project_id } } });
  const proposal = (project_id: string, proposal_id: string) => ({ params: { path: { project_id, proposal_id } } });
  const alternative = (project_id: string, alternative_id: string) => ({ params: { path: { project_id, alternative_id } } });

  return {
    async listProjects(): Promise<ProjectSummary[]> {
      return (await unwrap(client.GET("/api/v1/projects"))).data.projects;
    },
    async createProject(commandId: string): Promise<{ body: CommitResponse; status: number }> {
      const { data, status } = await unwrap(
        client.POST("/api/v1/projects", { body: { command_id: commandId, type: "CreateReferenceProject", args: {} } }),
      );
      return { body: data, status };
    },
    async getProject(projectId: string): Promise<ProjectResponse> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}", project(projectId)))).data;
    },
    async listRevisions(projectId: string): Promise<RevisionSummary[]> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/revisions", project(projectId)))).data.revisions;
    },
    async getRevision(projectId: string, revisionId: string): Promise<Snapshot> {
      const request = client.GET("/api/v1/projects/{project_id}/revisions/{revision_id}", {
        params: { path: { project_id: projectId, revision_id: revisionId } },
      });
      return (await unwrap(request)).data;
    },
    async preview(projectId: string, command: Command): Promise<PreviewResponse> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/commands/preview", { ...project(projectId), body: command }))).data;
    },
    async commit(projectId: string, command: Command, previewToken: string | null): Promise<{ body: CommitResponse; status: number }> {
      const { data, status } = await unwrap(
        client.POST("/api/v1/projects/{project_id}/commands/commit", {
          ...project(projectId),
          body: { command, preview_token: previewToken },
        }),
      );
      return { body: data, status };
    },
    async manifest(projectId: string, revisionId?: string): Promise<Manifest> {
      const request = client.GET("/api/v1/projects/{project_id}/artifacts", {
        params: { path: { project_id: projectId }, query: revisionId ? { revision_id: revisionId } : {} },
      });
      return (await unwrap(request)).data;
    },
    async artifact<T extends ArtifactType>(projectId: string, type: T, revisionId?: string): Promise<TypedEnvelope<PayloadByType[T]>> {
      const request = client.GET("/api/v1/projects/{project_id}/artifacts/{artifact_type}", {
        params: { path: { project_id: projectId, artifact_type: type }, query: revisionId ? { revision_id: revisionId } : {} },
      });
      return (await unwrap(request)).data as TypedEnvelope<PayloadByType[T]>;
    },
    async getPriceBook(projectId: string): Promise<StoredPriceBook | null> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/price-book", project(projectId)))).data.price_book;
    },
    async setPriceBook(projectId: string, book: PriceBook): Promise<PriceBookSet> {
      return (await unwrap(client.PUT("/api/v1/projects/{project_id}/price-book", { ...project(projectId), body: book }))).data;
    },
    // --- VS-04 the owner's carbon factors and the private site (UI-006 §13) ---
    async getCarbonBook(projectId: string): Promise<StoredCarbonBook | null> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/carbon-book", project(projectId)))).data.carbon_book;
    },
    async setCarbonBook(projectId: string, book: CarbonBook): Promise<CarbonBookSet> {
      return (await unwrap(client.PUT("/api/v1/projects/{project_id}/carbon-book", { ...project(projectId), body: book }))).data;
    },
    async getSite(projectId: string): Promise<Site | null> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/site", project(projectId)))).data.site;
    },
    /** Coordinates are sent as given, unrounded (UI-006 §5.4); never retried automatically (D145). */
    async setSite(projectId: string, point: { latitude: number; longitude: number }): Promise<SetSiteResponse> {
      return (await unwrap(client.PUT("/api/v1/projects/{project_id}/site", { ...project(projectId), body: point }))).data;
    },
    async deleteSite(projectId: string): Promise<void> {
      await unwrap(client.DELETE("/api/v1/projects/{project_id}/site", project(projectId)));
    },
    async siteLookupStatus(): Promise<SiteLookupStatus> {
      return (await unwrap(client.GET("/api/v1/site-lookup"))).data;
    },
    // --- VS-03 proposals (UI-005 §11; ai-proposals.md §9) ---
    async aiStatus(): Promise<AiStatus> {
      return (await unwrap(client.GET("/api/v1/ai"))).data;
    },
    /** 201 for a new record; 200 with `replayed: true` for a retry with the same `request_key` (D109). */
    async createProposal(
      projectId: string,
      body: { request_key: string; request_text: string; follows_proposal_id: string | null },
    ): Promise<{ body: ProposalRecord; status: number }> {
      const { data, status } = await unwrap(client.POST("/api/v1/projects/{project_id}/proposals", { ...project(projectId), body }));
      return { body: data, status };
    },
    async listProposals(projectId: string, page: { limit?: number; before?: string } = {}): Promise<ProposalList> {
      const query: { limit?: string; before?: string } = {};
      if (page.limit !== undefined) query.limit = String(page.limit);
      if (page.before !== undefined) query.before = page.before;
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/proposals", { params: { path: { project_id: projectId }, query } }))).data;
    },
    async getProposal(projectId: string, proposalId: string): Promise<ProposalRecord> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/proposals/{proposal_id}", proposal(projectId, proposalId)))).data;
    },
    async rejectProposal(projectId: string, proposalId: string): Promise<ProposalRecord> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/proposals/{proposal_id}/reject", { ...proposal(projectId, proposalId), body: {} }))).data;
    },
    /** The candidate's views, with the `command_id` of the `ApplyProposal` preview (API-002 §8; D094). */
    async proposalViews(projectId: string, proposalId: string, commandId: string): Promise<ProposalViews> {
      const request = client.GET("/api/v1/projects/{project_id}/proposals/{proposal_id}/views", {
        params: { path: { project_id: projectId, proposal_id: proposalId }, query: { command_id: commandId } },
      });
      return (await unwrap(request)).data as ProposalViews;
    },
    // --- VS-04 alternatives, the comparison, targets, and the data readiness list (UI-007 §14; ALT-001) ---
    async listAlternatives(projectId: string, page: { before?: string } = {}): Promise<AlternativeList> {
      const query: { before?: string } = page.before !== undefined ? { before: page.before } : {};
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/alternatives", { params: { path: { project_id: projectId }, query } }))).data;
    },
    async getAlternative(projectId: string, alternativeId: string, version?: number): Promise<Alternative> {
      const request = client.GET("/api/v1/projects/{project_id}/alternatives/{alternative_id}", {
        params: { path: { project_id: projectId, alternative_id: alternativeId }, query: version !== undefined ? { version: String(version) } : {} },
      });
      return (await unwrap(request)).data;
    },
    async readyMadeOffers(projectId: string): Promise<ReadyMadeOffers> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/alternatives/ready-made", project(projectId)))).data;
    },
    /** 201 for a new record; 200 with `replayed: true` for a retry with the same `request_key` (D109). */
    async createAlternative(projectId: string, body: CreateAlternativeRequest): Promise<{ body: Alternative; status: number }> {
      const { data, status } = await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives", { ...project(projectId), body }));
      return { body: data, status };
    },
    async previewAlternativeStep(projectId: string, alternativeId: string, body: { version: number; step: AlternativeStep }): Promise<AlternativeStepPreview> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps/preview", { ...alternative(projectId, alternativeId), body }))).data;
    },
    async appendAlternativeStep(projectId: string, alternativeId: string, body: { request_key: string; version: number; step: AlternativeStep }): Promise<Alternative> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps", { ...alternative(projectId, alternativeId), body }))).data;
    },
    async removeLastAlternativeStep(projectId: string, alternativeId: string, body: { request_key: string; version: number }): Promise<Alternative> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps/remove-last", { ...alternative(projectId, alternativeId), body }))).data;
    },
    async discardAlternative(projectId: string, alternativeId: string): Promise<Alternative> {
      return (await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives/{alternative_id}/discard", { ...alternative(projectId, alternativeId), body: {} }))).data;
    },
    async recreateAlternative(projectId: string, alternativeId: string, body: { request_key: string; label: string | null }): Promise<{ body: Alternative; status: number }> {
      const { data, status } = await unwrap(client.POST("/api/v1/projects/{project_id}/alternatives/{alternative_id}/recreate", { ...alternative(projectId, alternativeId), body }));
      return { body: data, status };
    },
    /** The candidate's snapshot, for the editors on the alternative's route (UI-007 §6). */
    async alternativeSnapshot(projectId: string, alternativeId: string, version?: number): Promise<Snapshot> {
      const request = client.GET("/api/v1/projects/{project_id}/alternatives/{alternative_id}/snapshot", {
        params: { path: { project_id: projectId, alternative_id: alternativeId }, query: version !== undefined ? { version: String(version) } : {} },
      });
      return (await unwrap(request)).data;
    },
    async alternativeViews(projectId: string, alternativeId: string, version?: number): Promise<AlternativeViews> {
      const request = client.GET("/api/v1/projects/{project_id}/alternatives/{alternative_id}/views", {
        params: { path: { project_id: projectId, alternative_id: alternativeId }, query: version !== undefined ? { version: String(version) } : {} },
      });
      return (await unwrap(request)).data as AlternativeViews;
    },
    async alternativeArtifact<T extends ArtifactType>(projectId: string, alternativeId: string, type: T, version?: number): Promise<TypedEnvelope<PayloadByType[T]>> {
      const request = client.GET("/api/v1/projects/{project_id}/alternatives/{alternative_id}/artifacts/{artifact_type}", {
        params: { path: { project_id: projectId, alternative_id: alternativeId, artifact_type: type }, query: version !== undefined ? { version: String(version) } : {} },
      });
      return (await unwrap(request)).data as TypedEnvelope<PayloadByType[T]>;
    },
    /** Every open alternative, oldest first (no `alternatives` parameter; UI-007 §7.1). */
    async comparison(projectId: string): Promise<Comparison> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/comparison", project(projectId)))).data;
    },
    async getTargets(projectId: string): Promise<StoredTargets | null> {
      return (await unwrap(client.GET("/api/v1/projects/{project_id}/targets", project(projectId)))).data.targets;
    },
    async setTargets(projectId: string, body: Targets): Promise<TargetsSet> {
      return (await unwrap(client.PUT("/api/v1/projects/{project_id}/targets", { ...project(projectId), body }))).data;
    },
    async dataReadiness(projectId: string, revisionId?: string): Promise<DataReadiness> {
      const request = client.GET("/api/v1/projects/{project_id}/data-readiness", {
        params: { path: { project_id: projectId }, query: revisionId ? { revision_id: revisionId } : {} },
      });
      return (await unwrap(request)).data;
    },
  };
}

export type Api = ReturnType<typeof createApi>;

/**
 * A create, append, remove-last, or recreate with one request key: a network failure is retried with the same key,
 * up to 3 attempts in all, so a replay returns the stored record and nothing is made twice (UI-007 §12; D109, D119).
 */
export async function withKeyRetry<T>(send: () => Promise<T>, attempts = 3): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await send();
    } catch (error) {
      if (!(error instanceof ApiError) || !error.isNetwork || attempt >= attempts) throw error;
    }
  }
}

/**
 * Commit, retrying in-transit failures with the **same** command (same `command_id`), so an earlier
 * success comes back as `replayed` instead of a duplicate (interfaces.md §4; UI-001 §5, step 4).
 */
export async function commitWithRetry(
  api: Api,
  projectId: string,
  command: Command,
  previewToken: string | null,
  attempts = 3,
): Promise<{ body: CommitResponse; status: number }> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await api.commit(projectId, command, previewToken);
    } catch (error) {
      if (!(error instanceof ApiError) || !error.isNetwork || attempt >= attempts) throw error;
    }
  }
}
