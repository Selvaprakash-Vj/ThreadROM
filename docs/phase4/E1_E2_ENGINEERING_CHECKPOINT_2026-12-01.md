# E1/E2 engineering infrastructure checkpoint — 2026-12-01

Status: `LIVE_CANDIDATE_WORKFLOW_VERIFIED_FORMAL_RELEASE_OPEN`.
This dated checkpoint supplements, not replaces, the 2026-11-30 research checkpoint.
Source parent: `723b535ed255044f4b1cdeb237302b94ca7edfa3`.

## Verified capabilities

- E1 canonical full-case gateway, exact identity lookup, geometry/mesh reuse preview and analytical preload initialization. Mesh reuse is not numerical mesh qualification. Historical learned calibration remains unavailable without trusted scope; analytical-only fallback is intentional.
- E2 read-only observation intake: 43 registered configurations reviewed, 14 quarantined cached observations, 22 adapter-required, 6 DA10 rejected at this intake stage, 1 incomplete nested identity deferred. These are intake dispositions, not a replacement of historical atlas applicability decisions.
- Transactional private observation registry: 14 unique observations, exact replay, no duplicate observations. Batch `04b927c1e84a7d2c3a699b4b9b7861f7a34c889c0461c4a1730077be04e46913`.
- Resumable completion: W06 has four unregistered identities and matching certificate bytes; returns `PENDING_GOVERNED_ATLAS_ADMISSION` without registry access. W03–W05 historical inventory remains partial. No admission or numerical qualification inferred from matching bytes.
- Versioned candidate population: 14 observations, 10 geometry groups; DA08 deferred on all rows, partitions unassigned; `bee0832c977798e568eb851f7281ecb9d9a450592e575cf5704987d87c816c18`.
- Synthetic numerical learning: 16 to 24 training rows, 8 to 12 geometry groups; fixed 8-row evaluation across 4 groups. MAE 3.781276330009584e-08 to 1.645538842045543e-08 mm, unchanged 8/8 coverage. Improvement reflects both population expansion and ridge selection, not real-FEM accuracy.
- Synthetic model lifecycle: two persisted models; revision 0 parent, revision 1 candidate, revision 2 restored parent; reopen and stale-pointer rejection verified. No production model pointer changed.
- Unified candidate workflow: live reconcile reused 14 observations and the existing population; W06 completion correctly deferred four cases; registry, atlas and frozen M5L/M7 artifacts byte-identical across the verification.

## Source and verification boundary

The adjacent source manifest lists 30 exact source files (10 modules, 11 tests, 9 diagnostics). It excludes the superseded `scripts/threadrom_e1_preparation_preview.py` without deleting it. Use `scripts/threadrom_e1_preparation_preview_v1_1.py` instead. No historical scripts are replaced. No private databases, row-bearing manifests, policy, FEM results, protected membership or raw evidence are added by this checkpoint.

Owner-reported Windows regression: unified E2 suite 168 passed, 1 skipped; earlier E1/E2 suite 159 passed, 2 skipped. The consolidation command runs a combined suite before staging. Symlink privilege skips are expected but must not be interpreted as passed tests. Existing live observations and model results are preserved, not re-executed by consolidation.

## Remaining engineering work

1. E1 factory handoff and actual automatic post-FEM invocation, using producer-issued authority pins and serialized admission. The unified candidate workflow is not yet a factory-integrated transaction.
2. Q0 independent encrypted backup and recovery verification; Q1 independent review; DA08 numerical qualification and formal training/partition authority. Formal minima and sealed holdout boundaries remain unchanged.
3. Versioned atlas expansion and historical evidence adapters; recover W06 without changing the frozen 43-case snapshot. Do not automatically open unregistered or protected evidence.
4. A predeclared prospective real-data learning and evaluation cycle, then governed model registry/promotion and rollback. Synthetic successes do not authorize actual training or promotion.
5. Domain/response expansion, visualization and handover. Preserve bounded applicability and abstention policies.

Engineering estimate (not a release metric): scoped Phase 4 Research ROM v1.0 100%; original formal Phase 4 OPEN. Q0 25%, E1 50%, E2 70%, E3 0%, visualization/UI 0%.
