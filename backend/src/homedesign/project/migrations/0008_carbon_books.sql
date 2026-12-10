-- ENV-001 §8 (D167): the owner's carbon factors, versioned and append-only per project, kept like the price book
-- (0003) and apart from it, so a new carbon factor stales only `embodied_carbon` and a new price only the estimate.

CREATE TABLE carbon_books (
    project_id      uuid NOT NULL REFERENCES projects (project_id),
    version         integer NOT NULL CHECK (version >= 1),
    carbon_book_id  uuid NOT NULL,
    book            jsonb NOT NULL,
    set_by          uuid NOT NULL,
    set_at          timestamptz NOT NULL,
    PRIMARY KEY (project_id, version)
);

CREATE TRIGGER carbon_books_append_only BEFORE UPDATE OR DELETE ON carbon_books
    FOR EACH ROW EXECUTE FUNCTION homedesign_reject_mutation();
CREATE TRIGGER carbon_books_no_truncate BEFORE TRUNCATE ON carbon_books
    FOR EACH STATEMENT EXECUTE FUNCTION homedesign_reject_mutation();
