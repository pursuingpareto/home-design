-- SITE-001 §5 (D131): the private site, one row per project, outside the snapshot and the audit trail.
-- Unlike the price book it is replaceable and deletable: no append-only triggers, no history, no tombstone.
-- `lookup` holds the stored results ({snow, elevation}) without coordinates (§8.1).

CREATE TABLE sites (
    project_id  uuid PRIMARY KEY REFERENCES projects (project_id),
    latitude    double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude   double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    set_by      uuid NOT NULL,
    set_at      timestamptz NOT NULL,
    lookup      jsonb NOT NULL CHECK (jsonb_typeof(lookup) = 'object')
);
