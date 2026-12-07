-- API-002 §4 (D093, D109, D110, D112): append-only proposal records and events, and the proposal an
-- ApplyProposal attempt applied (operations.proposal_id). A record's status is derived on read (§5.1).

CREATE TABLE proposals (
    log_position         bigint GENERATED ALWAYS AS IDENTITY UNIQUE,  -- append order (list order and cursor)
    proposal_id          uuid PRIMARY KEY,                            -- mint("proposal", project, actor, request_key) (D109)
    project_id           uuid NOT NULL REFERENCES projects (project_id),
    actor_id             uuid NOT NULL,
    request_key          uuid NOT NULL,
    request_hash         text NOT NULL,
    base_revision_id     uuid NOT NULL REFERENCES revisions (revision_id),
    request_text         text NOT NULL,
    thread_id            uuid NOT NULL REFERENCES proposals (proposal_id),
    follows_proposal_id  uuid NULL REFERENCES proposals (proposal_id),
    thread_position      integer NOT NULL CHECK (thread_position BETWEEN 1 AND 10),  -- D105
    engine               text NOT NULL,
    engine_version       text NOT NULL,
    context_format       text NOT NULL,
    outcome              text NOT NULL CHECK (outcome IN ('proposal', 'no_change', 'invalid')),
    explanation          text NOT NULL,
    steps                jsonb NOT NULL CHECK (jsonb_typeof(steps) = 'array'),
    unsupported          text NULL,
    no_change_reason     text NULL,
    attempts             jsonb NOT NULL CHECK (jsonb_typeof(attempts) = 'array'),
    requested_at         timestamptz NOT NULL,
    created_at           timestamptz NOT NULL,
    CHECK (outcome = 'proposal' OR steps = '[]'::jsonb),
    CHECK ((thread_position = 1) = (follows_proposal_id IS NULL)),
    CHECK ((thread_position = 1) = (thread_id = proposal_id)),
    UNIQUE (project_id, actor_id, request_key),  -- D109: idempotency
    UNIQUE (thread_id, thread_position)          -- D110: a thread is a line
);
CREATE INDEX proposals_by_project ON proposals (project_id, log_position);

CREATE TABLE proposal_events (
    log_position   bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    event_id       uuid PRIMARY KEY,
    proposal_id    uuid NOT NULL UNIQUE REFERENCES proposals (proposal_id),  -- one event closes a proposal
    project_id     uuid NOT NULL REFERENCES projects (project_id),
    kind           text NOT NULL CHECK (kind IN ('applied', 'rejected', 'superseded')),
    actor_id       uuid NOT NULL,
    revision_id    uuid NULL REFERENCES revisions (revision_id),
    operation_id   uuid NULL REFERENCES operations (operation_id),
    superseded_by  uuid NULL REFERENCES proposals (proposal_id),
    created_at     timestamptz NOT NULL,
    CHECK ((kind = 'applied') = (revision_id IS NOT NULL)),
    CHECK ((kind = 'applied') = (operation_id IS NOT NULL)),
    CHECK ((kind = 'superseded') = (superseded_by IS NOT NULL))
);
CREATE INDEX proposal_events_by_project ON proposal_events (project_id, log_position);

-- §4.3: set on every ApplyProposal attempt whose stored proposal was found; existing rows stay null.
-- Adding a column does not touch rows, so the append-only trigger allows it.
ALTER TABLE operations ADD COLUMN proposal_id uuid NULL REFERENCES proposals (proposal_id);

-- Immutability (D026, D093).
CREATE TRIGGER proposals_append_only BEFORE UPDATE OR DELETE ON proposals
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER proposals_no_truncate BEFORE TRUNCATE ON proposals
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER proposal_events_append_only BEFORE UPDATE OR DELETE ON proposal_events
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER proposal_events_no_truncate BEFORE TRUNCATE ON proposal_events
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
