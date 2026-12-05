# Volume IV companion — Researcher guide

Revision 0.3 · 5 December 2026. Adapted from D5 and updated against the demonstrated private RC1 workflow. The application is not publicly distributed. This is a methodology guide, not a solver authorization.

## 1. Define the research question

Identify the physical joint, relevant responses, load path, comparison criteria and support limitations. Check existing evidence before requesting more FEM. A DOE proposal is a candidate design, not an approved campaign. Retain known, duplicate, incompatible and reserved cases with their dispositions.

## 2. Review and prepare

The private RC1 DOE planner supports preview and saved proposals. Campaign lifecycle can reopen a proposal, select one to four passing rows and review/save physical definitions. This does not create mesh or solver decks. Separate preparation of two candidates was demonstrated using the private factory adapters; general browser-driven preparation/execution remains open. Any new execution must explicitly bind candidate receipts, resource budget, worker/thread/trial limits and original hard gates. Preserve incomplete and failed cases; serialize shared writes.

## 3. Select evidence and construct a dataset

Prefer complete accepted response histories with explicit case, geometry group, extractor and units. Review exclusions; calibration-only cases and incomplete reaction histories must not be silently treated as equivalent. The private RC1 dataset builder supports case and response selection, review and immutable save. A complete case contains 192 series of 20 checkpoints. The reference population has 24 cases in 19 groups, not 92,160 independent samples.

## 4. Fit and review a candidate

The demonstrated private fit requires the complete 192-response contract and at least five geometry groups. The private ROM & models workspace can fit an exploratory candidate with explicit authorization and preserve its artifacts and evaluation results. The 23-case challenger was demonstrated; it is not automatically a serving model. Compare candidates on fixed held-out geometry groups, with fold-local transforms, matching responses and explicit coverage. Do not claim improvement from medians computed over differing cohorts. Keep absolute errors, especially for near-zero targets, and report abstentions.

## 5. Query and interpret

Prefer exact matching historical evidence. For screened ROM, distinguish strict from exploratory local support, record the tolerance and minimum group count, and retain unsupported requests as abstentions. Historical error statistics are not guaranteed future errors. The model predicts scalar response histories rather than spatial FEM fields. The normalized path is not a physical time or proportional clamp-force axis.

## 6. Reproduce and validate

Record canonical inputs, mesh and solver versions, acceptance scope, response contract, dataset selection, group partitions, model settings and output units. Freeze prospective predictions and comparison criteria before inspecting new truth. Independent experiments and cross-solver comparisons remain separate from software regression and retrospective evaluation. See the [verification and validation status](../verification-validation/Volume_V_Verification_and_Validation.md).

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md)
