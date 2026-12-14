// Generated from docs/architecture/schemas/openapi.v1.json by scripts/generate-api.mjs. Do not edit by hand.

export interface paths {
    "/api/v1/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Whether the AI is available and which provider and model it uses (API-002 §9.1; D111) */
        get: operations["getAiStatus"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The caller's own projects, newest first (UI-001 §8.1) */
        get: operations["listProjects"];
        put?: never;
        /** Create a reference project (interfaces.md §2, §4) */
        post: operations["createProject"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Project metadata, head, and the caller's permissions */
        get: operations["getProject"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Alternative summaries, newest first, every status (ALT-001 §11) */
        get: operations["listAlternatives"];
        put?: never;
        /** Create an alternative on the current design: empty, ready-made, or kept from an open proposal (ALT-001 §5.1) */
        post: operations["createAlternative"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/ready-made": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The ready-made switches that change the current design, with their steps (ALT-001 §5.5) */
        get: operations["getReadyMadeAlternatives"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** An alternative with one version's steps (the latest by default) and its derived status (ALT-001 §11) */
        get: operations["getAlternative"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/artifacts/{artifact_type}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One artifact of the candidate, not stored, `head: false`: the comparison's detailed view (ALT-001 §8.7) */
        get: operations["getAlternativeArtifact"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/discard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Discard an open or out-of-date alternative; a repeated discard returns the record unchanged (ALT-001 §6.3) */
        post: operations["discardAlternative"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/recreate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Recreate an out-of-date alternative on the current design, all steps or nothing (ALT-001 §6.2; D171) */
        post: operations["recreateAlternative"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/snapshot": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The alternative's candidate snapshot, as RFC 8785 canonical bytes; not a stored revision (ALT-001 §8.7) */
        get: operations["getAlternativeSnapshot"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Append a step: validated on the candidate, stored as the next version (ALT-001 §5.2) */
        post: operations["appendAlternativeStep"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview one step on the alternative's candidate, as if sent alone; writes nothing, issues no token (ALT-001 §5.2) */
        post: operations["previewAlternativeStep"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/steps/remove-last": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Store the next version without the last step (ALT-001 §6.4; D170) */
        post: operations["removeLastAlternativeStep"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/alternatives/{alternative_id}/views": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The candidate's plan2d and mesh3d, not stored (ALT-001 §8.7; D094, D117) */
        get: operations["getAlternativeViews"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/artifacts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Artifact status manifest (artifacts.md §3); the head when revision_id is omitted */
        get: operations["getArtifactManifest"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/artifacts/{artifact_type}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One derived artifact (artifacts.md §2); derived on read when missing or stale */
        get: operations["getArtifact"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/carbon-book": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The current carbon book, or null */
        get: operations["getCarbonBook"];
        /** Set a new carbon-book version: the owner's carbon factors (artifacts.md §8B; ENV-001 §8; D167) */
        put: operations["setCarbonBook"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/commands/commit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Commit a command (interfaces.md §4) */
        post: operations["commitCommand"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/commands/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview a command without writing anything (interfaces.md §3) */
        post: operations["previewCommand"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/comparison": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The current design beside up to three open alternatives, derived on request and never stored (ALT-001 §8; D139) */
        get: operations["getComparison"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/data-readiness": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What a revision's figures still lack: missing prices, carbon factors, and check inputs, and which tables hold test values (ALT-001 §10; D172) */
        get: operations["getDataReadiness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/price-book": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The current price book, or null */
        get: operations["getPriceBook"];
        /** Set a new price-book version: the owner's overrides, format 2 only (artifacts.md §8.2; EST-002 §7.3) */
        put: operations["setPriceBook"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/proposals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Proposal summaries, newest first (API-002 §7.2) */
        get: operations["listProposals"];
        put?: never;
        /** Ask the AI for a proposal; stores and returns its record whatever the outcome (API-002 §6) */
        post: operations["createProposal"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/proposals/{proposal_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A proposal record with its derived status (API-002 §7.1) */
        get: operations["getProposal"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/proposals/{proposal_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reject an open proposal (API-002 §7.3); a repeated reject returns the record unchanged */
        post: operations["rejectProposal"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/proposals/{proposal_id}/views": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The candidate's plan2d and mesh3d, on the proposal's base, not stored (API-002 §8; D094) */
        get: operations["getProposalViews"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/revisions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Revision history, ordered by sequence */
        get: operations["listRevisions"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/revisions/{revision_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** An immutable snapshot, as its RFC 8785 canonical bytes (D029, D030) */
        get: operations["getRevision"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/site": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The project's private site, or null (SITE-001 §6.2) */
        get: operations["getSite"];
        /** Set or replace the project's private site and look up its snow load and elevation once (SITE-001 §6.1) */
        put: operations["setSite"];
        post?: never;
        /** Delete the project's site and its results; a repeated delete is harmless (SITE-001 §6.3) */
        delete: operations["deleteSite"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/targets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The current targets, or null */
        get: operations["getTargets"];
        /** Set a new version of the owner's targets: compared, never enforced; not a command (ALT-001 §9; D141) */
        put: operations["setTargets"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/site-lookup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Which services the site lookup uses, for the disclosure, and its limit (SITE-001 §6.5) */
        get: operations["getSiteLookupStatus"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AddOpening */
        AddOpening: {
            args: components["schemas"]["AddOpeningArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "AddOpening";
        };
        /**
         * AddOpeningArgs
         * @description D069: a rough opening in one wall (MODEL-006 §8.2); all required.
         */
        AddOpeningArgs: {
            /** Height M */
            height_m: number;
            /** Offset M */
            offset_m: number;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /** Sill Height M */
            sill_height_m: number;
            /** Wall Id */
            wall_id: string;
            /** Width M */
            width_m: number;
        };
        /** AddOpeningStep */
        AddOpeningStep: {
            args: components["schemas"]["_AddOpeningStepArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "AddOpening";
        };
        /** AddSection */
        AddSection: {
            args: components["schemas"]["AddSectionArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "AddSection";
        };
        /** AddSectionArgs */
        AddSectionArgs: {
            /** Actual Depth M */
            actual_depth_m: number;
            /** Actual Width M */
            actual_width_m: number;
            /** Nominal Label */
            nominal_label: string;
        };
        /** AddSectionStep */
        AddSectionStep: {
            args: components["schemas"]["AddSectionArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "AddSection";
        };
        /**
         * AiStatus
         * @description Whether the AI is available, and what the disclosure names (D096, D111).
         */
        AiStatus: {
            /** Available */
            available: boolean;
            /**
             * Engine
             * @description `scripted` or `anthropic`; null when the AI is off.
             */
            engine: string | null;
            /** Model */
            model: string | null;
            /**
             * Provider
             * @description The provider the browser names (`Anthropic`); null for the scripted engine and when off.
             */
            provider: string | null;
            /** Requests Per Hour */
            requests_per_hour: number | null;
        };
        /** AllowanceEntry */
        AllowanceEntry: {
            /** High Minor */
            high_minor: number;
            /** Low Minor */
            low_minor: number;
            /**
             * Source
             * @default null
             */
            source: string | null;
        };
        /** AllowanceExcluded */
        AllowanceExcluded: {
            /**
             * Excluded
             * @description The owner's reason, not empty (D136).
             */
            excluded: string;
        };
        /**
         * Allowances
         * @description Per category, an entered range or an exclusion with a reason; an absent category takes the table's row (§8).
         */
        Allowances: {
            /**
             * Permits
             * @default null
             */
            permits: (components["schemas"]["AllowanceEntry"] | components["schemas"]["AllowanceExcluded"]) | null;
            /**
             * Site Work
             * @default null
             */
            site_work: (components["schemas"]["AllowanceEntry"] | components["schemas"]["AllowanceExcluded"]) | null;
            /**
             * Subcontractors
             * @default null
             */
            subcontractors: (components["schemas"]["AllowanceEntry"] | components["schemas"]["AllowanceExcluded"]) | null;
        };
        /** AlternativeList */
        AlternativeList: {
            /**
             * Alternatives
             * @description Newest first, every status.
             */
            alternatives: components["schemas"]["AlternativeSummary"][];
            /** Next Before */
            next_before: string | null;
        };
        /** AlternativeOrigin */
        AlternativeOrigin: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "user" | "proposal" | "ready_made" | "recreated";
            /** Proposal Id */
            proposal_id?: string | null;
            /** Ready Made */
            ready_made?: ("other_wall_assembly" | "engineered_connections" | "traditional_connections") | null;
            /** Recreated From */
            recreated_from?: string | null;
            /** Recreated From Version */
            recreated_from_version?: number | null;
        };
        /** AlternativeRecord */
        AlternativeRecord: {
            /** Actor Id */
            actor_id: string;
            /** Alternative Id */
            alternative_id: string;
            /** Base Revision Id */
            base_revision_id: string;
            /**
             * Change
             * @enum {string}
             */
            change: "created" | "appended" | "removed_last";
            /** Closed At */
            closed_at: string | null;
            /** Created At */
            created_at: string;
            /** Label */
            label: string;
            /** Latest Version */
            latest_version: number;
            origin: components["schemas"]["AlternativeOrigin"];
            /** Project Id */
            project_id: string;
            /**
             * Replayed
             * @description Present (true) only for an idempotent retry.
             */
            replayed?: true | null;
            /** Request Key */
            request_key: string;
            /**
             * Revision Id
             * @description `chosen` only: the revision choosing it created.
             */
            revision_id: string | null;
            /**
             * Status
             * @description Derived on read (ALT-001 §4).
             * @enum {string}
             */
            status: "open" | "out_of_date" | "chosen" | "discarded";
            /** Step Count */
            step_count: number;
            /**
             * Steps
             * @description As stored, step references unresolved (D101).
             */
            steps: (components["schemas"]["SetFootprintDimensionsStep"] | components["schemas"]["SetStoryHeightsStep"] | components["schemas"]["SetGableRoofParametersStep"] | components["schemas"]["SetTimberGridStep"] | components["schemas"]["SetMemberSectionStep"] | components["schemas"]["SetFrameParametersStep"] | components["schemas"]["SetConnectionTypeStep"] | components["schemas"]["AddSectionStep"] | components["schemas"]["SetWallAssemblyStep"] | components["schemas"]["AddOpeningStep"] | components["schemas"]["SetOpeningStep"] | components["schemas"]["RemoveOpeningStep"])[];
            /**
             * Version
             * @description The version these steps are (the latest unless `version` was asked for).
             */
            version: number;
            /** Version Created At */
            version_created_at: string;
            /**
             * Warnings
             * @description `PRELIMINARY_UNVERIFIED`, and `AI_GENERATED_UNVERIFIED` for origin `proposal`.
             */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /**
         * AlternativeStepPreview
         * @description The preview body of one step on the alternative's candidate (interfaces.md §3), without a token: nothing it previews changes the head.
         */
        AlternativeStepPreview: {
            /** Base Revision Id */
            base_revision_id: string;
            /** Changes */
            changes: components["schemas"]["FieldChange"][];
            /** Classification */
            classification: string;
            /** Classification Version */
            classification_version: string;
            /** Command Hash */
            command_hash: string;
            /** Confirmation Required */
            confirmation_required: boolean;
            connections: components["schemas"]["ConnectionChanges"];
            /** Impacted Artifacts */
            impacted_artifacts: ("plan2d" | "mesh3d" | "timber_schedule" | "assembly_schedule" | "preliminary_estimate" | "structural_checks" | "embodied_carbon")[];
            /** Is Noop */
            is_noop: boolean;
            members: components["schemas"]["MemberChanges"];
            /** Revision Id */
            revision_id: string | null;
            /** Steps */
            steps: components["schemas"]["PreviewStep"][] | null;
            wall_framing: components["schemas"]["WallFramingChanges"];
            walls: components["schemas"]["WallChanges"];
            /** Warnings */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /**
         * AlternativeStepPreviewRequest
         * @description ALT-001 §5.2: one step, previewed on the candidate of `version`.
         */
        AlternativeStepPreviewRequest: {
            /** Step */
            step: components["schemas"]["SetFootprintDimensionsStep"] | components["schemas"]["SetStoryHeightsStep"] | components["schemas"]["SetGableRoofParametersStep"] | components["schemas"]["SetTimberGridStep"] | components["schemas"]["SetMemberSectionStep"] | components["schemas"]["SetFrameParametersStep"] | components["schemas"]["SetConnectionTypeStep"] | components["schemas"]["AddSectionStep"] | components["schemas"]["SetWallAssemblyStep"] | components["schemas"]["AddOpeningStep"] | components["schemas"]["SetOpeningStep"] | components["schemas"]["RemoveOpeningStep"];
            /** Version */
            version: number;
        };
        /** AlternativeSummary */
        AlternativeSummary: {
            /** Actor Id */
            actor_id: string;
            /** Alternative Id */
            alternative_id: string;
            /** Base Revision Id */
            base_revision_id: string;
            /** Closed At */
            closed_at: string | null;
            /** Created At */
            created_at: string;
            /** Label */
            label: string;
            /** Latest Version */
            latest_version: number;
            origin: components["schemas"]["AlternativeOrigin"];
            /** Project Id */
            project_id: string;
            /** Request Key */
            request_key: string;
            /**
             * Revision Id
             * @description `chosen` only: the revision choosing it created.
             */
            revision_id: string | null;
            /**
             * Status
             * @description Derived on read (ALT-001 §4).
             * @enum {string}
             */
            status: "open" | "out_of_date" | "chosen" | "discarded";
            /** Step Count */
            step_count: number;
            /**
             * Warnings
             * @description `PRELIMINARY_UNVERIFIED`, and `AI_GENERATED_UNVERIFIED` for origin `proposal`.
             */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /**
         * AlternativeViews
         * @description The candidate's views (D094, D117), not stored.
         */
        AlternativeViews: {
            /** Alternative Id */
            alternative_id: string;
            /** Base Revision Id */
            base_revision_id: string;
            mesh3d: components["schemas"]["ArtifactEnvelope"];
            plan2d: components["schemas"]["ArtifactEnvelope"];
            /**
             * Revision Id
             * @description The candidate's revision ID: not a stored revision.
             */
            revision_id: string;
            /** Version */
            version: number;
        };
        /** AnalysisTable */
        AnalysisTable: {
            /** Source */
            source: string;
            /** Table */
            table: string;
            /** Test Values */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /** AppendAlternativeStepRequest */
        AppendAlternativeStepRequest: {
            /**
             * Request Key
             * @description A canonical UUID: the idempotency key of this append, per alternative.
             */
            request_key: string;
            /** Step */
            step: components["schemas"]["SetFootprintDimensionsStep"] | components["schemas"]["SetStoryHeightsStep"] | components["schemas"]["SetGableRoofParametersStep"] | components["schemas"]["SetTimberGridStep"] | components["schemas"]["SetMemberSectionStep"] | components["schemas"]["SetFrameParametersStep"] | components["schemas"]["SetConnectionTypeStep"] | components["schemas"]["AddSectionStep"] | components["schemas"]["SetWallAssemblyStep"] | components["schemas"]["AddOpeningStep"] | components["schemas"]["SetOpeningStep"] | components["schemas"]["RemoveOpeningStep"];
            /**
             * Version
             * @description The latest version, as the editor read it (409 `ALTERNATIVE_VERSION_CONFLICT` otherwise).
             */
            version: number;
        };
        /** ApplyAlternative */
        ApplyAlternative: {
            args: components["schemas"]["ApplyAlternativeArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "ApplyAlternative";
        };
        /**
         * ApplyAlternativeArgs
         * @description ALT-001 §7 (D138): the alternative whose steps are applied, and the version the user confirmed.
         */
        ApplyAlternativeArgs: {
            /** Alternative Id */
            alternative_id: string;
            /** Version */
            version: number;
        };
        /** ApplyProposal */
        ApplyProposal: {
            args: components["schemas"]["ApplyProposalArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "ApplyProposal";
        };
        /**
         * ApplyProposalArgs
         * @description D092: the proposal whose stored steps are applied (MODEL-007 §5.1).
         */
        ApplyProposalArgs: {
            /** Proposal Id */
            proposal_id: string;
        };
        /** AreaWeightedFigure */
        AreaWeightedFigure: {
            /** Missing Inputs */
            missing_inputs: components["schemas"]["MissingInput"][];
            /** Net Area M2 */
            net_area_m2: number;
            /** R Value M2 K W */
            r_value_m2_k_w: number | null;
            /** U Value W M2 K */
            u_value_w_m2_k: number | null;
            /** Ua W K */
            ua_w_k: number | null;
        };
        /**
         * VS-01 artifact envelope (artifacts.md §2)
         * @description Common envelope for every artifact response (artifacts.md §2).
         */
        ArtifactEnvelope: {
            /**
             * Artifact Type
             * @enum {string}
             */
            artifact_type: "plan2d" | "mesh3d" | "timber_schedule" | "assembly_schedule" | "preliminary_estimate" | "structural_checks" | "embodied_carbon";
            /**
             * @default {
             *       "construction_approved": false,
             *       "permit_ready": false,
             *       "structurally_verified": false
             *     }
             */
            claims: components["schemas"]["Claims"];
            error: components["schemas"]["Message"] | null;
            /** Generated At */
            generated_at: string | null;
            /** Generator Id */
            generator_id: string | null;
            /** Generator Version */
            generator_version: string | null;
            /** Head */
            head: boolean;
            /** Input Fingerprint */
            input_fingerprint: string | null;
            /** Payload */
            payload?: {
                [key: string]: unknown;
            } | null;
            /** Project Id */
            project_id: string;
            /**
             * Schema Version
             * @default 1
             * @constant
             */
            schema_version: 1;
            /** Source Revision Id */
            source_revision_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "MISSING" | "QUEUED" | "COMPUTING" | "CURRENT" | "FAILED" | "STALE" | "UNAVAILABLE" | "SUPERSEDED";
            /**
             * Suitability
             * @default preliminary
             * @constant
             */
            suitability: "preliminary";
            /** Warnings */
            warnings: components["schemas"]["Message"][];
        };
        /**
         * AssemblyDefinition
         * @description A fixed layered wall definition, a catalog record (D067; MODEL-006 §4.3).
         */
        AssemblyDefinition: {
            /**
             * Family
             * @enum {string}
             */
            family: "STRAW_BALE" | "STUD_INFILL";
            /** Id */
            id: string;
            /** Installation Note */
            installation_note: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "AssemblyDefinition";
            /** Label */
            label: string;
            /** Layers */
            layers: components["schemas"]["Layer"][];
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Unverified Climate Details */
            unverified_climate_details: string[];
        };
        /**
         * AssemblyOpeningRow
         * @description No position (ART-003 §4.3): positions belong to the views.
         */
        AssemblyOpeningRow: {
            /** Area M2 */
            area_m2: number;
            /** Has Jacks */
            has_jacks: boolean;
            /** Height M */
            height_m: number;
            /** Opening Id */
            opening_id: string;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /** Wall Id */
            wall_id: string;
            /** Wall Key */
            wall_key: string;
            /** Width M */
            width_m: number;
        };
        /** assembly_schedule payload (artifacts.md §7A) */
        AssemblySchedulePayload: {
            /** Assumptions */
            assumptions: components["schemas"]["Assumption"][];
            /** Definition Aggregates */
            definition_aggregates: components["schemas"]["DefinitionAggregate"][];
            /** Definitions */
            definitions: components["schemas"]["DefinitionEntry"][];
            /** Framing Aggregates */
            framing_aggregates: components["schemas"]["FramingAggregate"][];
            /** Layer Aggregates */
            layer_aggregates: components["schemas"]["LayerAggregate"][];
            /** Opening Aggregates */
            opening_aggregates: components["schemas"]["OpeningAggregate"][];
            /** Openings */
            openings: components["schemas"]["AssemblyOpeningRow"][];
            /**
             * Quantity Basis
             * @default reference
             * @constant
             */
            quantity_basis: "reference";
            thermal: components["schemas"]["ThermalFigures"];
            totals: components["schemas"]["AssemblyTotals"];
            /**
             * @default {
             *       "area": "m2",
             *       "count": "1",
             *       "heat_flow": "W/K",
             *       "length": "m",
             *       "thermal_resistance": "m2.K/W",
             *       "thermal_transmittance": "W/(m2.K)",
             *       "volume": "m3"
             *     }
             */
            units: components["schemas"]["AssemblyUnits"];
            /** Wall Framing */
            wall_framing: components["schemas"]["WallFramingRow"][];
            /** Walls */
            walls: components["schemas"]["AssemblyWallRow"][];
        };
        /** AssemblyTotals */
        AssemblyTotals: {
            /** Framing Face Area M2 */
            framing_face_area_m2: number;
            /** Gross Area M2 */
            gross_area_m2: number;
            /** Net Area M2 */
            net_area_m2: number;
            /** Opening Area M2 */
            opening_area_m2: number;
            /** Opening Count */
            opening_count: number;
            /** Wall Count */
            wall_count: number;
        };
        /** AssemblyUnits */
        AssemblyUnits: {
            /**
             * Area
             * @default m2
             * @constant
             */
            area: "m2";
            /**
             * Count
             * @default 1
             * @constant
             */
            count: "1";
            /**
             * Heat Flow
             * @default W/K
             * @constant
             */
            heat_flow: "W/K";
            /**
             * Length
             * @default m
             * @constant
             */
            length: "m";
            /**
             * Thermal Resistance
             * @default m2.K/W
             * @constant
             */
            thermal_resistance: "m2.K/W";
            /**
             * Thermal Transmittance
             * @default W/(m2.K)
             * @constant
             */
            thermal_transmittance: "W/(m2.K)";
            /**
             * Volume
             * @default m3
             * @constant
             */
            volume: "m3";
        };
        /** AssemblyWallRow */
        AssemblyWallRow: {
            /** Assembly Definition Id */
            assembly_definition_id: string;
            /** Assembly Label */
            assembly_label: string;
            /**
             * Elevation Side
             * @enum {string}
             */
            elevation_side: "south" | "north" | "west" | "east";
            /** Framing Face Area M2 */
            framing_face_area_m2: number;
            /** Framing Fraction */
            framing_fraction: number;
            /** Generation Key */
            generation_key: string;
            /** Gross Area M2 */
            gross_area_m2: number;
            /** Height M */
            height_m: number;
            /** Length M */
            length_m: number;
            /** Level Id */
            level_id: string;
            /** Level Index */
            level_index: number;
            /** Net Area M2 */
            net_area_m2: number;
            /** Opening Area M2 */
            opening_area_m2: number;
            /** R Value M2 K W */
            r_value_m2_k_w: number | null;
            /** U Value W M2 K */
            u_value_w_m2_k: number | null;
            /** Ua W K */
            ua_w_k: number | null;
            /** Wall Id */
            wall_id: string;
        };
        /** Assumption */
        Assumption: {
            /** Code */
            code: string;
            /** Message */
            message: string;
        };
        /** Boundary */
        Boundary: {
            /**
             * Label
             * @constant
             */
            label: "Materials' manufacture (A1–A3, cradle to gate)";
            /** Not Included */
            not_included: string[];
            /**
             * Stages
             * @constant
             */
            stages: "A1-A3";
        };
        /**
         * BuckFraming
         * @description A straw bale framing layer: bucks at openings, no girts in VS-02b (D066, D067).
         */
        BuckFraming: {
            /** Buck Section Id */
            buck_section_id: string;
            /** Framing Material Id */
            framing_material_id: string;
            framing_thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            /** Girt Count */
            girt_count: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "BUCK";
        };
        /** BuckFramingSummary */
        BuckFramingSummary: {
            /** Buck Section */
            buck_section: string;
            /** Framing Material Id */
            framing_material_id: string;
            /** Framing Material Name */
            framing_material_name: string;
            framing_thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            /** Girt Count */
            girt_count: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "BUCK";
        };
        /** Budget */
        Budget: {
            /** Amount Minor */
            amount_minor: number;
            /**
             * Currency
             * @constant
             */
            currency: "USD";
        };
        /** Building */
        Building: {
            /** Footprint Id */
            footprint_id: string;
            /** Frame System Id */
            frame_system_id: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Building";
            /** Level Ids */
            level_ids: string[];
            /** Name */
            name: string;
            /** Roof Id */
            roof_id: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 2;
            /** Wall System Id */
            wall_system_id: string;
        };
        /**
         * Carbon book (artifacts.md §8B)
         * @description A project's carbon book as submitted: the owner's carbon factors (artifacts.md §8B; ENV-001 §8; D167).
         */
        CarbonBook: {
            /** As Of */
            as_of: string;
            /**
             * Connections
             * @default []
             */
            connections: components["schemas"]["ConnectionFactor"][];
            /**
             * Format
             * @constant
             */
            format: 1;
            /**
             * Materials
             * @default []
             */
            materials: components["schemas"]["MaterialFactor"][];
            /** Source */
            source: string;
        };
        /** CarbonBookInfo */
        CarbonBookInfo: {
            /** As Of */
            as_of: string;
            /** Carbon Book Id */
            carbon_book_id: string;
            /** Carbon Book Version */
            carbon_book_version: number;
            /** Source */
            source: string;
        };
        /** CarbonBookResponse */
        CarbonBookResponse: {
            carbon_book: components["schemas"]["StoredCarbonBook"] | null;
        };
        /** CarbonBookSet */
        CarbonBookSet: {
            /** Carbon Book Id */
            carbon_book_id: string;
            /** Set At */
            set_at: string;
            /** Version */
            version: number;
        };
        /** CarbonRow */
        CarbonRow: {
            /** Missing */
            missing: string[];
            /**
             * Status
             * @enum {string}
             */
            status: "complete" | "partial" | "none" | "not_available";
            /** @description Beside the total, never subtracted (D137). */
            stored: components["schemas"]["StoredCarbon"] | null;
            /** @description Fossil A1–A3, only when complete. */
            totals: components["schemas"]["CarbonTotals"] | null;
        };
        /** CarbonTableInfo */
        CarbonTableInfo: {
            /** As Of */
            as_of: string;
            /** Region */
            region: string;
            /** Source */
            source: string;
            /** Table */
            table: string;
            /** Test Values */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /** CarbonTotals */
        CarbonTotals: {
            /** High Kg */
            high_kg: number;
            /** Low Kg */
            low_kg: number;
        };
        /** CatalogType */
        CatalogType: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Description */
            description: string;
            /**
             * Family
             * @enum {string}
             */
            family: "traditional" | "engineered";
        };
        /**
         * Category
         * @description One of FR-08's six (§10.1): ``priced`` (low and high), ``excluded`` (with the reason), or ``missing``.
         *
         *     Allowances carry D159's description and, when priced, where the range came from; the contingency carries its
         *     rate in basis points whenever it is known, even when missing for want of a complete subtotal (§9).
         */
        Category: {
            /** As Of */
            as_of: string | null;
            /**
             * Category
             * @enum {string}
             */
            category: "materials" | "labor" | "subcontractors" | "site_work" | "permits" | "contingency";
            /** Description */
            description: string | null;
            /** From */
            from: ("override" | "table") | null;
            /** High Bp */
            high_bp: number | null;
            /** High Minor */
            high_minor: number | null;
            /** Low Bp */
            low_bp: number | null;
            /** Low Minor */
            low_minor: number | null;
            /** Reason */
            reason: string | null;
            /** Region */
            region: string | null;
            /** Source */
            source: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "priced" | "excluded" | "missing";
        };
        /** ChangeCounts */
        ChangeCounts: {
            /** Added */
            added: number;
            /** Removed */
            removed: number;
            /** Updated */
            updated: number;
        };
        /** ChangesRow */
        ChangesRow: {
            /**
             * Changes
             * @description Field changes of authored records, as the confirmation dialog lists them.
             */
            changes: number;
            connections: components["schemas"]["ChangeCounts"];
            /** Is Noop */
            is_noop: boolean;
            members: components["schemas"]["ChangeCounts"];
            /** Step Count */
            step_count: number;
            wall_framing: components["schemas"]["ChangeCounts"];
            walls: components["schemas"]["ChangeCounts"];
        };
        /** ChecksBasis */
        ChecksBasis: {
            /** Dead Loads */
            dead_loads: components["schemas"]["DeadLoadUsed"][];
            /**
             * Design
             * @constant
             */
            design: "ASD";
            /** Design Value Rows */
            design_value_rows: {
                [key: string]: unknown;
            }[];
            /** Eave Overhang M */
            eave_overhang_m: number;
            /** Factors */
            factors: {
                [key: string]: number;
            };
            /** Live Loads */
            live_loads: {
                [key: string]: number | string;
            };
            /** Method */
            method: string;
            /** Pitch Rad */
            pitch_rad: number;
            site: components["schemas"]["ChecksSite"] | null;
            snow: components["schemas"]["SnowBasis"] | null;
            /** Standards */
            standards: string[];
            /** Tables */
            tables: components["schemas"]["AnalysisTable"][];
            /** Walls */
            walls: components["schemas"]["WallBasis"][];
        };
        /** ChecksReported */
        ChecksReported: {
            /** Unit */
            unit: string;
            /** Value */
            value: string;
        };
        /** ChecksSite */
        ChecksSite: {
            elevation: components["schemas"]["ChecksSiteElevation"];
            snow: components["schemas"]["ChecksSiteSnow"];
        };
        /** ChecksSiteElevation */
        ChecksSiteElevation: {
            /** Elevation M */
            elevation_m: number | null;
            /** Reason */
            reason: string | null;
            reported: components["schemas"]["ChecksReported"] | null;
            source: components["schemas"]["ChecksSource"];
            /**
             * Status
             * @enum {string}
             */
            status: "found" | "not_available";
        };
        /** ChecksSiteSnow */
        ChecksSiteSnow: {
            /** Ground Snow Load Kpa */
            ground_snow_load_kpa: number | null;
            /** Reason */
            reason: string | null;
            reported: components["schemas"]["ChecksReported"] | null;
            /** Retrieved On */
            retrieved_on: string | null;
            /** Risk Category */
            risk_category: number;
            source: components["schemas"]["ChecksSource"];
            /** Standard */
            standard: string;
            /**
             * Status
             * @enum {string}
             */
            status: "found" | "unsupported" | "not_available";
        };
        /** ChecksSource */
        ChecksSource: {
            /** Provider */
            provider: string;
            /** Test Values */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /** ChecksSummary */
        ChecksSummary: {
            /** Checked */
            checked: number;
            /** Connections Not Checked */
            connections_not_checked: number;
            /** Members */
            members: number;
            /** Missing Information */
            missing_information: number;
            /** Not Checked */
            not_checked: number;
            /** Over Capacity */
            over_capacity: number;
            /** Text */
            text: string;
            /** Within Estimated Loads */
            within_estimated_loads: number;
        };
        /** ChecksUnits */
        ChecksUnits: {
            /**
             * Force
             * @default kN
             * @constant
             */
            force: "kN";
            /**
             * Length
             * @default m
             * @constant
             */
            length: "m";
            /**
             * Moment
             * @default kN·m
             * @constant
             */
            moment: "kN·m";
            /**
             * Pressure
             * @default kPa
             * @constant
             */
            pressure: "kPa";
            /**
             * Stress
             * @default MPa
             * @constant
             */
            stress: "MPa";
        };
        /** Claims */
        Claims: {
            /**
             * Construction Approved
             * @default false
             * @constant
             */
            construction_approved: false;
            /**
             * Permit Ready
             * @default false
             * @constant
             */
            permit_ready: false;
            /**
             * Structurally Verified
             * @default false
             * @constant
             */
            structurally_verified: false;
        };
        /** ColumnSource */
        ColumnSource: {
            /** Alternative Id */
            alternative_id?: string | null;
            /** Base Revision Id */
            base_revision_id?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "current" | "alternative";
            /** Label */
            label?: string | null;
            /** Origin */
            origin?: ("user" | "proposal" | "ready_made" | "recreated") | null;
            /** Revision Id */
            revision_id?: string | null;
            /** Version */
            version?: number | null;
        };
        /** ColumnTargets */
        ColumnTargets: {
            budget?: components["schemas"]["TargetStanding"] | null;
            carbon?: components["schemas"]["TargetStanding"] | null;
            wall_heat_loss?: components["schemas"]["TargetStanding"] | null;
        };
        /**
         * Command
         * @description Any command envelope, discriminated by `type` (interfaces.md §2).
         */
        Command: components["schemas"]["CreateReferenceProject"] | components["schemas"]["SetFootprintDimensions"] | components["schemas"]["SetStoryHeights"] | components["schemas"]["SetGableRoofParameters"] | components["schemas"]["SetTimberGrid"] | components["schemas"]["SetMemberSection"] | components["schemas"]["SetFrameParameters"] | components["schemas"]["SetConnectionType"] | components["schemas"]["AddSection"] | components["schemas"]["UndoToRevision"] | components["schemas"]["SetWallAssembly"] | components["schemas"]["AddOpening"] | components["schemas"]["SetOpening"] | components["schemas"]["RemoveOpening"] | components["schemas"]["ApplyProposal"] | components["schemas"]["ApplyAlternative"];
        /** CommitRequest */
        CommitRequest: {
            /** Command */
            command: components["schemas"]["CreateReferenceProject"] | components["schemas"]["SetFootprintDimensions"] | components["schemas"]["SetStoryHeights"] | components["schemas"]["SetGableRoofParameters"] | components["schemas"]["SetTimberGrid"] | components["schemas"]["SetMemberSection"] | components["schemas"]["SetFrameParameters"] | components["schemas"]["SetConnectionType"] | components["schemas"]["AddSection"] | components["schemas"]["UndoToRevision"] | components["schemas"]["SetWallAssembly"] | components["schemas"]["AddOpening"] | components["schemas"]["SetOpening"] | components["schemas"]["RemoveOpening"] | components["schemas"]["ApplyProposal"] | components["schemas"]["ApplyAlternative"];
            /**
             * Preview Token
             * @description Required for consequential commands that are not no-ops (D047).
             * @default null
             */
            preview_token: string | null;
        };
        /** CommitResponse */
        CommitResponse: {
            /** Artifact Statuses */
            artifact_statuses: {
                [key: string]: "CURRENT" | "STALE" | "MISSING" | "UNAVAILABLE" | "FAILED";
            };
            /** Is Noop */
            is_noop: boolean;
            /** Operation Id */
            operation_id: string;
            /** Parent Revision Id */
            parent_revision_id: string | null;
            /** Project Id */
            project_id: string;
            /**
             * Replayed
             * @description Present (true) only for an idempotent retry.
             */
            replayed?: true | null;
            /** Revision Id */
            revision_id: string;
            /** Sequence */
            sequence: number;
        };
        /**
         * Comparison
         * @description D139's side-by-side comparison, derived on request and never stored (ALT-001 §8).
         */
        Comparison: {
            /**
             * Columns
             * @description Column 0 is the current design; then up to three open alternatives.
             */
            columns: components["schemas"]["ComparisonColumn"][];
            /** Head Revision Id */
            head_revision_id: string;
            lowest_carbon: components["schemas"]["Lowest"] | null;
            /** @description Null with fewer than two columns. */
            lowest_cost: components["schemas"]["Lowest"] | null;
            /** Project Id */
            project_id: string;
            targets: components["schemas"]["ComparisonTargets"] | null;
            /** Warnings */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /** ComparisonArtifact */
        ComparisonArtifact: {
            /** Generator Id */
            generator_id: string | null;
            /** Generator Version */
            generator_version: string | null;
            /** Input Fingerprint */
            input_fingerprint: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "CURRENT" | "STALE" | "MISSING" | "UNAVAILABLE" | "FAILED";
        };
        /** ComparisonColumn */
        ComparisonColumn: {
            /** Artifacts */
            artifacts: {
                [key: string]: components["schemas"]["ComparisonArtifact"];
            };
            carbon: components["schemas"]["CarbonRow"];
            /** @description Null for the current design. */
            changes: components["schemas"]["ChangesRow"] | null;
            /** Column */
            column: number;
            cost: components["schemas"]["CostRow"];
            heat_loss: components["schemas"]["HeatLossRow"];
            quantities: components["schemas"]["QuantitiesRow"];
            source: components["schemas"]["ColumnSource"];
            structure: components["schemas"]["StructureRow"];
            /** @description Absent keys: targets that are not set. */
            targets: components["schemas"]["ColumnTargets"];
        };
        /** ComparisonTargets */
        ComparisonTargets: {
            targets: components["schemas"]["SetTargetsRequest"];
            /** Targets Id */
            targets_id: string;
            /** Version */
            version: number;
        };
        /**
         * Connection
         * @description A generated junction of exactly two members (D054, MODEL-005 §4.4). Makes no capacity claim.
         */
        Connection: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Connection";
            /** Location M */
            location_m: number[];
            /** Member Ids */
            member_ids: string[];
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
        };
        /** ConnectionAggregate */
        ConnectionAggregate: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Count */
            count: number;
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
        };
        /** ConnectionCatalog */
        ConnectionCatalog: {
            /**
             * Catalog Version
             * @constant
             */
            catalog_version: "vs02-connections-1";
            /** Types */
            types: components["schemas"]["CatalogType"][];
        };
        /**
         * ConnectionChanges
         * @description Generated connections the commit adds, removes, or changes (CONN-001 §7.2), shaped like `members`.
         */
        ConnectionChanges: {
            /** Added */
            added: components["schemas"]["ConnectionRef"][];
            /** Removed */
            removed: components["schemas"]["ConnectionRef"][];
            /** Updated */
            updated: string[];
        };
        /** ConnectionCount */
        ConnectionCount: {
            /** Connection Type */
            connection_type: string;
            /** Count */
            count: number;
        };
        /**
         * ConnectionFactor
         * @description A connection type's factors, per ``each``.
         */
        ConnectionFactor: {
            /**
             * As Of
             * @default null
             */
            as_of: string | null;
            /** @default null */
            biogenic: components["schemas"]["FactorRange"] | null;
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** @default null */
            fossil: components["schemas"]["FactorRange"] | null;
            /**
             * Note
             * @default null
             */
            note: string | null;
            /**
             * Source
             * @default null
             */
            source: string | null;
            /**
             * Unit
             * @enum {string}
             */
            unit: "m3" | "kg" | "each";
        };
        /** ConnectionRef */
        ConnectionRef: {
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
        };
        /** ConnectionSummary */
        ConnectionSummary: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Count */
            count: number;
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
        };
        /**
         * ConnectionTypeArgs
         * @description D054, D059: a type per junction class, never per connection (CONN-001 §8.1).
         */
        ConnectionTypeArgs: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
        };
        /** ContingencyOverride */
        ContingencyOverride: {
            /** High Bp */
            high_bp: number;
            /**
             * Low Bp
             * @description Basis points: 1000 is 10%.
             */
            low_bp: number;
            /**
             * Source
             * @default null
             */
            source: string | null;
        };
        /** CostRow */
        CostRow: {
            /** Missing */
            missing: string[];
            /**
             * Status
             * @enum {string}
             */
            status: "complete" | "partial" | "none" | "not_available";
            /** @description Only when complete (D161): never a partial sum. */
            totals: components["schemas"]["CostTotals"] | null;
        };
        /** CostTotals */
        CostTotals: {
            /**
             * Currency
             * @constant
             */
            currency: "USD";
            /** High Minor */
            high_minor: number;
            /** Low Minor */
            low_minor: number;
        };
        /**
         * CreateAlternativeRequest
         * @description ALT-001 §5.1: an empty, ready-made, or kept alternative, on the current head.
         */
        CreateAlternativeRequest: {
            /**
             * Label
             * @description 1 to 80 characters after trimming; required for `user` and `ready_made`; a kept proposal's defaults to its request text, cut to 80 characters.
             * @default null
             */
            label: string | null;
            /** Origin */
            origin: components["schemas"]["UserOrigin"] | components["schemas"]["ReadyMadeOrigin"] | components["schemas"]["ProposalOrigin"];
            /**
             * Request Key
             * @description A canonical UUID chosen by the client: the idempotency key, per project and actor (as D109).
             */
            request_key: string;
        };
        /**
         * CreateProjectRequest
         * @description The creation envelope (interfaces.md §2): `CreateReferenceProject` without project or base revision.
         */
        CreateProjectRequest: components["schemas"]["CreateReferenceProject"];
        /**
         * CreateProposalRequest
         * @description A request in words (API-002 §6.1; ai-proposals.md §8).
         */
        CreateProposalRequest: {
            /**
             * Follows Proposal Id
             * @description The latest proposal of the thread this request follows (D110), or null.
             * @default null
             */
            follows_proposal_id: string | null;
            /**
             * Request Key
             * @description A canonical UUID chosen by the client: the idempotency key, per project and actor (D109).
             */
            request_key: string;
            /**
             * Request Text
             * @description At least one character that is not white space; at most 2,000 (D105).
             */
            request_text: string;
        };
        /**
         * CreateReferenceProject
         * @description Creation envelope: no project or base revision exists yet (interfaces.md §2).
         */
        CreateReferenceProject: {
            args: components["schemas"]["NoArgs"];
            /** Command Id */
            command_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "CreateReferenceProject";
        };
        /**
         * DataReadiness
         * @description What a revision's figures still lack (ALT-001 §10; D172): what nobody has supplied.
         */
        DataReadiness: {
            /** Items */
            items: components["schemas"]["ReadinessItem"][];
            /** Project Id */
            project_id: string;
            /** Revision Id */
            revision_id: string;
            site: components["schemas"]["ReadinessSite"];
            /** Tables */
            tables: components["schemas"]["ReadinessTable"][];
        };
        /** DeadLoadUsed */
        DeadLoadUsed: {
            /** Cite */
            cite: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "density" | "buildup";
            /** Material */
            material: string;
            /** Per */
            per: string | null;
            /**
             * Source
             * @enum {string}
             */
            source: "table" | "design";
            /**
             * Unit
             * @enum {string}
             */
            unit: "kg/m3" | "kPa";
            /** Value */
            value: number;
        };
        /**
         * DeclaredValue
         * @description A declared property value with its provenance (D071, D075). The unit is fixed by the field name, in SI.
         */
        DeclaredValue: {
            /** Date */
            date: string;
            /** Note */
            note: string | null;
            /** Source */
            source: string;
            /** Value */
            value: number;
        };
        /** DefinitionAggregate */
        DefinitionAggregate: {
            /** Assembly Label */
            assembly_label: string;
            /** Gross Area M2 */
            gross_area_m2: number;
            /** Net Area M2 */
            net_area_m2: number;
            /** Opening Area M2 */
            opening_area_m2: number;
            /** Opening Count */
            opening_count: number;
            /** Wall Count */
            wall_count: number;
        };
        /** DefinitionEntry */
        DefinitionEntry: {
            /** Assembly Definition Id */
            assembly_definition_id: string;
            /**
             * Family
             * @enum {string}
             */
            family: "STRAW_BALE" | "STUD_INFILL";
            /** Installation Note */
            installation_note: string;
            /** Label */
            label: string;
            /** Layers */
            layers: components["schemas"]["DefinitionLayer"][];
            /** Total Thickness M */
            total_thickness_m: number;
            /** Unverified Climate Details */
            unverified_climate_details: string[];
        };
        /**
         * DefinitionLayer
         * @description A layer as stored, with its material's name and, for the framing layer, its framing by section label.
         */
        DefinitionLayer: {
            /** Framing */
            framing: (components["schemas"]["StudFramingSummary"] | components["schemas"]["BuckFramingSummary"]) | null;
            /**
             * Function
             * @enum {string}
             */
            function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            /** Material Id */
            material_id: string;
            /** Material Name */
            material_name: string;
            /** Name */
            name: string;
            thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            thermal_resistance_m2_k_w: components["schemas"]["DeclaredValue"] | null;
            /** Thickness M */
            thickness_m: number;
            vapor_permeance_kg_pa_s_m2: components["schemas"]["DeclaredValue"] | null;
        };
        /** Dimension */
        Dimension: {
            /** End M */
            end_m: number[];
            /**
             * Id
             * @enum {string}
             */
            id: "footprint-width" | "footprint-depth";
            /** Start M */
            start_m: number[];
            /** Value M */
            value_m: number;
        };
        /**
         * DiscardAlternativeRequest
         * @description An empty object (ALT-001 §6.3).
         */
        DiscardAlternativeRequest: Record<string, never>;
        /** embodied_carbon payload (artifacts.md §8B) */
        EmbodiedCarbonPayload: {
            /** Assumptions */
            assumptions: components["schemas"]["Assumption"][];
            boundary: components["schemas"]["Boundary"];
            carbon_book: components["schemas"]["CarbonBookInfo"] | null;
            carbon_table: components["schemas"]["CarbonTableInfo"];
            /** Connections */
            connections: components["schemas"]["ConnectionSummary"][];
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "none" | "partial" | "complete";
            /** Line Items */
            line_items: (components["schemas"]["homedesign__estimating__carbon__TimberLine"] | components["schemas"]["homedesign__estimating__carbon__ConnectionLine"] | components["schemas"]["homedesign__estimating__carbon__AssemblyLine"] | components["schemas"]["homedesign__estimating__carbon__WallFramingLine"])[];
            /** Materials */
            materials: components["schemas"]["MaterialSummary"][];
            /** Missing */
            missing: components["schemas"]["homedesign__estimating__carbon__MissingItem"][];
            /** Not Computed */
            not_computed: string[];
            scope: components["schemas"]["homedesign__estimating__carbon__Scope"];
            stored: components["schemas"]["Stored"];
            /** Subtotals */
            subtotals: components["schemas"]["Subtotal"][];
            totals: components["schemas"]["homedesign__estimating__carbon__Range"] | null;
        };
        /** EngineIdentity */
        EngineIdentity: {
            /**
             * Engine
             * @description `scripted` or the provider's name, `anthropic`.
             */
            engine: string;
            /** Version */
            version: string;
        };
        /** Envelope3d */
        Envelope3d: {
            /** Footprint Ring M */
            footprint_ring_m: number[][];
            /** Level Z M */
            level_z_m: number[];
            roof: components["schemas"]["GableRoofGeometry"];
            /** Z Eave M */
            z_eave_m: number;
        };
        /** ErrorBody */
        ErrorBody: {
            /** Code */
            code: string;
            /** Details */
            details: components["schemas"]["ErrorDetail"][];
            /**
             * Message
             * @description Human-readable; not part of the contract.
             */
            message: string;
            /** Request Id */
            request_id: string;
        };
        /** ErrorDetail */
        ErrorDetail: {
            /**
             * Code
             * @description Detail code from building-model.md §6.1.
             */
            code: string;
            /**
             * Path
             * @description D036 path from the root of the validated document.
             */
            path: string;
            /**
             * Related Paths
             * @description D037; omitted when empty.
             */
            related_paths?: string[] | null;
            /** Value */
            value?: unknown;
        };
        /** ErrorEnvelope */
        ErrorEnvelope: {
            error: components["schemas"]["ErrorBody"];
        };
        /**
         * FactorRange
         * @description Grams CO2e per unit, ``low_g <= high_g``; a point value is a range of zero width (§6.1).
         */
        FactorRange: {
            /** High G */
            high_g: number;
            /** Low G */
            low_g: number;
        };
        /** FieldChange */
        FieldChange: {
            /** After */
            after: unknown;
            /** Before */
            before: unknown;
            /** Entity Id */
            entity_id: string;
            /** Entity Kind */
            entity_kind: string;
            /** Field */
            field: string;
        };
        /** Footprint */
        Footprint: {
            /** Depth M */
            depth_m: number;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Footprint";
            /** Origin M */
            origin_m: number[];
            /** Rotation Rad */
            rotation_rad: number;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Width M */
            width_m: number;
        };
        /** FootprintArgs */
        FootprintArgs: {
            /** Depth M */
            depth_m: number;
            /** Width M */
            width_m: number;
        };
        /**
         * FrameParameters
         * @description Inputs to the frame's generation rule (MODEL-005 §5). Bounds are checked in stages 3 and 4.
         */
        FrameParameters: {
            /** Joist Spacing M */
            joist_spacing_m: number;
            /** Knee Brace Leg M */
            knee_brace_leg_m: number;
            /** Knee Braces Eave */
            knee_braces_eave: boolean;
            /** Knee Braces Level 1 */
            knee_braces_level_1: boolean;
            /** Purlins Per Slope */
            purlins_per_slope: number;
        };
        /**
         * FrameParametersArgs
         * @description D057: every frame parameter, all required (MODEL-005 §7.1).
         */
        FrameParametersArgs: {
            /** Joist Spacing M */
            joist_spacing_m: number;
            /** Knee Brace Leg M */
            knee_brace_leg_m: number;
            /** Knee Braces Eave */
            knee_braces_eave: boolean;
            /** Knee Braces Level 1 */
            knee_braces_level_1: boolean;
            /** Purlins Per Slope */
            purlins_per_slope: number;
        };
        /** FrameSystem */
        FrameSystem: {
            /** Connection Defaults */
            connection_defaults: {
                [key: string]: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            };
            /** Connection Ids */
            connection_ids: string[];
            /** Generation Mode */
            generation_mode: string;
            /** Grid Id */
            grid_id: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "FrameSystem";
            /** Member Defaults */
            member_defaults: {
                [key: string]: components["schemas"]["RoleDefault"];
            };
            /** Member Ids */
            member_ids: string[];
            parameters: components["schemas"]["FrameParameters"];
            /**
             * Schema Version
             * @constant
             */
            schema_version: 2;
        };
        /** FramingAggregate */
        FramingAggregate: {
            /** Count */
            count: number;
            /** Material Name */
            material_name: string;
            /** Nominal Section */
            nominal_section: string;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /** Total Length M */
            total_length_m: number;
            /** Volume M3 */
            volume_m3: number;
        };
        /** GableRoof */
        GableRoof: {
            /** Eave Overhang M */
            eave_overhang_m: number;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "GableRoof";
            /** Pitch Rad */
            pitch_rad: number;
            /**
             * Ridge Axis
             * @enum {string}
             */
            ridge_axis: "X" | "Y";
            /** Ridge Offset M */
            ridge_offset_m: number;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
        };
        /** GableRoofArgs */
        GableRoofArgs: {
            /** Eave Overhang M */
            eave_overhang_m: number;
            /** Pitch Rad */
            pitch_rad: number;
        };
        /** GableRoofGeometry */
        GableRoofGeometry: {
            /**
             * Kind
             * @default gable
             * @constant
             */
            kind: "gable";
            /** Pitch Rad */
            pitch_rad: number;
            /**
             * Ridge Axis
             * @constant
             */
            ridge_axis: "X";
            /** Ridge End M */
            ridge_end_m: number[];
            /** Ridge Start M */
            ridge_start_m: number[];
            /** Surfaces */
            surfaces: components["schemas"]["RoofSurface"][];
        };
        /** GoverningCheck */
        GoverningCheck: {
            /**
             * Check
             * @enum {string}
             */
            check: "bending" | "shear" | "compression" | "bending_compression" | "tension_bending" | "deflection_live" | "deflection_total";
            /** Combination */
            combination: string;
            /**
             * Ratio
             * @default null
             */
            ratio: number | null;
            /**
             * Snow Case
             * @default null
             */
            snow_case: ("balanced" | "unbalanced-wind-from-south" | "unbalanced-wind-from-north" | "minimum") | null;
        };
        /**
         * GridLineArg
         * @description Either ``{"id", "fraction"}`` (keep an existing line) or ``{"fraction"}`` (new line).
         */
        GridLineArg: {
            /** Fraction */
            fraction: number;
            /** Id */
            id?: string;
        };
        /**
         * GroupRange
         * @description ``complete``: every line's part in the group is known, and the sums; ``missing``: low and high null.
         */
        GroupRange: {
            /** High Kg */
            high_kg: number | null;
            /** Low Kg */
            low_kg: number | null;
            /**
             * Status
             * @enum {string}
             */
            status: "complete" | "missing";
        };
        /** HeatLossRow */
        HeatLossRow: {
            /**
             * Missing Values
             * @description How many layer values are missing (D071, D072).
             */
            missing_values: number | null;
            /**
             * Status
             * @enum {string}
             */
            status: "known" | "missing_information" | "not_available";
            /** U Value W M2 K */
            u_value_w_m2_k: number | null;
        };
        /** LaborExcluded */
        LaborExcluded: {
            /**
             * Reason
             * @description Not empty, for example "owner-builder: our own labor" (D160).
             */
            reason: string;
        };
        /**
         * Layer
         * @description One layer of an assembly definition, embedded in it (D074). Only the FRAMING layer has ``framing``.
         */
        Layer: {
            /** Framing */
            framing: (components["schemas"]["StudFraming"] | components["schemas"]["BuckFraming"]) | null;
            /**
             * Function
             * @enum {string}
             */
            function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            /** Material Id */
            material_id: string;
            /** Name */
            name: string;
            thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            thermal_resistance_m2_k_w: components["schemas"]["DeclaredValue"] | null;
            /** Thickness M */
            thickness_m: number;
            vapor_permeance_kg_pa_s_m2: components["schemas"]["DeclaredValue"] | null;
        };
        /** LayerAggregate */
        LayerAggregate: {
            /** Area M2 */
            area_m2: number;
            /** Assembly Label */
            assembly_label: string;
            /**
             * Function
             * @enum {string}
             */
            function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            /** Layer */
            layer: string;
            /** Material Name */
            material_name: string;
            /** Thickness M */
            thickness_m: number;
            /** Volume M3 */
            volume_m3: number;
        };
        /**
         * VS-01 price book, as stored (artifacts.md §8.2; D162)
         * @description A VS-01 book as stored (no ``format``): each row is read as a material price of zero width (D162).
         *
         *     Never accepted by the route; stored versions are never rewritten.
         */
        LegacyPriceBook: {
            /** As Of */
            as_of: string;
            /**
             * Currency
             * @constant
             */
            currency: "USD";
            /** Geography */
            geography: string;
            /** Rows */
            rows: components["schemas"]["LegacyPriceRow"][];
            /** Source */
            source: string;
        };
        /** LegacyPriceRow */
        LegacyPriceRow: {
            /** Key */
            key: string;
            /**
             * Unit
             * @enum {string}
             */
            unit: "m" | "each" | "m2";
            /** Unit Price Minor */
            unit_price_minor: number;
        };
        /** Level */
        Level: {
            /** Elevation M */
            elevation_m: number;
            /** Id */
            id: string;
            /** Index */
            index: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Level";
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Story Height M */
            story_height_m: number;
        };
        /** Lowest */
        Lowest: {
            /** Column */
            column: number | null;
            /**
             * Over Capacity
             * @description With `lowest`: the column's over-capacity flag, never left out (D139).
             */
            over_capacity: boolean | null;
            /**
             * Result
             * @enum {string}
             */
            result: "lowest" | "missing_information" | "ranges_overlap";
        };
        /** Manifest */
        Manifest: {
            /** Artifacts */
            artifacts: components["schemas"]["ManifestEntry"][];
            /** Head */
            head: boolean;
            /** Project Id */
            project_id: string;
            /** Revision Id */
            revision_id: string;
        };
        /** ManifestEntry */
        ManifestEntry: {
            /** Artifact Type */
            artifact_type: string;
            /** Generator Version */
            generator_version: string | null;
            /** Input Fingerprint */
            input_fingerprint: string | null;
            /** Source Revision Id */
            source_revision_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "MISSING" | "QUEUED" | "COMPUTING" | "CURRENT" | "FAILED" | "STALE" | "UNAVAILABLE" | "SUPERSEDED";
        };
        /** Material */
        Material: {
            /** Density Kg M3 */
            density_kg_m3: number | null;
            /** Grade */
            grade: string | null;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Material";
            /** Name */
            name: string;
            /** Provenance */
            provenance: string | null;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Species */
            species: string | null;
        };
        /**
         * MaterialFactor
         * @description A material's factors, by the model's material name exactly; per ``m3``, or per ``kg`` with its density.
         */
        MaterialFactor: {
            /**
             * As Of
             * @default null
             */
            as_of: string | null;
            /** @default null */
            biogenic: components["schemas"]["FactorRange"] | null;
            /**
             * Density Kg M3
             * @default null
             */
            density_kg_m3: number | null;
            /** @default null */
            fossil: components["schemas"]["FactorRange"] | null;
            /** Material */
            material: string;
            /**
             * Note
             * @default null
             */
            note: string | null;
            /**
             * Source
             * @default null
             */
            source: string | null;
            /**
             * Unit
             * @enum {string}
             */
            unit: "m3" | "kg" | "each";
        };
        /**
         * MaterialSummary
         * @description A material's lines summed (§7.1): its total volume, its factor once, and the sums of its lines' amounts.
         */
        MaterialSummary: {
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Line Keys */
            line_keys: string[];
            /** Material Name */
            material_name: string;
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Volume M3 */
            volume_m3: number;
        };
        /**
         * MemberCalculation
         * @description Everything an engineer needs to redo the member's checks (D134). The span is the axis length, a rafter's
         *     horizontal projection (its length is ``le1_m``), or a post's story height.
         */
        MemberCalculation: {
            /** B M */
            b_m: number;
            /** Checks */
            checks: components["schemas"]["MemberCheck"][];
            /** D M */
            d_m: number;
            /** Design Value Row */
            design_value_row: number;
            /** Factors */
            factors: {
                [key: string]: number;
            };
            /** Grade */
            grade: string;
            /** Grade Assumed */
            grade_assumed: boolean;
            /** Loads */
            loads: components["schemas"]["MemberLoad"][];
            /**
             * Size Class
             * @enum {string}
             */
            size_class: "dimension" | "beams-and-stringers" | "posts-and-timbers";
            /** Span M */
            span_m: number;
            /**
             * Tributary Width M
             * @default null
             */
            tributary_width_m: number | null;
        };
        /** MemberChanges */
        MemberChanges: {
            /** Added */
            added: components["schemas"]["MemberRef"][];
            /** Removed */
            removed: components["schemas"]["MemberRef"][];
            /** Updated */
            updated: string[];
        };
        /**
         * MemberCheck
         * @description The governing combination of one kind of check: its demand, its adjusted capacity, and the ratio.
         *
         *     Demands are forces, moments, and deflections; the stresses follow from them and ``b_m`` × ``d_m``. CD is the
         *     combination's load duration factor (absent for deflection), CP the column stability factor where it applies.
         */
        MemberCheck: {
            /**
             * Cd
             * @default null
             */
            CD: number | null;
            /** Capacity */
            capacity: {
                [key: string]: number;
            };
            /**
             * Check
             * @enum {string}
             */
            check: "bending" | "shear" | "compression" | "bending_compression" | "tension_bending" | "deflection_live" | "deflection_total";
            /** Combination */
            combination: string;
            /** Demand */
            demand: {
                [key: string]: number;
            };
            /**
             * Ratio
             * @default null
             */
            ratio: number | null;
            /**
             * Snow Case
             * @default null
             */
            snow_case: ("balanced" | "unbalanced-wind-from-south" | "unbalanced-wind-from-north" | "minimum") | null;
        };
        /** MemberCheckResult */
        MemberCheckResult: {
            /**
             * Advice
             * @default null
             */
            advice: string | null;
            /**
             * Calculation
             * @default null
             */
            calculation: number | null;
            /** Generation Key */
            generation_key: string;
            /** @default null */
            governing: components["schemas"]["GoverningCheck"] | null;
            /**
             * Inputs
             * @default null
             */
            inputs: {
                [key: string]: number;
            } | null;
            /** Member Id */
            member_id: string;
            /**
             * Missing
             * @default null
             */
            missing: string[] | null;
            /**
             * Reason
             * @default null
             */
            reason: string | null;
            /**
             * Result
             * @enum {string}
             */
            result: "within_estimated_loads" | "over_capacity" | "not_checked" | "missing_information";
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
        };
        /**
         * MemberLoad
         * @description Loads of one type (and snow case) on the member: transverse loads along its span, or an axial force.
         *
         *     Rafters' transverse loads are on the horizontal projection, from the foot. ``uniform``: [from_m, to_m, kN_m];
         *     ``points``: [x_m, kN]; ``axial_kN``: a post's compression or a tie's tension.
         */
        MemberLoad: {
            /**
             * Axial Kn
             * @default null
             */
            axial_kN: number | null;
            /** Parts */
            parts: string[];
            /**
             * Points
             * @default null
             */
            points: number[][] | null;
            /**
             * Snow Case
             * @default null
             */
            snow_case: ("balanced" | "unbalanced-wind-from-south" | "unbalanced-wind-from-north" | "minimum") | null;
            /**
             * Type
             * @enum {string}
             */
            type: "D" | "L" | "Lr" | "S";
            /**
             * Uniform
             * @default null
             */
            uniform: number[][] | null;
        };
        /** MemberRef */
        MemberRef: {
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
        };
        /** MemberSectionArgs */
        MemberSectionArgs: {
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /** Section Id */
            section_id: string;
        };
        /** mesh3d payload (artifacts.md §6) */
        Mesh3dPayload: {
            /** Connections */
            connections: components["schemas"]["MeshConnection"][];
            envelope: components["schemas"]["Envelope3d"];
            /** Members */
            members: components["schemas"]["MeshMember"][];
            /**
             * Units
             * @default m
             * @constant
             */
            units: "m";
            /** Wall Framing */
            wall_framing: components["schemas"]["MeshWallFramingPiece"][];
            /** Walls */
            walls: components["schemas"]["MeshWall"][];
        };
        /**
         * MeshConnection
         * @description A connection marker: where it is and what type it has, with no size or shape (ART-002 §5.2).
         */
        MeshConnection: {
            /** Connection Id */
            connection_id: string;
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Generation Key */
            generation_key: string;
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
            /** Location M */
            location_m: number[];
        };
        /** MeshMember */
        MeshMember: {
            /** Axis End M */
            axis_end_m: number[];
            /** Axis Start M */
            axis_start_m: number[];
            /** Generation Key */
            generation_key: string;
            /** Member Id */
            member_id: string;
            /**
             * Primitive
             * @default oriented_box
             * @constant
             */
            primitive: "oriented_box";
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /** Section Depth M */
            section_depth_m: number;
            /** Section Width M */
            section_width_m: number;
        };
        /**
         * MeshWall
         * @description One box per layer, with rectangular voids through every layer (ART-003 §6.1). A display primitive.
         */
        MeshWall: {
            /** Base End M */
            base_end_m: number[];
            /** Base Start M */
            base_start_m: number[];
            /** Generation Key */
            generation_key: string;
            /** Height M */
            height_m: number;
            /** Layers */
            layers: components["schemas"]["WallLayerSpan"][];
            /** Outward Xy */
            outward_xy: number[];
            /**
             * Primitive
             * @default layered_wall
             * @constant
             */
            primitive: "layered_wall";
            /** Voids */
            voids: components["schemas"]["WallVoid"][];
            /** Wall Id */
            wall_id: string;
        };
        /**
         * MeshWallFramingPiece
         * @description An oriented box per piece (ART-003 §6.2): through-wall along the wall's ``outward_xy``, in-plane in the
         *     wall's plane across the axis. No key and no ``primitive`` field (D086).
         */
        MeshWallFramingPiece: {
            /** Axis End M */
            axis_end_m: number[];
            /** Axis Start M */
            axis_start_m: number[];
            /** Piece Id */
            piece_id: string;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /** Section In Plane M */
            section_in_plane_m: number;
            /** Section Through Wall M */
            section_through_wall_m: number;
            /** Wall Id */
            wall_id: string;
        };
        /** Message */
        Message: {
            /** Code */
            code: string;
            /** Message */
            message: string;
        };
        /** MissingInput */
        MissingInput: {
            /** Assembly Label */
            assembly_label: string;
            /** Fields */
            fields: string[];
            /** Layer */
            layer: string;
        };
        /**
         * MoneyRange
         * @description USD cents per unit, ``low_minor <= high_minor``; a point price is a range of zero width (D136).
         */
        MoneyRange: {
            /** High Minor */
            high_minor: number;
            /** Low Minor */
            low_minor: number;
        };
        /** NoArgs */
        NoArgs: Record<string, never>;
        /** NotCheckedTopic */
        NotCheckedTopic: {
            /** Detail */
            detail: string;
            /** Summary */
            summary: string;
            /** Topic */
            topic: string;
        };
        /**
         * Opening
         * @description A user-authored rough opening, a void, not a product (D069; MODEL-006 §4.6).
         */
        Opening: {
            /** Height M */
            height_m: number;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Opening";
            /** Offset M */
            offset_m: number;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Sill Height M */
            sill_height_m: number;
            /** Wall Id */
            wall_id: string;
            /** Width M */
            width_m: number;
        };
        /** OpeningAggregate */
        OpeningAggregate: {
            /** Area M2 */
            area_m2: number;
            /** Count */
            count: number;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
        };
        /**
         * OverrideRow
         * @description Replaces only the parts it gives (D136); ``source`` and ``as_of`` fall back to the book's.
         */
        OverrideRow: {
            /**
             * As Of
             * @default null
             */
            as_of: string | null;
            /** Key */
            key: string;
            /**
             * Labor
             * @default null
             */
            labor: (components["schemas"]["MoneyRange"] | "included") | null;
            /** @default null */
            material: components["schemas"]["MoneyRange"] | null;
            /**
             * Note
             * @default null
             */
            note: string | null;
            /**
             * Source
             * @default null
             */
            source: string | null;
            /**
             * Unit
             * @enum {string}
             */
            unit: "m" | "each" | "m2";
        };
        /** PathFigure */
        PathFigure: {
            /** Missing Inputs */
            missing_inputs: components["schemas"]["MissingInput"][];
            /** R Value M2 K W */
            r_value_m2_k_w: number | null;
            /** U Value W M2 K */
            u_value_w_m2_k: number | null;
        };
        /** plan2d payload (artifacts.md §5) */
        Plan2dPayload: {
            /** Dimensions */
            dimensions: components["schemas"]["Dimension"][];
            footprint: components["schemas"]["PlanFootprint"];
            /** Planes */
            planes: components["schemas"]["PlanPlane"][];
            roof_plan: components["schemas"]["RoofPlan"];
            /**
             * Units
             * @default m
             * @constant
             */
            units: "m";
        };
        /**
         * PlanConnection
         * @description A connection marker on the entering member's plane (ART-002 §4.2). Members are listed by the schedule.
         */
        PlanConnection: {
            /** Connection Id */
            connection_id: string;
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Generation Key */
            generation_key: string;
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
            /** Xy M */
            xy_m: number[];
        };
        /** PlanFootprint */
        PlanFootprint: {
            /** Depth M */
            depth_m: number;
            /** Origin M */
            origin_m: number[];
            /** Ring M */
            ring_m: number[][];
            /** Rotation Rad */
            rotation_rad: number;
            /** Width M */
            width_m: number;
        };
        /**
         * PlanHorizontalPiece
         * @description A girt, header, rough sill, buck head, or buck sill: the plan projection of its axis (D086).
         */
        PlanHorizontalPiece: {
            /** End Xy M */
            end_xy_m: number[];
            /** Piece Id */
            piece_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            piece_kind: "BUCK_HEAD" | "BUCK_SILL" | "GIRT" | "HEADER" | "ROUGH_SILL";
            /** Start Xy M */
            start_xy_m: number[];
        };
        /** PlanLine */
        PlanLine: {
            /** End Xy M */
            end_xy_m: number[];
            /** Start Xy M */
            start_xy_m: number[];
        };
        /**
         * PlanLinearMember
         * @description Every role but posts: the plan projection of the member's axis (ART-002 §4.1).
         */
        PlanLinearMember: {
            /** End Xy M */
            end_xy_m: number[];
            /** Generation Key */
            generation_key: string;
            /** Member Id */
            member_id: string;
            /** Start Xy M */
            start_xy_m: number[];
        };
        /** PlanPlane */
        PlanPlane: {
            /** Beams */
            beams: components["schemas"]["PlanLinearMember"][];
            /** Braces */
            braces: components["schemas"]["PlanLinearMember"][];
            /** Connections */
            connections: components["schemas"]["PlanConnection"][];
            /** Joists */
            joists: components["schemas"]["PlanLinearMember"][];
            /** Level Id */
            level_id: string | null;
            /**
             * Plane Id
             * @enum {string}
             */
            plane_id: "level-0" | "level-1" | "eave" | "roof";
            /** Posts */
            posts: components["schemas"]["PlanPost"][];
            /** Purlins */
            purlins: components["schemas"]["PlanLinearMember"][];
            /** Rafters */
            rafters: components["schemas"]["PlanLinearMember"][];
            /** Sills */
            sills: components["schemas"]["PlanLinearMember"][];
            /** Wall Framing */
            wall_framing: (components["schemas"]["PlanVerticalPiece"] | components["schemas"]["PlanHorizontalPiece"])[];
            /** Walls */
            walls: components["schemas"]["PlanWall"][];
            /** Z M */
            z_m: number;
        };
        /** PlanPost */
        PlanPost: {
            /** Generation Key */
            generation_key: string;
            /** Member Id */
            member_id: string;
            /** Xy M */
            xy_m: number[];
        };
        /**
         * PlanVerticalPiece
         * @description A stud, king, jack, cripple, or buck jamb: the plan projection of its start. No key or section (D086).
         */
        PlanVerticalPiece: {
            /** Piece Id */
            piece_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            piece_kind: "BUCK_JAMB" | "CRIPPLE" | "JACK" | "KING" | "STUD";
            /** Xy M */
            xy_m: number[];
        };
        /**
         * PlanWall
         * @description A wall's outline: the band from start to end, ``exterior_m`` outward and ``interior_m`` inward (D070, D083).
         */
        PlanWall: {
            /** End Xy M */
            end_xy_m: number[];
            /** Exterior M */
            exterior_m: number;
            /** Generation Key */
            generation_key: string;
            /** Interior M */
            interior_m: number;
            /** Openings */
            openings: components["schemas"]["PlanWallOpening"][];
            /** Outward Xy */
            outward_xy: number[];
            /** Start Xy M */
            start_xy_m: number[];
            /** Wall Id */
            wall_id: string;
        };
        /**
         * PlanWallOpening
         * @description A gap through the wall's full thickness at the rough opening, along its reference line (ART-003 §5.2).
         */
        PlanWallOpening: {
            /** End Xy M */
            end_xy_m: number[];
            /** Opening Id */
            opening_id: string;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /** Start Xy M */
            start_xy_m: number[];
        };
        /** preliminary_estimate payload (artifacts.md §8) */
        PreliminaryEstimatePayload: {
            /** Assumptions */
            assumptions: components["schemas"]["Assumption"][];
            /** Categories */
            categories: components["schemas"]["Category"][];
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "none" | "partial" | "complete";
            /**
             * Currency
             * @constant
             */
            currency: "USD";
            /** Line Items */
            line_items: (components["schemas"]["homedesign__estimating__estimate__TimberLine"] | components["schemas"]["homedesign__estimating__estimate__ConnectionLine"] | components["schemas"]["homedesign__estimating__estimate__AssemblyLine"] | components["schemas"]["homedesign__estimating__estimate__WallFramingLine"])[];
            /** Missing */
            missing: components["schemas"]["homedesign__estimating__estimate__MissingItem"][];
            price_book: components["schemas"]["PriceBookInfo"] | null;
            price_table: components["schemas"]["PriceTableInfo"];
            scope: components["schemas"]["homedesign__estimating__estimate__Scope"];
            totals: components["schemas"]["homedesign__estimating__estimate__Range"] | null;
        };
        /** PreviewResponse */
        PreviewResponse: {
            /** Base Revision Id */
            base_revision_id: string;
            /** Changes */
            changes: components["schemas"]["FieldChange"][];
            /** Classification */
            classification: string;
            /** Classification Version */
            classification_version: string;
            /** Command Hash */
            command_hash: string;
            /** Confirmation Required */
            confirmation_required: boolean;
            connections: components["schemas"]["ConnectionChanges"];
            /** Expires At */
            expires_at: string;
            /**
             * Impacted Artifacts
             * @description Exactly the artifact types whose payload for the new revision differs from the base's, sorted; possibly empty (interfaces.md §3, DEP-001 §6). The others are reused unchanged.
             */
            impacted_artifacts: ("plan2d" | "mesh3d" | "timber_schedule" | "assembly_schedule" | "preliminary_estimate" | "structural_checks" | "embodied_carbon")[];
            /** Is Noop */
            is_noop: boolean;
            members: components["schemas"]["MemberChanges"];
            /** Preview Token */
            preview_token: string;
            /** Revision Id */
            revision_id: string | null;
            /**
             * Steps
             * @description `ApplyProposal` and `ApplyAlternative` only: their steps in order, each with its own classification and `is_noop` (MODEL-007 §6; ALT-001 §7); null for every other command.
             */
            steps: components["schemas"]["PreviewStep"][] | null;
            wall_framing: components["schemas"]["WallFramingChanges"];
            walls: components["schemas"]["WallChanges"];
            /** Warnings */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /**
         * PreviewStep
         * @description One step of an `ApplyProposal` or `ApplyAlternative` (MODEL-007 §6; ALT-001 §7): `args` as stored, so a step reference
         *     stays `{"created_by_step": j}`.
         */
        PreviewStep: {
            /** Args */
            args: {
                [key: string]: unknown;
            };
            /** Classification */
            classification: string;
            /** Is Noop */
            is_noop: boolean;
            /** Type */
            type: string;
        };
        /** PreviewWarning */
        PreviewWarning: {
            /** Code */
            code: string;
            /** Message */
            message: string;
        };
        /**
         * Price book (artifacts.md §8.2)
         * @description A project's price book as submitted: the owner's overrides (artifacts.md §8.2; EST-002 §7.3).
         */
        PriceBook: {
            /**
             * @default {
             *       "permits": null,
             *       "site_work": null,
             *       "subcontractors": null
             *     }
             */
            allowances: components["schemas"]["Allowances"];
            /** As Of */
            as_of: string;
            /** @default null */
            contingency: components["schemas"]["ContingencyOverride"] | null;
            /**
             * Currency
             * @constant
             */
            currency: "USD";
            /**
             * Format
             * @constant
             */
            format: 2;
            /** Geography */
            geography: string;
            /** @default null */
            labor_excluded: components["schemas"]["LaborExcluded"] | null;
            /** Rows */
            rows: components["schemas"]["OverrideRow"][];
            /** Source */
            source: string;
        };
        /** PriceBookInfo */
        PriceBookInfo: {
            /** As Of */
            as_of: string;
            /**
             * Format
             * @enum {integer}
             */
            format: 1 | 2;
            /** Geography */
            geography: string;
            /** Price Book Id */
            price_book_id: string;
            /** Price Book Version */
            price_book_version: number;
            /** Source */
            source: string;
        };
        /** PriceBookResponse */
        PriceBookResponse: {
            price_book: components["schemas"]["StoredPriceBook"] | null;
        };
        /** PriceBookSet */
        PriceBookSet: {
            /** Price Book Id */
            price_book_id: string;
            /** Set At */
            set_at: string;
            /** Version */
            version: number;
        };
        /** PriceTableInfo */
        PriceTableInfo: {
            /** As Of */
            as_of: string;
            /** Region */
            region: string;
            /** Source */
            source: string;
            /** Table */
            table: string;
            /** Test Values */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /** ProjectList */
        ProjectList: {
            /**
             * Projects
             * @description The caller's own projects, newest first (UI-001 §8.1).
             */
            projects: components["schemas"]["ProjectSummary"][];
        };
        /** ProjectResponse */
        ProjectResponse: {
            /** Created At */
            created_at: string;
            /** Head Revision Id */
            head_revision_id: string;
            /** Head Sequence */
            head_sequence: number;
            /** Permissions */
            permissions: ("read" | "write")[];
            /** Project Id */
            project_id: string;
        };
        /** ProjectSummary */
        ProjectSummary: {
            /** Created At */
            created_at: string;
            /** Head Revision Id */
            head_revision_id: string;
            /** Head Sequence */
            head_sequence: number;
            /** Project Id */
            project_id: string;
        };
        /**
         * ProposalAttempt
         * @description A failed attempt's errors, as sent back to the engine for repair (ai-proposals.md §2.2).
         */
        ProposalAttempt: {
            /** Code */
            code: string;
            /** Details */
            details: components["schemas"]["ErrorDetail"][];
        };
        /** ProposalList */
        ProposalList: {
            /**
             * Next Before
             * @description Pass as `before` for the next page; null on the last page.
             */
            next_before: string | null;
            /**
             * Proposals
             * @description Newest first.
             */
            proposals: components["schemas"]["ProposalSummary"][];
        };
        /** ProposalOrigin */
        ProposalOrigin: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "proposal";
            /**
             * Proposal Id
             * @description An open proposal of this project (ai-proposals.md §8).
             */
            proposal_id: string;
        };
        /** ProposalRecord */
        ProposalRecord: {
            /** Actor Id */
            actor_id: string;
            /**
             * Alternative Id
             * @description `kept` only: the alternative that holds the proposal's steps (ALT-001 §5.4).
             */
            alternative_id: string | null;
            /** Attempts */
            attempts: components["schemas"]["ProposalAttempt"][];
            /**
             * Base Revision Id
             * @description The head the engine saw.
             */
            base_revision_id: string;
            /** Closed At */
            closed_at: string | null;
            /** Context Format */
            context_format: string;
            /** Created At */
            created_at: string;
            engine: components["schemas"]["EngineIdentity"];
            /** Explanation */
            explanation: string;
            /** Follows Proposal Id */
            follows_proposal_id: string | null;
            /** No Change Reason */
            no_change_reason: string | null;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "proposal" | "no_change" | "invalid";
            /** Project Id */
            project_id: string;
            /** Proposal Id */
            proposal_id: string;
            /**
             * Replayed
             * @description Present (true) only for an idempotent retry (D109).
             */
            replayed?: true | null;
            /** Request Key */
            request_key: string;
            /** Request Text */
            request_text: string;
            /** Requested At */
            requested_at: string;
            /**
             * Revision Id
             * @description `applied` only: the revision the commit created.
             */
            revision_id: string | null;
            /**
             * Status
             * @description Derived on read (API-002 §5.1); null unless the outcome is `proposal`.
             */
            status: ("open" | "applied" | "rejected" | "superseded" | "kept") | null;
            /**
             * Steps
             * @description As the engine wrote them, step references unresolved (D101); empty unless `proposal`.
             */
            steps: (components["schemas"]["SetFootprintDimensionsStep"] | components["schemas"]["SetStoryHeightsStep"] | components["schemas"]["SetGableRoofParametersStep"] | components["schemas"]["SetTimberGridStep"] | components["schemas"]["SetMemberSectionStep"] | components["schemas"]["SetFrameParametersStep"] | components["schemas"]["SetConnectionTypeStep"] | components["schemas"]["AddSectionStep"] | components["schemas"]["SetWallAssemblyStep"] | components["schemas"]["AddOpeningStep"] | components["schemas"]["SetOpeningStep"] | components["schemas"]["RemoveOpeningStep"])[];
            /** Superseded By */
            superseded_by: string | null;
            /** Superseded Reason */
            superseded_reason: ("follow_up" | "head_moved") | null;
            /** Thread Id */
            thread_id: string;
            /** Thread Position */
            thread_position: number;
            /** Unsupported */
            unsupported: string | null;
            /**
             * Warnings
             * @description `PRELIMINARY_UNVERIFIED` and `AI_GENERATED_UNVERIFIED`, on every record.
             */
            warnings: components["schemas"]["PreviewWarning"][];
        };
        /** ProposalSummary */
        ProposalSummary: {
            /** Alternative Id */
            alternative_id: string | null;
            /** Base Revision Id */
            base_revision_id: string;
            /** Closed At */
            closed_at: string | null;
            /** Created At */
            created_at: string;
            engine: components["schemas"]["EngineIdentity"];
            /** Follows Proposal Id */
            follows_proposal_id: string | null;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "proposal" | "no_change" | "invalid";
            /** Proposal Id */
            proposal_id: string;
            /** Request Text */
            request_text: string;
            /** Revision Id */
            revision_id: string | null;
            /** Status */
            status: ("open" | "applied" | "rejected" | "superseded" | "kept") | null;
            /** Step Count */
            step_count: number;
            /** Superseded By */
            superseded_by: string | null;
            /** Superseded Reason */
            superseded_reason: ("follow_up" | "head_moved") | null;
            /** Thread Id */
            thread_id: string;
            /** Thread Position */
            thread_position: number;
        };
        /**
         * ProposalViews
         * @description The candidate's views (D094): the same IDs as the `ApplyProposal` preview and commit with this `command_id`.
         */
        ProposalViews: {
            /** Base Revision Id */
            base_revision_id: string;
            mesh3d: components["schemas"]["ArtifactEnvelope"];
            plan2d: components["schemas"]["ArtifactEnvelope"];
            /** Proposal Id */
            proposal_id: string;
            /**
             * Revision Id
             * @description The revision the commit with this `command_id` would create.
             */
            revision_id: string;
        };
        /** QuantitiesRow */
        QuantitiesRow: {
            /** Connections By Type */
            connections_by_type: components["schemas"]["ConnectionCount"][] | null;
            /** Frame Timber Volume M3 */
            frame_timber_volume_m3: number | null;
            /** Net Wall Area M2 */
            net_wall_area_m2: number | null;
        };
        /** ReadinessItem */
        ReadinessItem: {
            /** Category */
            category?: string | null;
            /** Key */
            key?: string | null;
            /** Members */
            members?: number | null;
            /** Part */
            part?: string | null;
            /**
             * Source
             * @enum {string}
             */
            source: "cost" | "carbon" | "checks";
            /**
             * Status
             * @description An artifact that could not be derived: its status.
             */
            status?: string | null;
            /** Text */
            text: string;
        };
        /** ReadinessSite */
        ReadinessSite: {
            elevation: components["schemas"]["ReadinessSiteResult"] | null;
            /** Set */
            set: boolean;
            snow: components["schemas"]["ReadinessSiteResult"] | null;
        };
        /** ReadinessSiteResult */
        ReadinessSiteResult: {
            /** Provider */
            provider: string;
            /** Reason */
            reason: string | null;
            /** Status */
            status: string;
            /** Test Values */
            test_values: boolean;
        };
        /** ReadinessTable */
        ReadinessTable: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "prices" | "carbon" | "design_values" | "dead_loads" | "analysis";
            /** Table */
            table: string;
            /** Test Values */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /** ReadyMadeOffer */
        ReadyMadeOffer: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "other_wall_assembly" | "engineered_connections" | "traditional_connections";
            /** Label */
            label: string;
            /** Steps */
            steps: (components["schemas"]["SetFootprintDimensionsStep"] | components["schemas"]["SetStoryHeightsStep"] | components["schemas"]["SetGableRoofParametersStep"] | components["schemas"]["SetTimberGridStep"] | components["schemas"]["SetMemberSectionStep"] | components["schemas"]["SetFrameParametersStep"] | components["schemas"]["SetConnectionTypeStep"] | components["schemas"]["AddSectionStep"] | components["schemas"]["SetWallAssemblyStep"] | components["schemas"]["AddOpeningStep"] | components["schemas"]["SetOpeningStep"] | components["schemas"]["RemoveOpeningStep"])[];
        };
        /** ReadyMadeOffers */
        ReadyMadeOffers: {
            /** Base Revision Id */
            base_revision_id: string;
            /**
             * Offers
             * @description Only the switches that change the current design (ALT-001 §5.5).
             */
            offers: components["schemas"]["ReadyMadeOffer"][];
        };
        /** ReadyMadeOrigin */
        ReadyMadeOrigin: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "ready_made";
            /**
             * Ready Made
             * @enum {string}
             */
            ready_made: "other_wall_assembly" | "engineered_connections" | "traditional_connections";
        };
        /**
         * RecreateAlternativeRequest
         * @description D171: the out-of-date alternative's latest steps, run again on the head, stored all or nothing.
         */
        RecreateAlternativeRequest: {
            /**
             * Label
             * @default null
             */
            label: string | null;
            /** Request Key */
            request_key: string;
        };
        /**
         * RejectProposalRequest
         * @description An empty object (API-002 §7.3).
         */
        RejectProposalRequest: Record<string, never>;
        /**
         * RemoveLastStepRequest
         * @description D170: the latest version's steps without the last.
         */
        RemoveLastStepRequest: {
            /** Request Key */
            request_key: string;
            /** Version */
            version: number;
        };
        /** RemoveOpening */
        RemoveOpening: {
            args: components["schemas"]["RemoveOpeningArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "RemoveOpening";
        };
        /** RemoveOpeningArgs */
        RemoveOpeningArgs: {
            /** Opening Id */
            opening_id: string;
        };
        /** RemoveOpeningStep */
        RemoveOpeningStep: {
            args: components["schemas"]["_RemoveOpeningStepArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "RemoveOpening";
        };
        /** RevisionList */
        RevisionList: {
            /** Revisions */
            revisions: components["schemas"]["RevisionSummary"][];
        };
        /** RevisionSummary */
        RevisionSummary: {
            /**
             * Alternative Id
             * @description The alternative the committing `ApplyAlternative` chose, or null (ALT-001 §7; AC4-12).
             */
            alternative_id: string | null;
            /** Command Type */
            command_type: string | null;
            /** Created At */
            created_at: string;
            /** Operation Id */
            operation_id: string | null;
            /** Parent Revision Id */
            parent_revision_id: string | null;
            /**
             * Proposal Id
             * @description The proposal the committing `ApplyProposal` applied, or null (API-002 §10.1).
             */
            proposal_id: string | null;
            /** Revision Id */
            revision_id: string;
            /** Sequence */
            sequence: number;
        };
        /**
         * RoleDefault
         * @description Section and material assigned to every generated member of one role (D039).
         */
        RoleDefault: {
            /** Material Id */
            material_id: string;
            /** Section Id */
            section_id: string;
        };
        /** RoofPlan */
        RoofPlan: {
            /** Eave Ring M */
            eave_ring_m: number[][];
            ridge_m: components["schemas"]["PlanLine"];
        };
        /** RoofSurface */
        RoofSurface: {
            /**
             * Id
             * @enum {string}
             */
            id: "south" | "north";
            /** Ring M */
            ring_m: number[][];
        };
        /** ScheduleAggregate */
        ScheduleAggregate: {
            /** Count */
            count: number;
            /** Material Name */
            material_name: string;
            /** Nominal Section */
            nominal_section: string;
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /** Total Length M */
            total_length_m: number;
            /** Volume M3 */
            volume_m3: number;
        };
        /** ScheduleConnectionRow */
        ScheduleConnectionRow: {
            /** Connection Id */
            connection_id: string;
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Generation Key */
            generation_key: string;
            /**
             * Junction Class
             * @enum {string}
             */
            junction_class: "post-beam" | "post-sill" | "brace" | "joist-beam" | "rafter-peak" | "rafter-foot" | "purlin-rafter";
            /** Member Ids */
            member_ids: string[];
            /**
             * Quantity
             * @default 1
             * @constant
             */
            quantity: 1;
        };
        /** ScheduleRow */
        ScheduleRow: {
            /** Generation Key */
            generation_key: string;
            /** Grade */
            grade: string | null;
            /** Length M */
            length_m: number;
            /** Material Id */
            material_id: string;
            /** Member Id */
            member_id: string;
            /** Nominal Section */
            nominal_section: string;
            /**
             * Quantity
             * @default 1
             * @constant
             */
            quantity: 1;
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /** Section Id */
            section_id: string;
            /** Species */
            species: string | null;
        };
        /** ScheduleUnits */
        ScheduleUnits: {
            /**
             * Count
             * @default 1
             * @constant
             */
            count: "1";
            /**
             * Length
             * @default m
             * @constant
             */
            length: "m";
        };
        /** Section */
        Section: {
            /** Actual Depth M */
            actual_depth_m: number;
            /** Actual Width M */
            actual_width_m: number;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Section";
            /** Nominal Label */
            nominal_label: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /**
             * Shape
             * @constant
             */
            shape: "rectangular";
        };
        /** SetConnectionType */
        SetConnectionType: {
            args: components["schemas"]["ConnectionTypeArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetConnectionType";
        };
        /** SetConnectionTypeStep */
        SetConnectionTypeStep: {
            args: components["schemas"]["ConnectionTypeArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetConnectionType";
        };
        /** SetFootprintDimensions */
        SetFootprintDimensions: {
            args: components["schemas"]["FootprintArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetFootprintDimensions";
        };
        /** SetFootprintDimensionsStep */
        SetFootprintDimensionsStep: {
            args: components["schemas"]["FootprintArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetFootprintDimensions";
        };
        /** SetFrameParameters */
        SetFrameParameters: {
            args: components["schemas"]["FrameParametersArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetFrameParameters";
        };
        /** SetFrameParametersStep */
        SetFrameParametersStep: {
            args: components["schemas"]["FrameParametersArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetFrameParameters";
        };
        /** SetGableRoofParameters */
        SetGableRoofParameters: {
            args: components["schemas"]["GableRoofArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetGableRoofParameters";
        };
        /** SetGableRoofParametersStep */
        SetGableRoofParametersStep: {
            args: components["schemas"]["GableRoofArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetGableRoofParameters";
        };
        /** SetMemberSection */
        SetMemberSection: {
            args: components["schemas"]["MemberSectionArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetMemberSection";
        };
        /** SetMemberSectionStep */
        SetMemberSectionStep: {
            args: components["schemas"]["_MemberSectionStepArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetMemberSection";
        };
        /** SetOpening */
        SetOpening: {
            args: components["schemas"]["SetOpeningArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetOpening";
        };
        /**
         * SetOpeningArgs
         * @description Replaces one opening's dimensions and position in its own wall; its kind and wall do not change.
         */
        SetOpeningArgs: {
            /** Height M */
            height_m: number;
            /** Offset M */
            offset_m: number;
            /** Opening Id */
            opening_id: string;
            /** Sill Height M */
            sill_height_m: number;
            /** Width M */
            width_m: number;
        };
        /** SetOpeningStep */
        SetOpeningStep: {
            args: components["schemas"]["_SetOpeningStepArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetOpening";
        };
        /**
         * SetSiteRequest
         * @description The project's private site (SITE-001 §6.1; D131): both keys required, JSON numbers, stored as sent.
         * @example {
         *       "latitude": 44.2622,
         *       "longitude": -72.5809
         *     }
         */
        SetSiteRequest: {
            /**
             * Latitude
             * @description Degrees, WGS 84.
             */
            latitude: number;
            /**
             * Longitude
             * @description Degrees, WGS 84.
             */
            longitude: number;
        };
        /** SetSiteResponse */
        SetSiteResponse: {
            /**
             * Looked Up
             * @description The results this request looked up rather than reused (D143); may be empty.
             */
            looked_up: ("snow" | "elevation")[];
            site: components["schemas"]["Site"];
        };
        /** SetStoryHeights */
        SetStoryHeights: {
            args: components["schemas"]["StoryHeightsArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetStoryHeights";
        };
        /** SetStoryHeightsStep */
        SetStoryHeightsStep: {
            args: components["schemas"]["StoryHeightsArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetStoryHeights";
        };
        /**
         * SetTargetsRequest
         * @description D141's three optional targets; an absent or null target is not set.
         */
        SetTargetsRequest: {
            /** @default null */
            budget: components["schemas"]["Budget"] | null;
            /**
             * Carbon Kg
             * @default null
             */
            carbon_kg: number | null;
            /**
             * Format
             * @constant
             */
            format: 1;
            /**
             * Wall U Value W M2 K
             * @default null
             */
            wall_u_value_w_m2_k: number | null;
        };
        /** SetTimberGrid */
        SetTimberGrid: {
            args: components["schemas"]["TimberGridArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetTimberGrid";
        };
        /** SetTimberGridStep */
        SetTimberGridStep: {
            args: components["schemas"]["TimberGridArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetTimberGrid";
        };
        /** SetWallAssembly */
        SetWallAssembly: {
            args: components["schemas"]["WallAssemblyArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetWallAssembly";
        };
        /** SetWallAssemblyStep */
        SetWallAssemblyStep: {
            args: components["schemas"]["_WallAssemblyStepArgs"];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "SetWallAssembly";
        };
        /**
         * Site
         * @description Owner-only; outside the design, its history, and the AI's context (D131, D146).
         */
        Site: {
            elevation: components["schemas"]["SiteElevation"];
            /** Latitude */
            latitude: number;
            /** Longitude */
            longitude: number;
            /** Set At */
            set_at: string;
            snow: components["schemas"]["SiteSnow"];
        };
        /**
         * SiteElevation
         * @description The site's elevation, or why there is none (SITE-001 §7.3). Shown and recorded, not used in loads.
         */
        SiteElevation: {
            /** Elevation M */
            elevation_m: number | null;
            /** Reason */
            reason: ("not_configured" | "service_failed" | "no_value" | "unrecognized_reply") | null;
            reported: components["schemas"]["SiteReported"] | null;
            /** Retrieved At */
            retrieved_at: string;
            source: components["schemas"]["SiteResultSource"];
            /**
             * Status
             * @enum {string}
             */
            status: "found" | "not_available";
        };
        /** SiteElevationService */
        SiteElevationService: {
            /** Available */
            available: boolean;
            /**
             * Provider
             * @description `usgs-epqs` or `standin`; null when not configured.
             */
            provider: string | null;
            /**
             * Provider Name
             * @description The name the disclosure shows: `USGS Elevation Point Query Service` or `Test stand-in`.
             */
            provider_name: string | null;
            /** Test Values */
            test_values: boolean;
        };
        /**
         * SiteLookupStatus
         * @description What the disclosure names and whether values are test values (SITE-001 §6.5, §11).
         */
        SiteLookupStatus: {
            elevation: components["schemas"]["SiteElevationService"];
            /**
             * Lookups Per Hour
             * @description Lookups per actor per hour (D145).
             */
            lookups_per_hour: number;
            snow: components["schemas"]["SiteSnowService"];
        };
        /** SiteReported */
        SiteReported: {
            /**
             * Unit
             * @enum {string}
             */
            unit: "psf" | "m";
            /**
             * Value
             * @description Exactly as the service gave it, as text.
             */
            value: string;
        };
        /** SiteResponse */
        SiteResponse: {
            site: components["schemas"]["Site"] | null;
        };
        /** SiteResultSource */
        SiteResultSource: {
            /**
             * Provider
             * @description `asce-hazard-tool`, `usgs-epqs`, `standin`, or `none`.
             */
            provider: string;
            /**
             * Test Values
             * @description True for the stand-ins: test values, not real data (D142).
             */
            test_values: boolean;
            /** Version */
            version: string;
        };
        /**
         * SiteSnow
         * @description ASCE 7-22's ground snow load for Risk Category II, or why there is none (SITE-001 §7.3; D144).
         */
        SiteSnow: {
            /**
             * Ground Snow Load Kpa
             * @description `found` only: the reported psf converted exactly, rounded once.
             */
            ground_snow_load_kpa: number | null;
            /** Reason */
            reason: ("case_study" | "alaska_local_values" | "not_configured" | "service_failed" | "limit_at_service" | "no_value" | "unrecognized_reply") | null;
            reported: components["schemas"]["SiteReported"] | null;
            /** Retrieved At */
            retrieved_at: string;
            /**
             * Risk Category
             * @constant
             */
            risk_category: 2;
            source: components["schemas"]["SiteResultSource"];
            /**
             * Standard
             * @constant
             */
            standard: "ASCE/SEI 7-22";
            /**
             * Status
             * @enum {string}
             */
            status: "found" | "unsupported" | "not_available";
        };
        /** SiteSnowService */
        SiteSnowService: {
            /** Available */
            available: boolean;
            /**
             * Provider
             * @description `asce-hazard-tool` or `standin`; null when not configured.
             */
            provider: string | null;
            /**
             * Provider Name
             * @description The name the disclosure shows: `ASCE Hazard Tool` or `Test stand-in`.
             */
            provider_name: string | null;
            /**
             * Risk Category
             * @constant
             */
            risk_category: 2;
            /**
             * Standard
             * @constant
             */
            standard: "ASCE/SEI 7-22";
            /** Test Values */
            test_values: boolean;
        };
        /**
         * Semantic building snapshot (model schema version 3)
         * @description A semantic snapshot, model schema version 3 (building-model.md §3, §3.3, §3.4).
         */
        Snapshot: {
            building: components["schemas"]["Building"];
            /** Created At */
            created_at: string;
            /** Entities */
            entities: (components["schemas"]["Building"] | components["schemas"]["Footprint"] | components["schemas"]["Level"] | components["schemas"]["GableRoof"] | components["schemas"]["TimberGrid"] | components["schemas"]["FrameSystem"] | components["schemas"]["TimberMember"] | components["schemas"]["Connection"] | components["schemas"]["Section"] | components["schemas"]["Material"] | components["schemas"]["WallSystem"] | components["schemas"]["AssemblyDefinition"] | components["schemas"]["Wall"] | components["schemas"]["WallFramingPiece"] | components["schemas"]["Opening"])[];
            /**
             * Model Schema Version
             * @constant
             */
            model_schema_version: 3;
            /** Parent Revision Id */
            parent_revision_id: string | null;
            /** Project Id */
            project_id: string;
            /** Revision Id */
            revision_id: string;
        };
        /** SnowBasis */
        SnowBasis: {
            /** Ce */
            Ce: number;
            /** Cs */
            Cs: number;
            /** Ct */
            Ct: number;
            /** Cases */
            cases: ("balanced" | "unbalanced-wind-from-south" | "unbalanced-wind-from-north" | "minimum")[];
            /** Pf Kpa */
            pf_kpa: number;
            /** Pg Kpa */
            pg_kpa: number;
            /** Pm Kpa */
            pm_kpa: number | null;
            /** Ps Kpa */
            ps_kpa: number;
            unbalanced: components["schemas"]["UnbalancedSnow"] | null;
            /** Unbalanced Note */
            unbalanced_note: string;
        };
        /**
         * StepReference
         * @description D101: "the record that step ``created_by_step`` created", in place of a UUID argument.
         */
        StepReference: {
            /** Created By Step */
            created_by_step: number;
        };
        /**
         * Stored
         * @description Carbon stored in straw and timber, gated on its own (§10.2), never netted with the fossil total.
         */
        Stored: {
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "none" | "partial" | "complete";
            total: components["schemas"]["homedesign__estimating__carbon__Range"] | null;
        };
        /** StoredCarbon */
        StoredCarbon: {
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "complete" | "partial" | "none";
            total: components["schemas"]["CarbonTotals"] | null;
        };
        /** StoredCarbonBook */
        StoredCarbonBook: {
            book: components["schemas"]["CarbonBook"];
            /** Carbon Book Id */
            carbon_book_id: string;
            /** Set At */
            set_at: string;
            /** Set By */
            set_by: string;
            /** Version */
            version: number;
        };
        /** StoredPriceBook */
        StoredPriceBook: {
            /** Book */
            book: components["schemas"]["PriceBook"] | components["schemas"]["LegacyPriceBook"];
            /** Price Book Id */
            price_book_id: string;
            /** Set At */
            set_at: string;
            /** Set By */
            set_by: string;
            /** Version */
            version: number;
        };
        /** StoredTargets */
        StoredTargets: {
            /** Set At */
            set_at: string;
            /** Set By */
            set_by: string;
            targets: components["schemas"]["SetTargetsRequest"];
            /** Targets Id */
            targets_id: string;
            /** Version */
            version: number;
        };
        /** StoryHeightsArgs */
        StoryHeightsArgs: {
            /** Story Heights M */
            story_heights_m: number[];
        };
        /** structural_checks payload (artifacts.md §8A) */
        StructuralChecksPayload: {
            /** Assumptions */
            assumptions: components["schemas"]["Assumption"][];
            /**
             * Assurance
             * @constant
             */
            assurance: "automated-preliminary";
            basis: components["schemas"]["ChecksBasis"];
            /** Calculations */
            calculations: components["schemas"]["MemberCalculation"][];
            /** Members */
            members: components["schemas"]["MemberCheckResult"][];
            /** Not Checked */
            not_checked: components["schemas"]["NotCheckedTopic"][];
            summary: components["schemas"]["ChecksSummary"];
            units: components["schemas"]["ChecksUnits"];
        };
        /** StructureRow */
        StructureRow: {
            /** Checked */
            checked: number | null;
            /** Connections Not Checked */
            connections_not_checked: number | null;
            /** Missing Information */
            missing_information: number | null;
            /** Not Checked */
            not_checked: number | null;
            /** Over Capacity */
            over_capacity: number | null;
            /** Over Capacity Flag */
            over_capacity_flag: boolean;
            /**
             * Status
             * @enum {string}
             */
            status: "available" | "not_available";
            /** Text */
            text: string | null;
            /** Within Estimated Loads */
            within_estimated_loads: number | null;
        };
        /**
         * StudFraming
         * @description A stud infill framing layer (D066, D067; MODEL-006 §4.3). Kings, jacks, cripples, and rough sills take the stud section (D076).
         */
        StudFraming: {
            /** Framing Material Id */
            framing_material_id: string;
            framing_thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            /** Girt Count */
            girt_count: number;
            /** Girt Section Id */
            girt_section_id: string | null;
            /** Header Section Id */
            header_section_id: string;
            /** Jack Threshold Width M */
            jack_threshold_width_m: number;
            /** Stud Section Id */
            stud_section_id: string;
            /** Stud Spacing M */
            stud_spacing_m: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "STUD";
        };
        /** StudFramingSummary */
        StudFramingSummary: {
            /** Framing Material Id */
            framing_material_id: string;
            /** Framing Material Name */
            framing_material_name: string;
            framing_thermal_conductivity_w_m_k: components["schemas"]["DeclaredValue"] | null;
            /** Girt Count */
            girt_count: number;
            /** Girt Section */
            girt_section: string | null;
            /** Header Section */
            header_section: string;
            /** Jack Threshold Width M */
            jack_threshold_width_m: number;
            /** Stud Section */
            stud_section: string;
            /** Stud Spacing M */
            stud_spacing_m: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "STUD";
        };
        /** Subtotal */
        Subtotal: {
            fossil: components["schemas"]["GroupRange"];
            /**
             * Group
             * @enum {string}
             */
            group: "frame" | "walls" | "connections";
            stored: components["schemas"]["GroupRange"];
        };
        /** TargetStanding */
        TargetStanding: {
            /**
             * Status
             * @enum {string}
             */
            status: "within" | "over" | "straddles" | "missing";
            /**
             * Text
             * @enum {string}
             */
            text: "Within target" | "Over target" | "Range straddles target" | "Missing information";
        };
        /** TargetsResponse */
        TargetsResponse: {
            targets: components["schemas"]["StoredTargets"] | null;
        };
        /** TargetsSet */
        TargetsSet: {
            /** Set At */
            set_at: string;
            /** Targets Id */
            targets_id: string;
            /** Version */
            version: number;
        };
        /** ThermalDefinition */
        ThermalDefinition: {
            /** Assembly Label */
            assembly_label: string;
            center_of_cavity: components["schemas"]["PathFigure"];
            framing_path: components["schemas"]["PathFigure"];
            parallel_path: components["schemas"]["AreaWeightedFigure"];
        };
        /** ThermalFigures */
        ThermalFigures: {
            all_walls: components["schemas"]["AreaWeightedFigure"];
            /** Definitions */
            definitions: components["schemas"]["ThermalDefinition"][];
            method: components["schemas"]["ThermalMethod"];
        };
        /** ThermalMethod */
        ThermalMethod: {
            /**
             * Id
             * @constant
             */
            id: "parallel-path-1";
            /** Notes */
            notes: string[];
        };
        /** TimberGrid */
        TimberGrid: {
            /** Generation Rule Version */
            generation_rule_version: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "TimberGrid";
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** X Lines */
            x_lines: components["schemas"]["XGridLine"][];
            /** Y Lines */
            y_lines: components["schemas"]["YGridLine"][];
        };
        /** TimberGridArgs */
        TimberGridArgs: {
            /** X Lines */
            x_lines: components["schemas"]["GridLineArg"][];
            /** Y Lines */
            y_lines: components["schemas"]["GridLineArg"][];
        };
        /** TimberMember */
        TimberMember: {
            /** End M */
            end_m: number[];
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "TimberMember";
            /** Material Id */
            material_id: string;
            /**
             * Member Role
             * @enum {string}
             */
            member_role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /**
             * Schema Version
             * @constant
             */
            schema_version: 2;
            /** Section Id */
            section_id: string;
            /** Start M */
            start_m: number[];
        };
        /** timber_schedule payload (artifacts.md §7) */
        TimberSchedulePayload: {
            /** Aggregates */
            aggregates: components["schemas"]["ScheduleAggregate"][];
            /** Assumptions */
            assumptions: components["schemas"]["Assumption"][];
            /** Connection Aggregates */
            connection_aggregates: components["schemas"]["ConnectionAggregate"][];
            connection_catalog: components["schemas"]["ConnectionCatalog"];
            /** Connections */
            connections: components["schemas"]["ScheduleConnectionRow"][];
            /**
             * Length Basis
             * @default reference_axis
             * @constant
             */
            length_basis: "reference_axis";
            /** Members */
            members: components["schemas"]["ScheduleRow"][];
            /**
             * @default {
             *       "count": "1",
             *       "length": "m"
             *     }
             */
            units: components["schemas"]["ScheduleUnits"];
        };
        /** UnbalancedSnow */
        UnbalancedSnow: {
            /** W2 */
            W2: number;
            /** Extent M */
            extent_m: number;
            /** Gamma Kn M3 */
            gamma_kn_m3: number;
            /** Hd M */
            hd_m: number;
            /** Surcharge Kpa */
            surcharge_kpa: number;
        };
        /** UndoArgs */
        UndoArgs: {
            /** Target Revision Id */
            target_revision_id: string;
        };
        /** UndoToRevision */
        UndoToRevision: {
            args: components["schemas"]["UndoArgs"];
            /** Base Revision Id */
            base_revision_id: string;
            /** Command Id */
            command_id: string;
            /** Project Id */
            project_id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            type: "UndoToRevision";
        };
        /** UserOrigin */
        UserOrigin: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "user";
        };
        /**
         * Wall
         * @description A generated wall in one perimeter bay of one story (D065; MODEL-006 §4.4).
         */
        Wall: {
            /** Assembly Definition Id */
            assembly_definition_id: string;
            /** End M */
            end_m: number[];
            /** Framing Ids */
            framing_ids: string[];
            /** Generation Key */
            generation_key: string;
            /** Height M */
            height_m: number;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "Wall";
            /** Level Id */
            level_id: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Start M */
            start_m: number[];
        };
        /**
         * WallAssemblyArgs
         * @description D068: one project-wide wall assembly (MODEL-006 §8.1).
         */
        WallAssemblyArgs: {
            /** Assembly Definition Id */
            assembly_definition_id: string;
        };
        /** WallBasis */
        WallBasis: {
            /** Framing */
            framing: components["schemas"]["WallFraming"][];
            /** Generation Key */
            generation_key: string;
            /** Height M */
            height_m: number;
            /** Layers */
            layers: components["schemas"]["WallLayer"][];
            /** Length M */
            length_m: number;
        };
        /**
         * WallChanges
         * @description Generated walls the commit adds, removes, or changes (MODEL-006 §8.6), shaped like `members`.
         */
        WallChanges: {
            /** Added */
            added: components["schemas"]["WallRef"][];
            /** Removed */
            removed: components["schemas"]["WallRef"][];
            /** Updated */
            updated: string[];
        };
        /** WallFraming */
        WallFraming: {
            /** Material */
            material: string;
            /** Volume M3 */
            volume_m3: number;
        };
        /**
         * WallFramingChanges
         * @description Generated wall framing pieces the commit adds, removes, or changes (MODEL-006 §8.6), shaped like `members`.
         */
        WallFramingChanges: {
            /** Added */
            added: components["schemas"]["WallFramingRef"][];
            /** Removed */
            removed: components["schemas"]["WallFramingRef"][];
            /** Updated */
            updated: string[];
        };
        /**
         * WallFramingPiece
         * @description One generated wall framing piece (D066; MODEL-006 §4.5). No connection records.
         */
        WallFramingPiece: {
            /** End M */
            end_m: number[];
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "WallFramingPiece";
            /** Material Id */
            material_id: string;
            /** Opening Id */
            opening_id: string | null;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Section Id */
            section_id: string;
            /** Start M */
            start_m: number[];
        };
        /** WallFramingRef */
        WallFramingRef: {
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
        };
        /** WallFramingRow */
        WallFramingRow: {
            /** Generation Key */
            generation_key: string;
            /** Grade */
            grade: string | null;
            /** Length M */
            length_m: number;
            /** Material Id */
            material_id: string;
            /** Nominal Section */
            nominal_section: string;
            /** Opening Id */
            opening_id: string | null;
            /** Piece Id */
            piece_id: string;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /**
             * Quantity
             * @default 1
             * @constant
             */
            quantity: 1;
            /** Section Id */
            section_id: string;
            /** Species */
            species: string | null;
            /** Wall Id */
            wall_id: string;
        };
        /** WallLayer */
        WallLayer: {
            /** Material */
            material: string;
            /** Thickness M */
            thickness_m: number;
        };
        /**
         * WallLayerSpan
         * @description A layer's signed interval along the wall's outward normal, 0 at the reference plane (D083).
         */
        WallLayerSpan: {
            /**
             * Function
             * @enum {string}
             */
            function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            /** Inner M */
            inner_m: number;
            /** Name */
            name: string;
            /** Outer M */
            outer_m: number;
        };
        /** WallRef */
        WallRef: {
            /** Generation Key */
            generation_key: string;
            /** Id */
            id: string;
        };
        /**
         * WallSystem
         * @description The wall rule version, D068's project-wide default definition, and the walls and openings (D073).
         */
        WallSystem: {
            /** Default Assembly Definition Id */
            default_assembly_definition_id: string;
            /** Generation Rule Version */
            generation_rule_version: string;
            /** Id */
            id: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "WallSystem";
            /** Opening Ids */
            opening_ids: string[];
            /**
             * Schema Version
             * @constant
             */
            schema_version: 1;
            /** Wall Ids */
            wall_ids: string[];
        };
        /**
         * WallVoid
         * @description A rough opening in wall-local coordinates: ``u`` along the wall from its start, ``v`` up from its base.
         */
        WallVoid: {
            /** Opening Id */
            opening_id: string;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /** U M */
            u_m: number[];
            /** V M */
            v_m: number[];
        };
        /**
         * XGridLine
         * @description A grid line across X with a stable identity (D042).
         */
        XGridLine: {
            /** Fraction */
            fraction: number;
            /** Id */
            id: string;
        };
        /**
         * YGridLine
         * @description A grid line across Y with a stable identity (D042).
         */
        YGridLine: {
            /** Fraction */
            fraction: number;
            /** Id */
            id: string;
        };
        /** _AddOpeningStepArgs */
        _AddOpeningStepArgs: {
            /** Height M */
            height_m: number;
            /** Offset M */
            offset_m: number;
            /**
             * Opening Kind
             * @enum {string}
             */
            opening_kind: "WINDOW" | "DOOR";
            /** Sill Height M */
            sill_height_m: number;
            /** Wall Id */
            wall_id: string | components["schemas"]["StepReference"];
            /** Width M */
            width_m: number;
        };
        /** _MemberSectionStepArgs */
        _MemberSectionStepArgs: {
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            /** Section Id */
            section_id: string | components["schemas"]["StepReference"];
        };
        /** _RemoveOpeningStepArgs */
        _RemoveOpeningStepArgs: {
            /** Opening Id */
            opening_id: string | components["schemas"]["StepReference"];
        };
        /** _SetOpeningStepArgs */
        _SetOpeningStepArgs: {
            /** Height M */
            height_m: number;
            /** Offset M */
            offset_m: number;
            /** Opening Id */
            opening_id: string | components["schemas"]["StepReference"];
            /** Sill Height M */
            sill_height_m: number;
            /** Width M */
            width_m: number;
        };
        /** _WallAssemblyStepArgs */
        _WallAssemblyStepArgs: {
            /** Assembly Definition Id */
            assembly_definition_id: string | components["schemas"]["StepReference"];
        };
        /** AssemblyLine */
        homedesign__estimating__carbon__AssemblyLine: {
            /** Assembly Label */
            assembly_label: string;
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "assembly";
            /** Layer */
            layer: string;
            /**
             * Layer Function
             * @enum {string}
             */
            layer_function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            /** Material Name */
            material_name: string;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m3";
            /** Quantity Value */
            quantity_value: number;
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
        };
        /** ConnectionLine */
        homedesign__estimating__carbon__ConnectionLine: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "connection";
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "each";
            /** Quantity Value */
            quantity_value: number;
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
        };
        /**
         * MissingItem
         * @description One missing factor per material or connection type and part, for ALT-001's data readiness list (§10.3).
         */
        homedesign__estimating__carbon__MissingItem: {
            /** Key */
            key: string;
            /**
             * Part
             * @enum {string}
             */
            part: "fossil" | "stored";
            /** Text */
            text: string;
        };
        /**
         * Part
         * @description One part of a line or summary (§7.2): ``known`` with where its factor came from, its unit, its density and
         *     mass when per ``kg``, the factor range in grams per unit, and the amount range in whole kilograms; or ``missing``,
         *     every other field null (never 0, D075). ``region`` is the table row's; the owner's book states none.
         */
        homedesign__estimating__carbon__Part: {
            /** As Of */
            as_of: string | null;
            /** Density Kg M3 */
            density_kg_m3: number | null;
            /** From */
            from: ("override" | "table") | null;
            /** High G */
            high_g: number | null;
            /** High Kg */
            high_kg: number | null;
            /** Low G */
            low_g: number | null;
            /** Low Kg */
            low_kg: number | null;
            /** Mass Kg */
            mass_kg: number | null;
            /** Region */
            region: string | null;
            /** Source */
            source: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "known" | "missing";
            /** Unit */
            unit: ("m3" | "kg" | "each") | null;
        };
        /** Range */
        homedesign__estimating__carbon__Range: {
            /** High Kg */
            high_kg: number;
            /** Low Kg */
            low_kg: number;
        };
        /** Scope */
        homedesign__estimating__carbon__Scope: {
            /**
             * Label
             * @constant
             */
            label: "Frame and walls only: not the carbon of a whole house";
            /** Not Included */
            not_included: string[];
        };
        /** TimberLine */
        homedesign__estimating__carbon__TimberLine: {
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "timber";
            /** Material Name */
            material_name: string;
            /** Nominal Section */
            nominal_section: string;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m3";
            /** Quantity Value */
            quantity_value: number;
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
        };
        /** WallFramingLine */
        homedesign__estimating__carbon__WallFramingLine: {
            fossil: components["schemas"]["homedesign__estimating__carbon__Part"];
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "wallframing";
            /** Material Name */
            material_name: string;
            /** Nominal Section */
            nominal_section: string;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m3";
            /** Quantity Value */
            quantity_value: number;
            stored: components["schemas"]["homedesign__estimating__carbon__Part"];
        };
        /**
         * AssemblyLine
         * @description One line per definition and layer in use, the framing layer's fill included (D070, D082; ART-003 §7.1).
         */
        homedesign__estimating__estimate__AssemblyLine: {
            /** Assembly Label */
            assembly_label: string;
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "assembly";
            labor: components["schemas"]["homedesign__estimating__estimate__Part"];
            /** Layer */
            layer: string;
            /**
             * Layer Function
             * @enum {string}
             */
            layer_function: "FINISH" | "SHEATHING" | "INSULATION" | "FRAMING";
            material: components["schemas"]["homedesign__estimating__estimate__Part"];
            /** Material Name */
            material_name: string;
            /** Priced */
            priced: boolean;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m2";
            /** Quantity Value */
            quantity_value: number;
        };
        /** ConnectionLine */
        homedesign__estimating__estimate__ConnectionLine: {
            /**
             * Connection Type
             * @enum {string}
             */
            connection_type: "PEGGED_MORTISE_TENON" | "BRIDLE" | "HOUSED_DOVETAIL" | "STEEL_KNIFE_PLATE" | "JOIST_HANGER";
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "connection";
            labor: components["schemas"]["homedesign__estimating__estimate__Part"];
            material: components["schemas"]["homedesign__estimating__estimate__Part"];
            /** Priced */
            priced: boolean;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "each";
            /** Quantity Value */
            quantity_value: number;
        };
        /**
         * MissingItem
         * @description One missing item, for ALT-001's data readiness list and the browser's words (§10.3).
         */
        homedesign__estimating__estimate__MissingItem: {
            /**
             * Category
             * @enum {string}
             */
            category: "materials" | "labor" | "subcontractors" | "site_work" | "permits" | "contingency";
            /** Key */
            key: string | null;
            /** Part */
            part: ("material" | "labor") | null;
            /** Text */
            text: string;
        };
        /**
         * Part
         * @description A line's material or labor (§7.1): ``priced`` with its unit and amount ranges; ``included`` (labor in the
         *     material price); ``excluded`` (labor, D160, with the reason); or ``missing`` (every other field null, never 0).
         */
        homedesign__estimating__estimate__Part: {
            /** As Of */
            as_of: string | null;
            /** From */
            from: ("override" | "table") | null;
            /** High Minor */
            high_minor: number | null;
            /** Low Minor */
            low_minor: number | null;
            /** Reason */
            reason: string | null;
            /** Region */
            region: string | null;
            /** Source */
            source: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "priced" | "included" | "excluded" | "missing";
            /** Unit High Minor */
            unit_high_minor: number | null;
            /** Unit Low Minor */
            unit_low_minor: number | null;
        };
        /** Range */
        homedesign__estimating__estimate__Range: {
            /** High Minor */
            high_minor: number;
            /** Low Minor */
            low_minor: number;
        };
        /** Scope */
        homedesign__estimating__estimate__Scope: {
            /**
             * Label
             * @constant
             */
            label: "Frame and walls only: not the cost of a whole house";
            /** Not Included */
            not_included: string[];
        };
        /** TimberLine */
        homedesign__estimating__estimate__TimberLine: {
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "timber";
            labor: components["schemas"]["homedesign__estimating__estimate__Part"];
            material: components["schemas"]["homedesign__estimating__estimate__Part"];
            /** Nominal Section */
            nominal_section: string;
            /** Priced */
            priced: boolean;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m";
            /** Quantity Value */
            quantity_value: number;
            /**
             * Role
             * @enum {string}
             */
            role: "POST" | "BEAM" | "SILL" | "FLOOR_JOIST" | "PRINCIPAL_RAFTER" | "PURLIN" | "KNEE_BRACE";
        };
        /**
         * WallFramingLine
         * @description One line per wall framing kind and section in use, priced per meter, with its count beside (D070).
         */
        homedesign__estimating__estimate__WallFramingLine: {
            /** Count */
            count: number;
            /** Key */
            key: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "wallframing";
            labor: components["schemas"]["homedesign__estimating__estimate__Part"];
            material: components["schemas"]["homedesign__estimating__estimate__Part"];
            /** Nominal Section */
            nominal_section: string;
            /**
             * Piece Kind
             * @enum {string}
             */
            piece_kind: "STUD" | "GIRT" | "KING" | "JACK" | "HEADER" | "ROUGH_SILL" | "CRIPPLE" | "BUCK_JAMB" | "BUCK_HEAD" | "BUCK_SILL";
            /** Priced */
            priced: boolean;
            /**
             * Quantity Unit
             * @constant
             */
            quantity_unit: "m";
            /** Quantity Value */
            quantity_value: number;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    getAiStatus: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The status. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiStatus"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    listProjects: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The projects. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectList"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    createProject: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description The creation envelope. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateProjectRequest"];
            };
        };
        responses: {
            /** @description Idempotent retry (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResponse"];
                };
            };
            /** @description Created. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getProject: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The project. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    listAlternatives: {
        parameters: {
            query?: {
                limit?: string | null;
                before?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description One page. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeList"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    createAlternative: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The label and the origin. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateAlternativeRequest"];
            };
        };
        responses: {
            /** @description An idempotent retry with the same `request_key` (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description The new alternative. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getReadyMadeAlternatives: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The offers. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadyMadeOffers"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getAlternative: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The record. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getAlternativeArtifact: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
                artifact_type: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The envelope. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ArtifactEnvelope"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    discardAlternative: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        /** @description An empty object. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["DiscardAlternativeRequest"];
            };
        };
        responses: {
            /** @description The record, now `discarded`. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    recreateAlternative: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        /** @description The key and an optional new label. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecreateAlternativeRequest"];
            };
        };
        responses: {
            /** @description An idempotent retry (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description The new alternative (origin `recreated`). */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getAlternativeSnapshot: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The candidate. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Snapshot"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    appendAlternativeStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        /** @description The key, the version the editor read, and the step. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["AppendAlternativeStepRequest"];
            };
        };
        responses: {
            /** @description An idempotent retry (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description The record at its new version. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    previewAlternativeStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        /** @description The version and the step. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["AlternativeStepPreviewRequest"];
            };
        };
        responses: {
            /** @description The preview body. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeStepPreview"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    removeLastAlternativeStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        /** @description The key and the version the editor read. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["RemoveLastStepRequest"];
            };
        };
        responses: {
            /** @description An idempotent retry (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description The record at its new version. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getAlternativeViews: {
        parameters: {
            query?: {
                version?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                alternative_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Both views. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlternativeViews"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getArtifactManifest: {
        parameters: {
            query?: {
                revision_id?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The manifest. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Manifest"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getArtifact: {
        parameters: {
            query?: {
                revision_id?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                artifact_type: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description CURRENT, UNAVAILABLE (partial payload when provided), or FAILED (with error). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ArtifactEnvelope"];
                };
            };
            /** @description MISSING: no registered derivation; no payload. */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ArtifactEnvelope"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getCarbonBook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The current version. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CarbonBookResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    setCarbonBook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The carbon book, format 1. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["CarbonBook"];
            };
        };
        responses: {
            /** @description The new version. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CarbonBookSet"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    commitCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The command and, when required, its preview token. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitRequest"];
            };
        };
        responses: {
            /** @description A no-op (D045) or an idempotent retry (`replayed: true`). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResponse"];
                };
            };
            /** @description A new revision. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description PREVIEW_REQUIRED: a consequential command needs a preview token. */
            428: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    previewCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description A command envelope. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["Command"];
            };
        };
        responses: {
            /** @description The proposed change and a preview token. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PreviewResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getComparison: {
        parameters: {
            query?: {
                alternatives?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The comparison. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Comparison"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getDataReadiness: {
        parameters: {
            query?: {
                revision_id?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The list. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DataReadiness"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getPriceBook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The current version. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceBookResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    setPriceBook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The price book, format 2. A VS-01 book (no format) is refused. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["PriceBook"];
            };
        };
        responses: {
            /** @description The new version. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceBookSet"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    listProposals: {
        parameters: {
            query?: {
                limit?: string | null;
                before?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description One page. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalList"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    createProposal: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The request in words. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateProposalRequest"];
            };
        };
        responses: {
            /** @description An idempotent retry with the same `request_key` (`replayed: true`, D109). */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalRecord"];
                };
            };
            /** @description The new record (`proposal`, `no_change`, or `invalid`). */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description REVISION_CONFLICT, IDEMPOTENCY_CONFLICT, ALTERNATIVE_VERSION_CONFLICT, PREVIEW_INVALID, or PREVIEW_EXPIRED. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description AI_RATE_LIMITED: the caller's request limit is reached; `Retry-After` gives the seconds to wait (D095, D104). */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description AI_UNAVAILABLE: no AI engine is configured, the provider failed, or the 60 s deadline passed (D095, D111). */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getProposal: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                proposal_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The record. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    rejectProposal: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                proposal_id: string;
            };
            cookie?: never;
        };
        /** @description An empty object. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["RejectProposalRequest"];
            };
        };
        responses: {
            /** @description The record, now `rejected`. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalRecord"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getProposalViews: {
        parameters: {
            query?: {
                command_id?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                proposal_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Both views. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalViews"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    listRevisions: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The revisions. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RevisionList"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getRevision: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                revision_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The snapshot. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Snapshot"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The site. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    setSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The site's coordinates. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetSiteRequest"];
            };
        };
        responses: {
            /** @description The stored site. A failed lookup is a stored `not_available` result, never an error. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetSiteResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description SITE_LOOKUP_LIMITED: the caller's site-lookup limit is reached; `Retry-After` gives the seconds to wait; nothing is stored (D145). */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    deleteSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Deleted, or there was no site. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getTargets: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The current version. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TargetsResponse"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    setTargets: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        /** @description The targets, format 1. */
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetTargetsRequest"];
            };
        };
        responses: {
            /** @description The new version. */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TargetsSet"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Project, revision, or artifact type not found, or not visible to the caller (D050). */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description The body is not application/json. */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description VALIDATION_FAILED or UNSUPPORTED_CONFIGURATION, with details. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
    getSiteLookupStatus: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The status. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteLookupStatus"];
                };
            };
            /** @description Missing or unknown bearer token (UNAUTHORIZED). */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
            /** @description Any other error, including 500 INTERNAL. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorEnvelope"];
                };
            };
        };
    };
}
