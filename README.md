# ThreadROM

**Physics-first computational engineering for threaded bolted joints.**

ThreadROM is an engineering research platform combining parametric
three-dimensional geometry, analytical mechanics, nonlinear
finite-element analysis, governed simulation evidence and
physics-informed reduced-order modelling.

Its objective is to make computational studies of threaded joints
reproducible, extensible and computationally efficient, while
maintaining explicit physical and numerical acceptance boundaries.

## Engineering architecture

Canonical joint definition
-> Parametric geometry and analytical mechanics
-> Nonlinear finite-element analysis
-> Adaptive preload calibration
-> Physical acceptance and response extraction
-> Governed research datasets
-> Screened reduced-order predictions

## Research capabilities

- Parametric threaded bolt-nut joint definitions.
- Analytical engineering assessment.
- Nonlinear contact and adaptive preload calibration.
- Multi-response finite-element history extraction.
- Geometry-grouped reduced-order model evaluation.
- Applicability screening and explicit prediction abstention.
- Engineering evidence and model provenance.

## Development milestone

On 5 December 2026, the ThreadROM private v1.0 RC1
development baseline was closed.

The separate private Workbench demonstrated interactive engineering
assessment, historical FEM visualization, custom dataset construction,
exploratory ROM training and screened response predictions.

An offline installation kit was reconstructed successfully twice
on the development workstation.

The private RC1 application and installation kit are not included
in this repository checkpoint and are not publicly distributed.

See [Research release status](docs/RESEARCH_RELEASE_STATUS.md)
for quantitative results, verification scope and remaining limitations.

## Technical documentation

- [Research documentation index and Volume II](docs/RESEARCH_DOCUMENTATION_INDEX.md)

- [Research technical overview](docs/RESEARCH_TECHNICAL_OVERVIEW.md)
- [Current research release status](docs/RESEARCH_RELEASE_STATUS.md)
- [Architecture and interfaces](docs/ARCHITECTURE_AND_INTERFACES.md)
- [Evidence and dataset guide](docs/EVIDENCE_AND_DATASET_GUIDE.md)
- [Engineering decisions](docs/DECISIONS.md)
- [Repository atlas](docs/THREADROM_REPOSITORY_ATLAS.md)

## Repository structure

| Directory | Purpose |
| --- | --- |
| `src/` | Engineering and computational source |
| `tests/` | Regression and verification tests |
| `scripts/` | Research and engineering utilities |
| `config/` | Engineering configuration |
| `schemas/` | Formal data contracts |
| `docs/` | Engineering documentation and research records |

Historical documentation remains available for traceability.
Historical milestone statements should not be interpreted as the
current release status.

## Research limitations

ThreadROM is a research project, not a certified engineering design
tool. Retrospective ROM evaluation does not establish independent
predictive validation.

Public installation, redistribution clearance, broader applicability,
independent experimental validation and cross-solver verification
remain separate research and release objectives.

## Engineering principle

Verified physics first. Governed data second.
Trustworthy predictions third. Integrated engineering tools last.
