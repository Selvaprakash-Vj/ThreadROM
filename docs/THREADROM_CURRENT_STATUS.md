# ThreadROM — Start here

**Status date: 30 November 2026 | Research checkpoint complete | Formal release open**

ThreadROM is a physics-governed FEM-to-ROM research system for parametric bolted joints. Its long-term goal is reusable engineering intelligence: governed simulation, reusable evidence, fast predictions and controlled improvement. The current research milestone is complete and verified on Windows; it is not a certified engineering product.

## Read in this order

| Question | Document |
|---|---|
| What have we achieved, and what is verified? | [Master research progress](THREADROM_MASTER_RESEARCH_PROGRESS_2026-11-30.md) |
| What do we do next? | [Forward roadmap and release gates](THREADROM_FORWARD_ROADMAP.md) |
| How do I reproduce, query and preserve the system? | [Research runbook](phase4/REPRODUCTION_AND_EVIDENCE_RUNBOOK.md) |
| How was Phase 3 built? | [Phase 3 master status and roadmap (historical)](THREADROM_PHASE3_MASTER_STATUS_AND_PHASE4_ROADMAP.md) |
| Where are the engineering authorities? | [Engineering documentation index](THREADROM_ENGINEERING_DOCUMENTATION_INDEX.md) |
| What changed in Phase 3 after the original snapshot? | [Phase 3 evidence update](phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md) |
| What is the Phase 3/4 evidence boundary? | [Boundary and handoff](phase3_rom_dataset_admission/PHASE3_EVIDENCE_BOUNDARY_AND_PHASE4_HANDOFF_v1.md) |
| How was the original research model built? | [M5O checkpoint overview (historical)](phase4/README.md) |
| What did the final M8 audit verify? | [Frozen M8 checkpoint](phase4/PHASE4_RESEARCH_CHECKPOINT_2026-11-30.md) |

## Current engineering snapshot

- 43 accepted atlas configurations; 35 DA10-applicable, 8 rejected; 34 recovered responses, of which 20 stronger-evidence observations are used in exploratory fitting and 14 calibration-only observations are diagnostic only. One applicable target is unresolved.
- Active M5L model: physics-informed ridge, alpha 1.0; 20 observations, 16 geometry groups. M5O exposes strict-first and opt-in local inference (ratio 1.20).
- M7 challenger: alpha 0.1, not promoted. At ratio 1.20, on the same 16 covered observations / 14 geometry groups, MAE 0.05188 µm and median relative error 0.957%, versus active-model 0.24555 µm and 5.291%. Reused grouped benchmark, not independent validation.
- M6: seven live evidence-routing demonstrations. M7: deterministic same-population challenger workflow. M8: verified 34-entry selected private archive, 35 fresh source clearances and frozen model identities. Final selected regression suite: 268 tests and 28 subtests passed.
- Source and documentation checkpoint pushed to `main`: `f2670a7352d32232a11f2ab6c807d9d8cc499ada` (verified local/remote on 30 November 2026). Local model evidence and raw FEM are intentionally not fully committed.

## Completion definition

**100% of the current, scoped research-development checkpoint (M0–M8).** This is a milestone convention, not a quantitative measure of the original Phase 4 plan. The original formal Phase 4 release remains open: DA08 numerical method and case/cohort qualification, DA01–DA12 admission, protected blind validation, calibrated prediction uncertainty, candidate promotion and end-to-end governed expansion are not complete. There is no production deployment authority.

## Operating principle

Reuse before rerun; resolve provenance before declaring data missing; freeze acceptance criteria before validation; keep protected data opaque; separate a plausible prediction from a qualified one. Historical documents and machine-readable authorities remain intact. This navigation page may evolve; the original frozen checkpoint is never overwritten. Source contracts, immutable records and verified hashes outrank narrative summaries.
