# Shared test vectors

Language-neutral test data used by every implementation. Unit tests for each language live with that code (for example, `backend/tests/`).

## `vectors/jcs/` — RFC 8785 canonical JSON (D029)

- `inputs/*.json` — raw JSON documents. Files are kept byte-exact so that literal spellings (`1.0`, `-0`, `4.50`, `\u` escapes) are preserved.
- `vectors.json` — expected canonical bytes and `sha256:` fingerprints for each input, RFC 8785 Appendix B number samples, the canonical fingerprint of Reference House 001 (`entities` sorted by `id`, D030), and the canonical `vs01-post-beam-1` inventory for its parameters, computed by an independent ECMAScript implementation of the rule (TIMBER-001), D041 UUIDv5 ID-minting cases computed by an independent ECMAScript UUIDv5 (MODEL-003), and the `plan2d` fingerprint and full `mesh3d` payload for Reference House 001 from an independent ECMAScript implementation of the views (GEOM-001; version 2 payloads with every role and the connection markers, ART-002), and the `timber_schedule` fingerprint, aggregates, and connection aggregates (EST-001, ART-002).
- `generate.mjs` — regenerates `vectors.json` using an ECMAScript engine, the reference that RFC 8785 is defined against. Do not edit `vectors.json` by hand.

```bash
node tests/vectors/jcs/generate.mjs   # from the repository root; Node is needed only to regenerate
```

A change to the Reference House 001 fingerprint means the fixture or the canonicalization changed, and requires a decision.

## `vectors/scenarios/` — the golden scenario record (TEST-001 §6)

- `reference-house-001.json` — fingerprints per revision, and each step's status, error code, and `impacted_artifacts`, for the Reference House 001 scenario in `backend/tests/integration/scenario.py`: every command over HTTP, rejections, a retry, a conflict, undo, and a replay. Since TEST-002 §6 it includes a joist spacing that keeps the joist count (plan and mesh only), eave braces off, `joist-beam` to Joist hanger (an unpriced line, no total), and a rejection of each new command. Since TEST-003 §6 it also sends the four wall commands (a window added under a brace, a `SetWallAssembly` rejected because its framing would cross the brace, the window centered, the switch to stud infill, a fit rejection of `SetOpening` and of `AddOpening`, a fixture window removed, and a stale `RemoveOpening`), and the undo restores revision 2's openings. Since TEST-004 §6 its app runs the scripted engine, and after step 7m it creates proposals of every outcome (a one-step routine proposal committed without a token, 428, then rejected; two `no_change` answers; an `invalid` one after three attempts; a follow-up proposal after one repair; a partial one), applies "Use 10x10 posts" (two steps with a step reference) as revision 16, finds the open ones stale, and undoes the applied one; proposal entries carry `proposal_id`, `outcome`, `proposal_status`, `thread_position`, `step_types`, `attempts`, and, for previews, `impacted_artifacts` and a `preview_fingerprint` (the preview body without its token). The replay reproduces the `ApplyProposal` revision from a step source holding the records: 41 steps and 18 revisions.
- Regenerate with `uv run python tests/integration/golden.py` from `backend/`, and review the diff (D055). Do not edit it by hand.

## `evaluation/runs/` — the VS-03 evaluation runs (TEST-004 §10, D124)

- `<date>-<model>.json` — one results file per run of the evaluation set against the configured provider, written by `backend/tests/evaluation/run.py`: the provider, model, engine version, context format, date, and commit; per request and repetition the outcome, steps, `unsupported` or reason, attempts, pass or fail with the reason, claim hits, latency, and the provider calls' tokens; and a summary. No key, no account identifiers. Reported, not gated (D098); each run is summarized in [vs-03-traceability.md](../docs/implementation/acceptance-tests/vs-03-traceability.md#evaluation-runs).
