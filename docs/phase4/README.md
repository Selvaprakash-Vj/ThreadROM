# Phase 4 — Physics-informed research ROM

**Checkpoint: 30 November 2026 | M5O verified on Windows | Research-only**

[Start here](../THREADROM_CURRENT_STATUS.md) · [Phase 3 evidence update](../phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md)

## 1. Objective and architecture

Predict the signed member shortening of a supported bolted-joint configuration using a small, physics-informed surrogate trained on existing FEM response observations. Keep the engineering feature contract, source lineage, training, inference, and formal release authority separate. Extend the architecture to additional sizes, materials, joint configurations and response targets only with suitable new evidence, schema versions and evaluation.

The frozen target is `member_shortening_v1`, in mm: mean axial displacement of head-bearing nodes minus mean axial displacement of nut-bearing nodes. Preserve the sign and unit. This is not a bolt stress or clamp-force model.

## 2. Dataset and governance

| Population | Count | Interpretation |
|---|---:|---|
| Accepted FEM atlas | 43 | Evidence inventory, not ROM admission |
| DA10 applicable | 35 | Physical domain replay |
| Bound responses | 34 | Quarantined research observations |
| Stronger evidence | 20 | Exploratory fitting population: 14 diversified cached, 5 C01 physics-replay, 1 historical pilot |
| Calibration-only | 14 | Excluded from fitting; auxiliary diagnostics only |
| Unresolved applicable | 1 | No uniquely pinned historical preparation reference |
| DA10 excluded | 8 | Outside the frozen domain |
| Formally admitted by M5O | 0 | Formal gate unchanged |

Source inspection is subject to case-bound opaque DA11 clearance. The original frozen requirement is at least 24 training rows plus six protected blind rows. No protected membership is exposed here, no blind evaluation has occurred, and no new training release authority has been issued. Do not treat clearance to inspect a source as admission to the formal dataset.

## 3. Model and validation

The model forms the annular area `A = pi/4 * (D_outer^2 - D_hole^2)` and load–geometry factor `q = F * (t_head + t_nut) / A`. A fixed-penalty ridge regression learns effective compliance, predicting `delta = q * C_eff`. Features include dimensionless geometry, thickness asymmetry, friction and categorical material/thread identity. Effective compliance is a fitted quantity, not a measured elastic modulus.

M5L trained on 20 real observations, grouped into 16 geometry groups. The group excludes load, friction and materials and uses thread designation and four geometry dimensions. Leave-one-geometry-group-out evaluation and train-fold-only preprocessing reduce leakage through repeated geometry. This is not independent validation.

| Model | MAE (µm) | RMSE (µm) | Median absolute relative error | Maximum absolute relative error |
|---|---:|---:|---:|---:|
| Mean baseline | 2.477 | 2.743 | 47.89% | 139.49% |
| Annular compliance | 2.420 | 2.491 | 33.13% | 118.98% |
| Physics-informed ridge | 0.266 | 0.292 | 5.29% | 21.94% |

All models cover the same 20 grouped validation observations. Ridge group-balanced MAE is 0.260 µm. Approximately 89% MAE reduction against the annular-compliance baseline is observed on this population. These are exploratory results, not error guarantees.

## 4. Inference and applicability

M5M strict inference accepts observed points or exact supported segments and abstains elsewhere. Its grouped held-out coverage was 0/20, despite 20/20 observed-input predictions. M5N evaluated three experimental local proximity ratios:

| Ratio | Coverage | Ridge MAE (µm) | Median relative error | Max relative error | Local range extrapolations |
|---|---:|---:|---:|---:|---:|
| 1.10 | 4/20 (20%) | 0.267 | 11.53% | 14.04% | 1 |
| 1.20 | 16/20 (80%) | 0.246 | 5.29% | 14.04% | 9 |
| 1.30 | 19/20 (95%) | 0.256 | 4.78% | 14.04% | 11 |

M5O retains the predeclared 1.20 ratio for opt-in local research; strict mode is evaluated first. Local proximity does not prove interpolation or certify accuracy. All modes preserve DA10 checks and explicit abstention. There is no calibrated prediction interval. Auxiliary diagnostic at ratio 1.20: 12 novel-geometry calibration-only rows covered, MAE 0.214 µm and median relative error 9.51%; two overlapping-geometry rows covered, MAE 0.211 µm and median relative error 10.34%. These auxiliary observations were not used for fitting, but their full physics is unverified.

The M5O live demonstration produced 5.577348 µm at an observed M8 aluminium configuration and 5.633122 µm at a 1% preload increase; strict mode abstained at the new input and local research mode responded. This demonstrates API execution and load scaling, not new FEM accuracy.

## 5. Implementation map and evidence trail

`src/threadrom/rom_core/` contains reusable feature, projection and regression primitives; `src/threadrom/rom_v1/` contains target-specific contracts and gateway. The M5G–M5O checkpoint scripts are frozen historical research executables, not a consolidated production library. M5O imports its exact M5N sibling, so keep them together. Original M5A–M5E sources and tests already reside in the local repository. M5F source and older M4 exploratory executables should be inventoried separately if still in Downloads; this checkpoint does not claim their source archive is complete.

| Milestone | Outcome | Record (under `docs/phase4/`) |
|---|---|---|
| M5A–D | Synthetic model/training core and formal training lock | `M5D_REAL_TRAINING_HANDOFF_LOCK_v1.json` |
| M5E | Quarantined input features | `M5E_REAL_DOE_INPUT_FEATURE_CATALOG_v1.json` |
| M5F | Input readiness profile | `M5F_DA11_CLEARED_ATLAS_INPUT_READINESS_PROFILE_v1_1.json` |
| M5G v1.1 | 43 input records, DA10 aggregate reconciled | `M5G_RECOVERED_PUBLIC_ATLAS_INPUT_SNAPSHOT_v1_1.json` |
| M5H v1.1 | 14 cached targets | `M5H_CACHED_FEM_TARGET_OBSERVATIONS_v1.json` |
| M5I | 19 targets | `M5I_REAL_FEM_TARGET_OBSERVATIONS_v1.json` |
| M5J | 33 targets | `M5J_MANIFEST_BOUND_TARGET_OBSERVATIONS_v1.json` |
| M5K | 34 targets | `M5K_CONSOLIDATED_TARGET_OBSERVATIONS_v1.json` |
| M5L | Frozen fit, grouped metrics | `M5L_EXPLORATORY_GROUPED_ROM_v1.json` |
| M5M | Strict inference | `M5M_BOUNDED_RESEARCH_INFERENCE_v1.json` |
| M5N | Local support experiment | `M5N_LOCAL_SUPPORT_RESEARCH_EXPERIMENT_v1.json` |
| M5O | Custom and batch research queries | `scripts/threadrom_phase4_m5o_research_query_interface_v1.py` (no separate output file) |

Source byte pins for the nine bundled executables: [CHECKPOINT_SOURCE_SHA256.json](CHECKPOINT_SOURCE_SHA256.json). Git line-ending conversion may invalidate byte pins; use a byte-preserving checkout (for example `git clone --config core.autocrlf=false ...` if repository attributes permit) and verify the pins before live execution.

## 6. Runbook (Windows PowerShell)

From the repository root, with the established virtual environment and local source/evidence tree:

```powershell
$python = '.\.venv\Scripts\python.exe'
$script = '.\scripts\threadrom_phase4_m5o_research_query_interface_v1.py'
& $python -B -u $script --self-test
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --local-research --demo
```

To export a valid example query and edit it (PowerShell 5 UTF-8 output uses a BOM, which this reader accepts):

```powershell
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --example | Set-Content -Encoding UTF8 "$HOME\Downloads\threadrom_query.json"
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --query "$HOME\Downloads\threadrom_query.json"
```

Add `--local-research` only when intentionally requesting experimental local predictions. Query mode supports up to 100 configurations; keep the 15 fields and canonical units exact. Results expose support, abstention reason, target and unit, no prediction interval, and `production_use_authorized: false`. Never use these results as certified design allowables.

The fixture suite runs without live FEM or protected data. The live demo requires the original pinned atlas, inputs, source certificates, and artifacts. A Git checkout without local evidence does not reproduce live inference. Preserve the required immutable evidence separately, with hashes. Never change hashes simply to make a run pass.

## 7. Remaining work and release criteria

1. Controlled adaptive expansion: rank unsupported candidate designs using coverage and engineering value; check reusable evidence; request governed FEM only where necessary. No automatic solver launch or admission.
2. Versioned candidate release: immutable dataset/model/schema identity; group-disjoint evaluation, coverage and error regression against prior model; retain rollback.
3. Independent numerical method qualification, case/cohort DA08 authority and full DA01–DA12 admission, including minimum sample population.
4. Protected blind evaluation and documented applicability/error/uncertainty criteria. No deployment until release authority is satisfied.
5. Resolve the last missing preparation lineage if needed; qualification of the calibration-only population is separate from target recovery.

Research-development estimate is ~92% at this checkpoint. Formal certification and release remain open; the numerical percentage is not a claim that only 8% of qualification effort remains.
