# D147 — VS-04 checks use allowable stress design

**Status:** Confirmed  
**Date:** 2026-12-09  
**Scope:** The design format of VS-04's member checks. Proposal 1 of [ANL-001](../../implementation/tasks/ANL-001.md) (§19), within [D130](D130-vs04-design-standards.md), which left "strength design (LRFD) or allowable stress design (ASD)" to the task file. Approved as recommended.

## Decision

- **Loads:** ASCE 7-22 §2.4.1's allowable stress design combinations, gravity only: D; D + L; D + (Lr or 0.7S); D + 0.75L + 0.75(Lr or 0.7S). The 0.7 converts ASCE 7-22's strength-level snow loads to ASD.
- **Capacities:** NDS 2024's ASD adjusted design values, with the load duration factor CD (Table 2.3.2) of the shortest-duration load in each combination: 0.9 dead, 1.0 occupancy live, 1.15 snow, 1.25 roof live. No KF, φ, or λ.
- **Named in every result:** the detailed view states "ASD" with the standards and editions (D134), and a later change of format is a new method version (D130).

## Rationale

- ASD is the format most residential timber engineers and builders read, so the detailed view an owner hands to an engineer is easy to check.
- One factor (CD) per check is shown, where LRFD shows three (KF, φ, λ).
- Both standards support ASD fully: NDS 2024 Table 2.3.2 and ASCE 7-22 §2.4.

## Alternatives considered

- **LRFD** (ASCE 7-22 §2.3 with NDS's KF, φ, and λ): the basis of the strength-level snow maps, and slightly more economical for snow-governed members, but less familiar for residential timber and more factors to show.
- **Both, with the engineer choosing:** doubles the method and the tests.

## What this does not decide

The snow factors, the rafters' thrust, deflection limits, unbalanced snow, and ANL-001's other proposals 2–9.
