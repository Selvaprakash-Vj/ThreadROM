# Phase 4 — Research checkpoint and remaining qualification

**30 November 2026 | Research checkpoint only — formal release remains OPEN.**

[Previous M5O overview](README.md) · [Phase 3 status](../phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md) · [Current status index](../THREADROM_CURRENT_STATUS.md)

## Achievements

M6 executed seven evidence-first routing demonstrations using 35 applicable configurations (20 stronger-evidence, 14 calibration-only, one unresolved). M7 fitted a separate alpha=0.1 candidate against the unchanged 20-row / 16-geometry-group population. M5L alpha=1.0 remains the active research model. M8 verifies the pinned records and renews the 35 source-inspection clearances; it does not refit or approve release.

## Paired grouped benchmark (ratio 1.20)

| Metric | M5L | M7 challenger |
|---|---:|---:|
| MAE (µm) | 0.24555 | 0.05188 |
| RMSE (µm) | 0.27392 | 0.06793 |
| Median relative error (%) | 5.291 | 0.957 |
| Maximum relative error (%) | 14.043 | 3.702 |
| Coverage | 16/20 | 16/20 |

Matched on 14 geometry groups; reused leave-one-geometry-group-out benchmark, NOT independent blind validation. The candidate was not promoted. No calibrated prediction interval.

## Release blockers

- **DA08:** Independent numerical method approval and case/cohort certification outstanding; C04 exploratory 9/9 support is not certification; fine witness equilibrium remains unproven.
- **FORMAL_ADMISSION:** No formal DA01-DA12 release; original minimum 24 training and 6 protected blind rows remains unchanged.
- **BLIND_EVALUATION:** Protected blind evaluation and calibrated error/uncertainty criteria not established.
- **EXPANSION:** M6 routes requests only; full governed case resolution, FEM execution, qualified new-data ingestion and retraining integration are not complete.
- **PROVENANCE:** One applicable historical case D-INT-010 lacks a uniquely pinned preparation reference; 14 other observations are calibration-only.
- **ARCHIVE:** Selected archive is not a full FEM backup. Raw solver outputs, protected policy, and historical M4/M5F executable inventory are outside this archive.
- **PROMOTION:** M7 candidate not promoted; M5L active research model remains unchanged; no production use.

## Reproduction and preservation

M6/M7 scripts reside under `scripts/`. Run their `--self-test` fixtures without FEM data. The live M5O, M6 and M7 workflows require the original pinned local evidence and source tree. M8 creates a selected private evidence archive with an internal SHA256 manifest; it excludes protected policy and raw FEM files. Do not publish it. Store the archive on encrypted, access-controlled storage and separately preserve the original FEM outputs and missing historical scripts. ZIP itself is not encrypted. The aggregate M8 audit and this document may be reviewed for source/documentation staging; the private archive is not a Git artifact.

Engineering research checkpoint reached; formal Phase 4 release and complete adaptive execution remain open. No automatic promotion, no certification assertion and no protected blind evaluation.
