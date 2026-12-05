# Volume III companion — API and data contracts

Revision 0.3 · 5 December 2026. This is a descriptive interface map from the D3 review and private P5EF application source, not a public API contract or authorization to invoke private services.

## Canonical and evidence contracts

The reviewed canonical representation has `schema_version`, `fastener`, `members`, `interfaces`, `loading` and `analysis`. The strict parser rejects duplicate or unknown fields, invalid types and nonfinite numbers. Resolution and target-specific preflight remain separate. Use named units (mm, N and MPa as appropriate); analysis mode and fidelity labels participate in input identity and do not imply qualification. A canonical hash identifies a representation, not every physically equivalent setup.

| Record | Required relationship |
|---|---|
| Prepared candidate | Canonical input, geometry/mesh recipe, deck and preparation identity |
| Execution attempt | Candidate, solver configuration, calibration trial and retained logs |
| Accepted history | Case/attempt, original acceptance scope, synchronized checkpoints, extractor and units |
| Dataset | Immutable selected cases, response contract, geometry groups and exclusions |
| Model | Dataset, feature and evaluation contracts, runtime, fitted parameters and version |
| Prediction | Case, model, response key, applicability, historical error screen or abstention |

The 192-response contract consists of region, quantity and statistic, with a 20-checkpoint normalized solver-path grid. Keep contact force records and deformation gauges distinct from nodal statistics. No hidden unit coercion or response-key substitution.

## Private application interface inventory

The following routes are present in the separately maintained P5EF source. This inventory does not make the application available in the repository. No endpoint payload, session credential or owner authorization is distributed here.

| Purpose | Route family |
|---|---|
| Engineering page and research page | `/`, `/research` |
| Catalog and assessment | `/api/catalog`, `/api/assess` |
| Historical field and comparison | `/api/field`, `/api/compare` |
| Screened reference ROM | `/api/rom` |
| DOE planning | `/api/product/plan` |
| Dataset and candidate fitting | `/api/product/dataset`, `/api/product/fit`, `/api/product/models` |
| Proposal and physical review | `/api/product/proposals`, `/api/product/proposal`, `/api/product/preparation-review` |
| Existing lifecycle replay | `/api/product/lifecycle-refresh` |

Expected invalid requests and unauthorized requests must fail explicitly. The tested private application rejected wrong spatial identity, missing request authorization, invalid fit and missing preparation-review authorization. Missing historical error tolerance withheld the ROM prediction rather than returning an unscreened numerical value. These tests are scoped local HTTP checks, not a comprehensive security review.

## Extension rules

Version new schema or response contracts; distinguish read-only queries from writes and execution; validate types, physical input and provenance; preserve old artifacts; reject incompatible shapes; do not silently promote a model. Provide explicit error messages and test rejection cases. The generic execution coordinator and public-safe import/trust architecture are still open.

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Software architecture](Volume_III_Software_Architecture.md)
