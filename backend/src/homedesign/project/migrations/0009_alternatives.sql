-- ALT-001 §4 (D138, D140, D141, D169-D171): alternatives as append-only change sets on a base revision, their
-- versions and their one closing event; the proposal's `kept` event; the alternative an ApplyAlternative attempt
-- applied (operations.alternative_id); and the owner's targets, versioned per project. Status is derived on read.

CREATE TABLE alternatives (
    log_position            bigint GENERATED ALWAYS AS IDENTITY UNIQUE,  -- append order (list order and cursor)
    alternative_id          uuid PRIMARY KEY,                            -- mint("alternative", project, actor, request_key)
    project_id              uuid NOT NULL REFERENCES projects (project_id),
    actor_id                uuid NOT NULL,
    request_key             uuid NOT NULL,
    request_hash            text NOT NULL,
    label                   text NOT NULL CHECK (char_length(label) BETWEEN 1 AND 80),
    base_revision_id        uuid NOT NULL REFERENCES revisions (revision_id),
    origin                  text NOT NULL CHECK (origin IN ('user', 'proposal', 'ready_made', 'recreated')),
    proposal_id             uuid NULL REFERENCES proposals (proposal_id),
    ready_made              text NULL CHECK (ready_made IN ('other_wall_assembly', 'engineered_connections', 'traditional_connections')),
    recreated_from          uuid NULL REFERENCES alternatives (alternative_id),
    recreated_from_version  integer NULL CHECK (recreated_from_version >= 1),
    created_at              timestamptz NOT NULL,
    CHECK ((origin = 'proposal') = (proposal_id IS NOT NULL)),
    CHECK ((origin = 'ready_made') = (ready_made IS NOT NULL)),
    CHECK ((origin = 'recreated') = (recreated_from IS NOT NULL)),
    CHECK ((recreated_from IS NULL) = (recreated_from_version IS NULL)),
    UNIQUE (project_id, actor_id, request_key)  -- idempotency, as D109
);
CREATE INDEX alternatives_by_project ON alternatives (project_id, log_position);

CREATE TABLE alternative_versions (
    alternative_id  uuid NOT NULL REFERENCES alternatives (alternative_id),
    version         integer NOT NULL CHECK (version >= 1),
    steps           jsonb NOT NULL CHECK (jsonb_typeof(steps) = 'array' AND jsonb_array_length(steps) <= 20),  -- D092
    change          text NOT NULL CHECK (change IN ('created', 'appended', 'removed_last')),
    request_key     uuid NULL,
    request_hash    text NULL,
    actor_id        uuid NOT NULL,
    created_at      timestamptz NOT NULL,
    PRIMARY KEY (alternative_id, version),
    UNIQUE (alternative_id, request_key),
    CHECK ((version = 1) = (change = 'created')),
    CHECK ((version = 1) = (request_key IS NULL)),
    CHECK ((request_key IS NULL) = (request_hash IS NULL))
);

CREATE TABLE alternative_events (
    log_position    bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    event_id        uuid PRIMARY KEY,
    alternative_id  uuid NOT NULL UNIQUE REFERENCES alternatives (alternative_id),  -- one event closes an alternative
    project_id      uuid NOT NULL REFERENCES projects (project_id),
    kind            text NOT NULL CHECK (kind IN ('chosen', 'discarded')),
    actor_id        uuid NOT NULL,
    version         integer NULL,
    revision_id     uuid NULL REFERENCES revisions (revision_id),
    operation_id    uuid NULL REFERENCES operations (operation_id),
    created_at      timestamptz NOT NULL,
    CHECK ((kind = 'chosen') = (version IS NOT NULL)),
    CHECK ((kind = 'chosen') = (revision_id IS NOT NULL)),
    CHECK ((kind = 'chosen') = (operation_id IS NOT NULL))
);

-- §5.4 (D140): a kept proposal is closed by a `kept` event naming the alternative that holds its steps.
-- Replacing a constraint and adding a column touch no row, so the append-only trigger allows both.
ALTER TABLE proposal_events DROP CONSTRAINT proposal_events_kind_check;
ALTER TABLE proposal_events ADD CONSTRAINT proposal_events_kind_check CHECK (kind IN ('applied', 'rejected', 'superseded', 'kept'));
ALTER TABLE proposal_events ADD COLUMN alternative_id uuid NULL REFERENCES alternatives (alternative_id);
ALTER TABLE proposal_events ADD CONSTRAINT proposal_events_kept_check CHECK ((kind = 'kept') = (alternative_id IS NOT NULL));

-- §4: set on every ApplyAlternative attempt whose alternative the step source found; existing rows stay null.
ALTER TABLE operations ADD COLUMN alternative_id uuid NULL REFERENCES alternatives (alternative_id);

-- §9 (D141): the owner's targets, versioned and append-only per project, as the price and carbon books.
CREATE TABLE targets (
    project_id  uuid NOT NULL REFERENCES projects (project_id),
    version     integer NOT NULL CHECK (version >= 1),
    targets_id  uuid NOT NULL,
    targets     jsonb NOT NULL,
    set_by      uuid NOT NULL,
    set_at      timestamptz NOT NULL,
    PRIMARY KEY (project_id, version)
);

-- Immutability (D026).
CREATE TRIGGER alternatives_append_only BEFORE UPDATE OR DELETE ON alternatives
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER alternatives_no_truncate BEFORE TRUNCATE ON alternatives
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER alternative_versions_append_only BEFORE UPDATE OR DELETE ON alternative_versions
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER alternative_versions_no_truncate BEFORE TRUNCATE ON alternative_versions
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER alternative_events_append_only BEFORE UPDATE OR DELETE ON alternative_events
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER alternative_events_no_truncate BEFORE TRUNCATE ON alternative_events
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER targets_append_only BEFORE UPDATE OR DELETE ON targets
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER targets_no_truncate BEFORE TRUNCATE ON targets
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
