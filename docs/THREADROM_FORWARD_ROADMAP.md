# ThreadROM — Forward roadmap and release gates

**Baseline: 30 November 2026 | Research checkpoint M8 verified | Formal Phase 4 release open**

[Start here](THREADROM_CURRENT_STATUS.md) · [Master progress](THREADROM_MASTER_RESEARCH_PROGRESS_2026-11-30.md) · [Runbook](phase4/REPRODUCTION_AND_EVIDENCE_RUNBOOK.md)

## 1. Decision: freeze the research checkpoint, retain the formal gate

Use Research ROM v1.0 as the descriptive name of the completed scoped M0–M8 checkpoint. The frozen M5L research predictor is active; M7 remains an unpromoted challenger. The 100% research-checkpoint label must never be reported as completion of the original Phase 4 qualification plan. No production release tag, certified allowables or independent validation claims are authorized. Do not change the original DA08-v1 or DA01–DA12 contracts to make progress appear complete.

This roadmap proposes a qualification workstream (Q0–Q5), followed by an expansion integration workstream (E1–E3). These identifiers are planning labels, not new authoritative gates or previously approved phase definitions. Formal acceptance criteria and authorities must be taken from the frozen contracts or explicitly governed prospective amendments. Dates and effort remain unestimated until evidence and reviewer availability are known.

## 2. Priorities and decision dependencies

| Priority | Workstream | Immediate deliverable | Current state |
|---|---|---|---|
| P0 | Q0 — Evidence preservation | Independently restorable research/evidence inventory and backup | Partial: selected M8 ZIP exists |
| P1 | Q1 — Numerical method qualification | Independent DA08 review and exact certification decisions | Open; primary release blocker |
| P1 | Q2 — Dataset qualification | Verified DA01–DA12 case-level decisions and frozen partition feasibility | Open; depends on Q1 where applicable |
| P1 | Q3 — Prospective evaluation protocol | Locked model, support, accuracy/coverage and uncertainty plan | Open; plan in parallel, before protected access |
| P1 | Q4 — Formal fit and protected blind evaluation | Authorized immutable release and independent evaluation | Blocked by Q1–Q3 |
| P1 | Q5 — Release decision | Qualified model, applicability and rollback evidence | Blocked by Q4 |
| P2 | E1 — Expansion integration | Governed canonical resolution and evidence-first execution handoff | Planner only |
| P2 | E2 — Versioned dataset growth | Qualified new-data ingress and group-disjoint regression evaluation | Same-population challenger only |
| P3 | E3 — Generality | Deliberate size/material/configuration/target extensions | New contracts/evidence required |

```mermaid
flowchart TD
  A[Q0 Preserve and inventory evidence] --> B[Q1 Numerical qualification]
  A --> C[Q3 Freeze evaluation protocol]
  B --> D[Q2 Dataset admission and partition feasibility]
  D --> E[Q4 Authorized fit and protected evaluation]
  C --> E
  E --> F[Q5 Formal release decision]
  A --> G[E1 Governed expansion integration]
  G --> H[E2 Qualified dataset growth]
  B --> H
  H --> I[E3 Domain and target extension]
  I -. New version must requalify .-> C
```

## 3. Q0 — Preserve before further development

- Preserve the exact M8 archive, source commit, original raw FEM results, semantic extraction artifacts, geometry/mesh assets, authoritative policies and environment inventory. Keep protected materials segregated with access controls; no protected membership inspection. Use encrypted storage and an independent physical/remote backup, not merely a different folder on the same disk.
- Inventory the M4 investigation scripts, M5F source and any other untracked dependencies. Do not delete the original v1 M8 or temporary historical diagnostic evidence simply because they are not in Git. Inventory, review and archive as appropriate.
- Test a separate recovery copy: exact hashes, source dependencies, fixture suite, authorized live M5O demo and M8 audit replay if prerequisites are present. Do not mutate the original workspace or rerun solvers to compensate for missing files without review.
- Exit: restore report listing verified dependencies, unavailable items, hashes and recovery limitations; archive storage and access arrangements confirmed by owner.

## 4. Q1 — Numerical qualification (highest engineering priority)

Start with M4AA, the independent DA08-v2 method review packet, alongside M4Z and the frozen DA08-v1 protocol. Identify an independent qualified reviewer/issuer under the project's governance. Owner intent authorizes exploratory research, not independent approval.

The review must address realized production-force matching, interpolation validity, VV06 uncertainty, threshold justification, post hoc C04 selection, applicable mesh/cohort scope, fine-witness reaction-output omission and prospective validation requirements. S07 missing support reactions must not be invented or treated as zero; S08/S09 full-gate status cannot be assumed. Review and repair the solver output contract prospectively before launching further fine references. Check existing solver artifacts for recoverable information before scheduling anything.

Issue exact case/cohort decisions only under an approved method and authority. If a method is rejected or insufficient, document the reason and the minimal additional evidence needed; do not assert certification. S10/S13 review-ready evidence is not a signed certificate. No automatic transfer from C04 or P04.

Exit: accepted or rejected method decision, per-case/cohort certification scope and hash-bound records, with outstanding cases clearly enumerated. The numerical authority must be genuinely updated through the governed process, not merely a report.

## 5. Q2 — Formal dataset feasibility and admission

Reconcile each eligible observation with its exact case/run, physical inputs, extraction lineage, physics and numerical authority. Review the 14 calibration-only records using saved evidence first. Recover D-INT-010 preparation provenance if possible; otherwise retain an explicit deferment. Do not force all 35 into the population. Apply the full frozen DA01–DA12 suite and keep DA11 protection opaque. An inspection permission or a DA10 pass is not admission.

The frozen target requirement is at least 24 admissible training rows and six distinct protected blind rows, subject to all partition and diversity constraints. The 20 research fit rows are not admitted; the apparent four-row difference is not a sufficient DOE plan. Compute actual feasibility only after lawful case-level admission and protected partition accounting. If a real shortfall remains, prioritize high-information cases and reuse valid existing mesh/calibration assets. No fabricated response labels, no protected membership export.

Exit: independent/governed admission release with exact row lineage, dataset identity, counts and partition evidence; fail closed if minimums or other requirements are unmet.

## 6. Q3 — Freeze a prospective validation protocol

Before any blind evaluation, define which candidate/model version will be evaluated, training and preprocessing rules, group identities (including mesh/campaign leakage risk), supported domain and abstention policy, required coverage, error metrics and thresholds, and uncertainty calibration procedure. Use the existing frozen contract where it defines them; obtain approval for any additions or amendments. Separate accuracy requirements by engineering response and intended use. No numerical error threshold is inferred here from M7 or from DA08's FEM convergence thresholds.

Consider M7 alpha=0.1 a promising candidate; selection on reused CV cannot establish independent superiority. If choosing a hyperparameter, perform training-side selection under a locked strategy (e.g. nested grouped evaluation) without blind-label influence. Avoid model or support-policy tuning on protected outcomes. A calibrated interval must have a justified calibration population and coverage assessment; six blind rows alone may be insufficient for broad uncertainty claims.

Exit: signed or otherwise properly authorized immutable prospective protocol, candidate identity and analysis code, with any insufficient sample-power or uncertainty limitations explicit.

## 7. Q4/Q5 — Formal fit, blind evaluation and release

Only after Q1–Q3 allow it, implement the independent release ingress, fit on the admitted training population, freeze model and support policy, and perform protected evaluation via the governing authority. Report coverage and abstention, MAE, RMSE, group-balanced and relative errors, worst cases, and uncertainty performance using the approved criteria. Preserve the full result without exposing protected identities/labels. A failed evaluation means retain the prior safe state; any retuning requires a fresh approved protocol and suitable independent evidence.

Release only when all mandatory gates are met. Freeze code, environment, dataset, model, evaluation, limitations and authorization; verify installation, version selection, rollback and operational safety. The existing production gateway remains fail-closed until then. M7 promotion is a separate explicit decision; research checkpoint completion is not approval.

Exit: independently supported formal release decision with exact authority references, or documented rejection/deferment. No implied certification for out-of-domain inputs.

## 8. E1–E3 — Build the full adaptive engineering loop

### E1: Canonical case resolution and execution handoff

Connect M6 requests to the existing canonical product/geometry resolver, full governed FEM and mesh evidence search and warm-start knowledge. Distinguish invalid inputs, outside-ROM-domain requests, missing lineage, reviewable existing evidence and genuine new FEM needs. Rank new candidates by engineering relevance, coverage gap, predicted information value, expected solve cost and reusable assets. Start with a no-solver dry run on a new configuration. A live solve needs explicit scope authorization, correct deck/mesh/output contract, resource reservation, accepted manifests, monitoring and recovery. No direct planner-to-solver bypass.

Acceptance: deterministic case identities, ambiguity rejection, evidence reuse path, real gap resolution, valid execution handoff with authorization, and traceable outcomes. A single qualified prospective FEM case is more valuable than many ungoverned exploratory runs.

### E2: Versioned dataset growth and model lifecycle

Replace frozen 43/35/34/20 count assumptions with explicitly versioned contracts for new populations while keeping the historical replay executables unchanged. Add source-pinned qualified observation ingress, duplicate/group/partition checks, immutable dataset and model identities, train-fold-only preprocessing, matched regression review, and explicit promotion/rollback mechanics. Existing M7 records a rollback reference; actual promotion and rollback execution are not implemented. Demonstrate at least one authorized new-data cycle with a genuinely distinct evaluation population and compare accuracy, coverage, runtime and limitations against the previous version.

Acceptance: qualified new observation or governed rejection; reproducible candidate on a versioned population; no leakage; no silent activation; tested controlled rollback when promotion is authorized.

### E3: Domain and response expansion

Prioritize observed engineering demand rather than generating every possible combination. Extend one axis at a time: thread sizes, member/fastener materials, geometry ranges, friction and nonzero external axial load, then other joint configurations. Define target-specific semantics, extraction and validation for any added stress, clamp force or stiffness outputs. Fatigue, failure and transient loading need their own physical assumptions and qualification. Do not present architecture flexibility as existing domain coverage.

Acceptance: explicit target/domain contract revision, adequate new FEM evidence, approved applicability and evaluation, versioned artifacts, updated documentation. Unsupported inputs continue to abstain.

## 9. Immediate next action — avoid paperwork loops

1. Complete Q0 secure backup and dependency inventory in parallel with arranging Q1 independent review.
2. Use the existing M4AA packet; do not create another readiness dossier. Obtain a real method/scope decision. If independent review is unavailable, state the blocker and keep formal release open.
3. In parallel, prepare the E1 dry-run integration and Q3 prospective protocol without accessing protected labels. Do not start a long new solve until a specific evidence gap and approved scope justify it.
4. Return to Q2 feasibility using actual qualification decisions, not assumed counts. Plan any additional DOE from the verified shortfall.

For every subsequent milestone record the hypothesis, changed code, exact evidence, numerical/coverage results, failed checks, remaining blockers, updated applicability and Git commit. Update the mutable navigation page and roadmap; never rewrite immutable historical authority records. Milestones are finished by evidence, not by an arbitrary percentage.
