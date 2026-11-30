# ThreadROM — Start here

**Checkpoint: 30 November 2026 | Research development, not a certified product release**

ThreadROM is a physics-governed FEM-to-ROM research system for bolted joints. The long-term objective is a reusable engineering workflow, not an unrestricted predictor. Phase 3 builds the governed simulation factory and evidence base; Phase 4 learns and queries a reduced-order model from that evidence.

## Read in this order

| Question | Document |
|---|---|
| What was built in Phase 3? | [Phase 3 master status and roadmap (historical snapshot)](THREADROM_PHASE3_MASTER_STATUS_AND_PHASE4_ROADMAP.md) |
| Where are the engineering authorities? | [Engineering documentation index](THREADROM_ENGINEERING_DOCUMENTATION_INDEX.md) |
| What changed after the historical snapshot? | [Phase 3 status update, 30 Nov](phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md) |
| What is the Phase 3/4 evidence boundary? | [Boundary and handoff](phase3_rom_dataset_admission/PHASE3_EVIDENCE_BOUNDARY_AND_PHASE4_HANDOFF_v1.md) |
| How does the current research ROM work? | [Phase 4 overview, results and runbook](phase4/README.md) |

## Current system at a glance

```mermaid
flowchart TD
  A[Engineering configuration] --> B[Governed adaptive FEM factory]
  B --> C[Accepted FEM atlas and provenance]
  C --> D[Input and response recovery]
  D --> E[Evidence-stratified research population]
  E --> F[Physics-informed ROM]
  F --> G[Strict or opt-in local research inference]
  G --> H[Prediction or abstention]
  H -. Future governed expansion .-> B
```

43 atlas configurations; 35 DA10-applicable; 34 response observations recovered; 20 stronger-evidence observations used for exploratory fitting; 14 calibration-only observations excluded from fitting. The model was validated using leave-one-geometry-group-out cross-validation (16 groups), not independent blind validation. The operational research query interface is M5O. The formal release gate remains fail-closed.

**Research-development estimate: approximately 92%.** This is a subjective milestone estimate, not the percentage of certification gates passed. DA08 numerical certification, formal dataset admission, protected blind evaluation, and the controlled expansion loop remain outstanding.

Historical documents remain unchanged. Current source contracts, immutable JSON records and their independently established hashes take precedence over this narrative. Git history is not a substitute for certification. Do not copy raw solver outputs or sealed validation material into a public repository.
