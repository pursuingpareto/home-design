# D157 — The property sequences keep 40 examples on every pull request

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** Whether the command and proposal property sequences are made cheaper by checking less. Proposal 7 of [TEST-006](../../implementation/tasks/TEST-006.md) (§8, §11). Approved as recommended (option (a)), with proposals 6 and 8 and routine items 1–5, by the product owner's choice in one reply.

## Decision

- **Both property sequences keep their 40 derandomized `ci` examples, their sequence lengths, and their outcome gates, on every code pull request.** They run on the memory store only, as they already do; `HYPOTHESIS_PROFILE=thorough` stays the way to run 500 by hand.
- They are made cheaper only in ways that check nothing less: their own CI job (item 1) and validating each distinct response once (item 4, about a third off the command sequences, measured).

## Rationale

- After items 1–4 the command sequences take about as long as the other backend jobs, so cutting their examples would take only a minute or two off CI.
- Fewer or shorter examples check less on every pull request, and the gates would need re-tuning (TEST-002 §7, TEST-003 §7.2).

## Alternatives considered

- **(b) Two shards of 20 examples per property, one gate over both jobs:** the same number of examples, different ones; the gates join outcomes across jobs. The option to take if CI must later go well under 10 minutes, with the other jobs split further.
- **(c) 20 examples per pull request, 40 or 500 in a scheduled run:** weaker per pull request; failures land after the merge.
- **(d) Shorter sequences:** weaker.
