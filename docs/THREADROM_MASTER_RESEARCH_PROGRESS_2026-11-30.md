# ThreadROM — Master research progress

**30 November 2026 · Research ROM v1.0 (descriptive checkpoint name, not a formal release tag)**

[Start here](THREADROM_CURRENT_STATUS.md) · [Roadmap](THREADROM_FORWARD_ROADMAP.md) · [Runbook](phase4/REPRODUCTION_AND_EVIDENCE_RUNBOOK.md)

## 1. Research objective and scope

ThreadROM develops a repeatable, physics-governed workflow for nonlinear bolted-joint analysis. It aims to turn expensive FEM calculations into reusable engineering knowledge and fast reduced-order predictions, with explicit domain restrictions, uncertainty assessment, abstention and evidence-driven improvement. The present implemented response is signed member shortening, not a general stress, fatigue, failure or clamp-load model. Universality is an architectural objective: new thread sizes, materials, joint configurations and outputs require explicit schema, physical evidence and qualification extensions.

The scoped research checkpoint is complete; the original formal Phase 4 release is not. Completion of software experiments does not confer numerical certification, dataset admission or production-use authority.

## 2. System architecture and maturity

```mermaid
flowchart TD
  A[Engineering configuration] --> B[Geometry, mesh and calibration planning]
  B --> C[Adaptive nonlinear CalculiX FEM factory]
  C --> D[Physics checks and governed evidence]
  D --> E[FEM and geometry mesh atlases]
  E --> F[Case-bound source inspection and input/response recovery]
  F --> G[Evidence-stratified research population]
  G --> H[Physics-informed grouped ROM fitting]
  H --> I[M5O strict-first research inference]
  I --> J[Prediction or abstention]
  J --> K[M6 expansion planner]
  K -. Pending execution and admission integration .-> B
  G --> L[M7 challenger comparison]
  L -. Pending qualification and promotion .-> I
  D -. DA08 and full DA01-DA12 release required .-> M[Formal dataset and protected blind validation]
```

| Component | State at checkpoint |
|---|---|
| Parametric geometry, mesh reuse, nonlinear solver and calibration factory | Established Phase 3 capability |
| FEM atlas, mesh atlas, calibration knowledge | Established evidence base |
| Input recovery and quarantined response recovery | Verified on frozen atlas |
| Reusable ROM feature/contract primitives | Implemented and tested |
| Real physics-informed research fit and grouped evaluation | Verified |
| Strict/local research query interface | Verified; M5L remains active |
| Evidence-first expansion planner | Verified routing; not a solver executor |
| Model lifecycle | Same-population candidate fit, paired comparison, version identity and rollback reference |
| Complete new-data admission, retraining and automatic promotion loop | Not integrated |
| Formal release gateway | Fail-closed; no independent release issuer |

## 3. Phase 3 — FEM knowledge factory

Phase 3 established governed diversified DOE waves W01–W06, geometry and mesh reuse, warm-start calibration knowledge, nonlinear solver orchestration, semantic result extraction, physics acceptance and evidence lineage. The accepted FEM atlas contains 43 cases. The frozen DA10 domain admits 35 to applicability consideration and rejects eight; applicability is not dataset admission.

DA08 fine-reference execution reconciliation reported 19/19 verified executions and artifact integrity. That is an execution result, not a numerical accuracy certificate. The frozen DA08-v1 protocol and numerical authority remain in force. Current authority is limited; do not infer cohort-wide certification from completed simulations.

### C04 numerical recovery investigation

The original fixed absolute force comparison grid was not uniformly compatible with the original realized production-force endpoints. Exploratory S07/S08/S09 fine-reference recovery used comparison at the original realized final production clamp force with bracketed fine history interpolation, without extrapolation. Reported point relative differences:

| Sentinel | Member shortening | Bolt free-span axial stress | Thread normal force |
|---|---:|---:|---:|
| S07 | 1.00864% | 0.39823% | 0.86471% |
| S08 | 0.32404% | 0.38362% | 0.44321% |
| S09 | 0.93764% | 0.39494% | 0.73350% |

All nine exploratory comparisons supported the proposed 2% shortening / 3% stress and force thresholds including their reported conservative VV06 bounds. The proposal is post hoc and not independently approved. It does not replace DA08-v1, issue certificates or authorize cohort transfer. S07 fine-witness external support equilibrium remains unproven because three reaction-set observations were missing; missing is not zero. Full 13-gate replay for S08/S09 was not established. The review packet M4AA remains ready for independent review, not approved. Review the method, uncertainty policy, output contract and prospective qualification scope before deciding whether any new solve is justified.

Phase 3 references: [historical master](THREADROM_PHASE3_MASTER_STATUS_AND_PHASE4_ROADMAP.md), [engineering index](THREADROM_ENGINEERING_DOCUMENTATION_INDEX.md), [updated evidence boundary](phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md), [handoff](phase3_rom_dataset_admission/PHASE3_EVIDENCE_BOUNDARY_AND_PHASE4_HANDOFF_v1.md).

## 4. Phase 4 — Development chronology

| Milestone | Verified scope | Boundary |
|---|---|---|
| M0 | Fail-closed untrained gateway | No real prediction |
| M1A/M1B | Quarantined dataset boundary, evidence bridge and universal contracts | No admission |
| M2A–M2D | Universal features, projection, source lineage and physical input binding | Pinned input evidence |
| M3/M4 | DA08 readiness, review and C04 exploratory investigation | Formal qualification open |
| M5A–M5D | Synthetic training, grouped regression, model artifact and formal ingress lock | Synthetic only |
| M5E/M5F | Real input catalog and readiness profile | No target admission |
| M5G v1.1 | All 43 input records; 35/8 DA10 aggregate reconciled | Not case-level historical equivalence |
| M5H v1.1 | 14 cached FEM targets | Quarantined |
| M5I | 19 total targets after legacy replay | Quarantined |
| M5J | 33 total targets through manifest-bound extraction | Quarantined |
| M5K | 34 total targets, 14 calibration-only | One unresolved |
| M5L | 20 stronger-evidence observations, 16 geometry groups; real research fit | No formal training release |
| M5M | Frozen strict inference; 20/20 observed, 0/20 held-out coverage | Conservative research support |
| M5N | Local support experiment and auxiliary diagnostic evaluation | Not independent or certified |
| M5O | Custom/batch strict-first and local research interface | No production inference |
| M6 | Seven live evidence-first routes and baseline manifest | No automatic execution or admission |
| M7 | Deterministic alpha=0.1 challenger and matched regression review | Same data, not promoted |
| M8 v1.1 | Verified identities, selected private archive, research audit and documentation | Formal release open |

## 5. Data and qualification boundaries

| Evidence population | Count |
|---|---:|
| Accepted FEM atlas | 43 |
| DA10 applicable | 35 |
| DA10 rejected | 8 |
| Recovered applicable responses | 34 |
| Stronger evidence: diversified recorded gates | 14 |
| Stronger evidence: C01 13-gate replay | 5 |
| Stronger evidence: historical pilot | 1 |
| Calibration-only, excluded from fitting | 14 |
| Unresolved applicable target | 1 |
| Research fitting population | 20 |
| Geometry groups in research fitting population | 16 |

The remaining unresolved case is D-INT-010 (missing or ambiguous pinned preparation lineage). Recover original provenance without inventing hashes. Do not equate any recovered target with full physics or DA08 acceptance. Case-bound DA11 source-inspection clearance is distinct from release or blind-access authorization. The 14 calibration-only observations are auxiliary diagnostics; 12 have novel geometry relative to the fitting population, two overlap. The original release requires at least 24 formally admitted training rows and six protected blind rows under the frozen distinctness rules; the research 20 are not formally admitted. No protected membership is disclosed or used in this report.

## 6. Physics-informed method

Target `member_shortening_v1` (mm): mean axial displacement of head-bearing nodes minus mean axial displacement of nut-bearing nodes. Preserve the sign. With head/nut thicknesses h and n, outer diameter D, hole diameter d and target preload F:

- Annular area A = pi(D^2 - d^2)/4 (mm²).
- Load–geometry factor q = F(h+n)/A (N/mm).
- Train on effective compliance c = y/q (mm²/N); predict y_hat = q c_hat (mm).
- c_hat is a linear ridge model with intercept, standardized nonconstant numeric features and reference-level categorical indicators. The intercept is not penalized. Numeric features: log((h+n)/D), d/D, (h-n)/(h+n), and four friction coefficients. Categorical features: thread designation and four material identities (bolt, nut, head member and nut member).
- Train-fold-only centering, scaling and categorical vocabulary; unknown category levels abstain. Group key: thread and four geometry dimensions rounded to nine significant digits, excluding load, friction and materials. Leave-one-geometry-group-out evaluation reduces repeated-geometry leakage, but does not prove independence from mesh lineage or the broader campaign.

The effective compliance is a fitted quantity, not independently measured modulus. The active M5L penalty is alpha=1.0, challenger M7 alpha=0.1. The implemented model scope is zero external axial load. A fixed support policy is separate from the coefficient fit.

## 7. Numerical performance

### 7.1 Original M5L grouped evaluation (all 20 rows)

| Predictor | MAE (µm) | RMSE (µm) | Median abs. relative error | Maximum abs. relative error |
|---|---:|---:|---:|---:|
| Mean baseline | 2.47736 | 2.74322 | 47.888% | 139.488% |
| Annular compliance | 2.41971 | 2.49062 | 33.129% | 118.977% |
| Physics-informed ridge | 0.26595 | 0.29191 | 5.291% | 21.940% |

M5L reduced MAE by approximately 89.0% relative to the annular baseline on the same 20 observations. All three cover 20/20 in this original evaluation, before imposing M5M/M5N support policies.

### 7.2 Local support and coverage

| Support policy | Covered grouped rows | MAE (µm) | Median relative error | Max relative error | Local range extrapolations |
|---|---:|---:|---:|---:|---:|
| M5M strict | 0/20 | N/A | N/A | N/A | 0 |
| M5N ratio 1.10 | 4/20 | 0.26737 | 11.530% | 14.043% | 1 |
| M5N ratio 1.20 | 16/20 | 0.24555 | 5.291% | 14.043% | 9 |
| M5N ratio 1.30 | 19/20 | 0.25570 | 4.782% | 14.043% | 11 |

Primary research ratio stays 1.20. One same-category anchor must satisfy the maximum symmetric positive dimension/load ratio and the four absolute friction-difference constraints (0.02); axes within bounds do not prove multivariate interpolation. DA10 is mandatory; nonpositive/unsupported predictions abstain. Strict mode is attempted first. The broader ratio is experimental, not an approved change.

Auxiliary diagnostics on 14 calibration-only observations (not fitted): at 1.20, 12/12 novel-geometry rows, MAE 0.21415 µm, median 9.506%, maximum 12.150%; 2/2 overlapping rows, MAE 0.21108 µm, median 10.337%, maximum 11.390%. The labels lack verified full-physics acceptance; neither cohort is a formal blind set.

### 7.3 M7 challenger vs active model (matched ratio 1.20)

| Metric | M5L alpha=1.0 | M7 alpha=0.1 |
|---|---:|---:|
| MAE (µm) | 0.24555 | 0.05188 |
| RMSE (µm) | 0.27392 | 0.06793 |
| Group-balanced MAE (µm) | 0.23806 | 0.04712 |
| Median absolute relative error | 5.291% | 0.957% |
| Maximum absolute relative error | 14.043% | 3.702% |
| Coverage | 16/20 | 16/20 |
| Common geometry groups | 14 | 14 |

Approximately 78.9% lower MAE, no lost coverage, on the reused benchmark. The regression review found no observed regression. This is not a global 1% accuracy claim, uncertainty bound, new-data demonstration or promotion approval. M5L remains the active research model; M7 is a distinct immutable candidate. No calibrated prediction interval exists. The DA08 numerical differences in Section 3 and ROM errors in Section 7 are different quantities and cannot be substituted for each other.

## 8. Adaptive planning and lifecycle

M6 examines the cleared 35-case catalog, with 20 stronger, 14 calibration-only and one unresolved response. Seven live demonstrations routed to stronger evidence reuse, saved physics review, target provenance recovery, return research prediction, governed case/evidence search, domain extension and new target contract. Exact equality of physical input fields is not necessarily a certified canonical case identity. No-match in the catalog is not proof of no reusable evidence in the complete engineering atlas. M6 does not launch a solve. M7 fits a separate candidate, checks evaluation identity/truth, coverage loss and error regressions, preserves its parent and records a rollback reference. It does not ingest newly qualified rows, switch the active pointer or execute rollback. The future loop must connect the planner to canonical product resolution, full evidence and mesh search, authorized FEM, qualification and versioned data ingestion.

## 9. Verification and preservation

- Final selected regression suite: 268 tests passed, 28 subtests passed (M8 Windows run); M5G–M8 also have milestone-specific fixture and live execution logs. This is not a claim that the entire repository test suite or all physical domains were exhaustively tested.
- M8 status: `RESEARCH_CHECKPOINT_VERIFIED_FORMAL_RELEASE_OPEN`. Thirty-five fresh DA11 source clearances; 34 selected archive entries verified, exact bytes and ZIP replay. No solver, refit, formal admission, blind evaluation or promotion.
- Git: `d573568` historical documentation; `b2de4b7` Phase 3 execution tooling/handoff; `38636bb` Phase 4 research ROM/inference; `f2670a7` M6–M8 research checkpoint. The last source checkpoint local/remote full SHA is `f2670a7352d32232a11f2ab6c807d9d8cc499ada`.
- Source commits deliberately exclude private local evidence JSON and raw solver outputs. The selected archive is not encrypted, not a full FEM recovery backup, and omits protected policy and some historical sources. A fresh Git checkout alone cannot run live research inference.

For exact artifact identities and safe execution see the [runbook](phase4/REPRODUCTION_AND_EVIDENCE_RUNBOOK.md); see the [forward roadmap](THREADROM_FORWARD_ROADMAP.md) for action priorities and gate acceptance. The authoritative M8 summary is [frozen here](phase4/PHASE4_RESEARCH_CHECKPOINT_2026-11-30.md).
