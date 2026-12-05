# Volume IV — Getting started with ThreadROM

Revision 0.3 · 5 December 2026. This guide separates the repository from the private RC1 Workbench. It is not a public installation tutorial.

## Start with the repository

Read the [technical overview](../RESEARCH_TECHNICAL_OVERVIEW.md), [release status](../RESEARCH_RELEASE_STATUS.md) and [engineering reference](../engineering-reference/Volume_II_Engineering_and_Scientific_Reference.md). Use the repository atlas to locate the relevant source and tests. Inspect the actual checkout and declared dependencies before executing a script. Existing operating records may refer to historical environments and are not universally runnable instructions. Do not start a solver merely to explore the project.

## Private RC1 Workbench — demonstrated workflows

| Goal | Workbench route | Meaning |
|---|---|---|
| Elastic estimates | Engineering → Analytical | Analytical model quantities |
| Recorded FEM result | Engineering → FEM histories | Matching historical evidence |
| Nodal spatial stress | Engineering → Spatial fields | One attached historical case at final checkpoint |
| Screened new preload estimate | Engineering → ROM | Reference-model prediction or abstention |
| Propose a study | Research → DOE planner | Reviewable proposal, no solver authority |
| Construct research dataset | Research → Dataset builder | Selected eligible histories |
| Explore a candidate model | Research → ROM & models | Exploratory fit, not automatic promotion |
| Review preparation | Research → Campaign lifecycle | Physical-definition review; no live execution |

For an already authorized installed private RC1 instance: select an included example, assess the joint, inspect the analytical result and matching FEM histories. Read units and source labels before comparing them. A missing exact result for a changed input is expected. Use spatial fields only for the matching attached case. For ROM, specify the response, applicability mode and physically meaningful historical error tolerance; an abstention is a valid result. The historical error screen is not a prediction interval. The private application and example evidence are not distributed by this repository.

## Installation status

The private kit was reconstructed twice on the same Windows x64 workstation using CPython 3.12.10, Git and 50 pinned offline wheels. It still requires a D: drive and private integrity assets. Independent clean-environment testing and redistribution review remain pending. No Linux, macOS or public installation claim is made. Do not substitute historical owner paths or bypass integrity checks to make the application start.

For support, record version, operation, input identity, units, observed status and sanitized diagnostics. Never disclose private evidence or session tokens. For a research workflow, continue to the [researcher guide](../researcher-guide/Volume_IV_Researcher_Guide.md).

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md)
