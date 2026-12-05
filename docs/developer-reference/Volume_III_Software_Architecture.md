# Volume III — Software architecture and developer reference

Revision 0.3 · 5 December 2026. Adapted from the private D3/D8 source review and the verified private RC1 application. This is a contributor reference, not a public application SDK or fresh audit of every core module.

## Layers and ownership

| Layer | Responsibility | Repository navigation |
|---|---|---|
| Canonical input | Immutable selections, physical resolution, capability preflight and canonical serialization | `src/threadrom/case/` |
| Engineering physics | Metric dimensions, elasticity, compliance, load transfer and thread distribution | `src/threadrom/engineering/` |
| Physical preparation | Geometry, grouped mesh, quality checks, input decks and contact sets | `geometry/`, `meshing/`, `solver/`, `factory/` under the core |
| Execution | Bounded calibration and governed trial lifecycle, independent physics acceptance | `factory/` |
| Research services | Response extraction, grouped evaluation, model artifacts and canonical screening | `engineering_*.py` in the core |
| Application | Local browser, HTTP handlers, evidence/model library and private workflow adapters | Separate private RC1 package; not in this checkout |

```mermaid
flowchart TD
  C[Canonical joint] --> A[Analytical assessment]
  C --> P[Physical preparation]
  P --> Q[Mesh and deck QA]
  Q -. separate authorization .-> F[Adaptive FEM factory]
  F --> G[Physics and reaction gates]
  G --> H[Extracted histories]
  H -. explicit eligibility .-> D[Research dataset]
  D --> M[Grouped candidate fit]
  M -. separate model review .-> R[Screened prediction]
  H --> E[Exact evidence]
```

Dashed edges are separate decisions, not automatic state transitions. The private RC1 browser can review physical definitions and existing evidence, construct datasets and fit exploratory candidates; it cannot execute a general adaptive campaign or automatically select a challenger for serving.

## Contracts and boundaries

Use `case/serialization.py` for canonical identity, not an arbitrary JSON hash. The physical case, mesh recipe, solver attempt, extracted history, dataset and model each require their own provenance. A valid input does not establish a supported mesh, and a completed solve does not establish physical acceptance. Omitted ROM features must be checked against the canonical physical input and compatible anchors.

The private RC1 application composition separates launch integrity verification, exact evidence, screened reference ROM, spatial export, campaign review and model jobs. The local browser service uses loopback binding and request tokens; this is not proof of network security or a supported multi-user service. The application code, private evidence and owner-authority files are not included in this documentation release. The API is not a stable public SDK.

## Contributor workflow

1. Identify the owning subsystem and its tests using the repository atlas.
2. Define input/output contracts, units, sign conventions, applicability and failure behaviour before implementation.
3. Keep pure calculations separate from filesystem writes, external solver actions and UI rendering.
4. Exercise positive, boundary, invalid-input and abstention paths. Preserve original reference cases and test expectations.
5. For a numerical change, compare like-for-like quantities and record population, configuration and source versions. For an execution change, verify recovery, resource admission and serialized publication.
6. Update affected documentation and limitations together with the code. A passed unit test is not a new physics certificate.

## Distribution design still open

A public application needs a configurable workspace, independently permitted evidence, portable trust roots, explicit import/export contracts and third-party rights review. Preserve integrity and physical gates rather than removing them to make a package start. Same-machine private reconstruction does not establish clean-machine portability.

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Repository atlas](../THREADROM_REPOSITORY_ATLAS.md) · [Engineering reference](../engineering-reference/Volume_II_Engineering_and_Scientific_Reference.md)
