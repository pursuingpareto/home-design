# D096 — VS-03 what the AI sees, and what leaves the server

**Status:** Confirmed  
**Date:** 2026-12-06  
**Scope:** Which project data the engine receives, and what is disclosed to the user. Chosen as the recommendation of the [VS-03 scope proposal](../../implementation/acceptance-tests/vs-03.md) §12 (proposal 6), within [D091](D091-vs03-slice-boundary.md)–[D095](D095-vs03-ai-engine.md).

## Decision

- **Authored records and a summary, not the whole snapshot.** The engine receives the project's authored records (48 on Reference House 001 v3, 35,901 bytes canonical, against 271,715 bytes for the whole snapshot) and a generated summary:
  - counts per record kind;
  - each wall's key, story, and elevation side, as the assembly schedule reports them (ART-003);
  - each opening's wall, kind, size, and offset;
  - the supported ranges that bound command arguments (D032, D034, D077).

  Members, connections, and wall framing are summarized by count, not listed: they are generated, and no command edits one directly.
- **The command catalog:** the 12 proposable commands ([D092](D092-vs03-applying-a-proposal.md)) with their schemas and short descriptions, and the D054 connection catalog for `SetConnectionType`.
- **Sent because they are the request:** the request text and the thread's earlier requests, explanations, and steps ([D093](D093-vs03-proposal-records.md)).
- **Never sent:** the price book, other projects, actor identities, tokens, and audit rows.
- **Disclosed to the user:** the proposal panel says that the request and the project's design data are sent to the named provider.

## Rationale

- The engine can name every wall, opening, section, and level a command can reference, and knows the ranges that bound arguments, so most requests can be expressed and fewer need repair.
- Generated records add size (about 7.6 times the bytes) but nothing a command can change.
- Sending the least data that serves the request narrows the privacy surface while open question 8 is unresolved; the disclosure tells the user what leaves the server.

## Alternatives considered

- **The whole canonical snapshot:** the engine sees every member, at about 7.6 times the bytes, with nothing more it can change.
- **Request only, no model data:** nothing leaves but the text, but the engine cannot name a wall, opening, or section, so most requests could not be expressed.
- **Artifacts too** (schedules, estimate): lets the engine answer "what does it cost", which is the assistant mode that [D091](D091-vs03-slice-boundary.md) leaves out of VS-03.

## What this does not decide

The summary's exact format and the catalog's wording (set in the design document, routine item 13), retention of request text by the provider (open question 8), and how prompt injection through user-written labels is tested (routine item 9 and the evaluation set, proposal 8).
