# ThreadROM — Research technical overview

## 1. Computational architecture

ThreadROM connects canonical engineering inputs with parametric
threaded geometry, analytical mechanics, nonlinear finite-element
analysis, adaptive preload calibration, governed response histories
and screened reduced-order predictions.

Analytical quantities, extracted FEM results and ROM estimates
are distinct engineering outputs.

A completed solve does not establish physical acceptance.
Accepted FEM evidence does not automatically authorize training,
formal qualification or model promotion.

## 2. Analytical engineering

The analytical foundation includes:

- Metric-thread basic geometry and tensile stress area.
- Segmented elastic bolt compliance.
- Annular member compression and alternative compression-cone models.
- Elastic joint stiffness and axial load sharing.
- Discrete spring-based thread load distribution.

For elastic segments, compliance is L/(EA).
Series compliances are summed and their reciprocal gives stiffness.

The analytical model provides engineering estimates rather than
a reconstruction of nonlinear local contact stresses.

## 3. Nonlinear finite-element methodology

The FEM architecture includes explicit helical threaded geometry,
grouped tetrahedral meshes, nonlinear contact and physical
acceptance checks.

The four principal contact interactions are:

- Thread contact.
- Under-head bearing.
- Nut bearing.
- Member interface.

Equivalent thermal contraction is used as a numerical preload
actuator. It is not a prediction of physical service temperature
or tightening torque.

Adaptive calibration reconciles the requested clamp force with
measured planar load paths. Numerical completion, mesh quality,
contact behaviour and reaction observability are separate checks.

Mesh quality alone does not establish mesh convergence.

## 4. Multi-response reduced-order modelling

The reviewed private RC1 reference population contains 24 FEM
cases across 19 geometry groups.

Its response contract consists of:

- Four physical solid regions.
- Twelve displacement, stress and reported total-strain quantities.
- Four nodal statistics: minimum, mean, p95 and maximum.
- Twenty normalized solver-path checkpoints.

This produces 192 response series per case and 92,160 historical
scalar values across the reference population.

These values are not independent training samples.

The research modelling architecture evaluates group-balanced
category means, physics-inspired scaled means, nearest-anchor
estimates and regularized regression.

Nested geometry-group-held-out evaluation supports retrospective
method selection while limiting leakage between related geometries.

The trajectory reconstruction preserves its endpoint prediction
and applies statistical consistency guards.

## 5. Retrospective research results

The private reference model recorded approximately:

| Metric | Recorded result |
| --- | ---: |
| Median endpoint normalized MAE | 6.911% |
| Median interior normalized MAE | 7.012% |
| Exploratory held-out coverage | 21/24 cases |
| Strict held-out coverage | 0/24 cases |

These are retrospective, coverage-dependent research metrics,
not independently validated prediction accuracy.

The normalized solver path is not physical time or a proportional
clamp-force axis.

## 6. Applicability and numerical safeguards

Prediction requests are screened against compatible physical
inputs, supported evidence and explicit historical error criteria.

The application distinguishes exact historical FEM evidence
from strict or exploratory model support.

Unsupported requests must abstain.

Historical error statistics are not guaranteed future error
bounds, confidence intervals or design allowables.

The scalar ROM does not reconstruct full spatial stress fields.
Historical spatial visualization uses actual extracted FEM data.

## 7. Research software and release boundary

The separate private RC1 Workbench demonstrated:

- Interactive engineering assessment.
- Historical FEM response visualization.
- Custom dataset construction.
- Exploratory model training.
- Screened ROM prediction.
- Governed DOE and preparation review.
- Offline same-machine installation reconstruction.

These private application artifacts are not included in this
publication checkpoint.

Independent clean-machine acceptance, broader applicability,
external validation, public redistribution and live self-service
adaptive simulation remain outstanding objectives.

ThreadROM is research software, not a certified engineering
design or production approval tool.

## 8. Repository reference

The existing repository records retain their historical scope.
Read their milestone dates and applicability restrictions before
interpreting any numerical claim.

- [Current research release status](RESEARCH_RELEASE_STATUS.md)
- [Architecture and interfaces](ARCHITECTURE_AND_INTERFACES.md)
- [Evidence and dataset guide](EVIDENCE_AND_DATASET_GUIDE.md)
- [Engineering decisions](DECISIONS.md)
- [Operating runbook](OPERATING_RUNBOOK.md)
- [Repository atlas](THREADROM_REPOSITORY_ATLAS.md)

This overview summarizes the reviewed engineering methodology
and reported private RC1 results. It does not constitute a new
numerical verification or scientific qualification.
