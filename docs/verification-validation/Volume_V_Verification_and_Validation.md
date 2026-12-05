# Volume V — Verification and validation status

5 December 2026 · Summary of recorded private RC1 acceptance, not independent certification. Adapted from D4/D8 and subsequent installation and application receipts. The underlying private evidence is not redistributed here.

| Area | Demonstrated scope | Remaining boundary |
|---|---|---|
| Analytical mechanics | Canonical roundtrip, M10 reference, load conservation and abstention regression | Wider physical validation |
| FEM | Recorded acceptance and historical replay; selected cases with 13 hard gates and 20 checkpoints | Moment equilibrium not assessed in that replay; mesh sensitivity and cross-solver work remain |
| ROM | 24 cases, 19 geometry groups; 192 response series per case; nested retrospective evaluation | Strict held-out coverage 0/24; independent prediction validation pending |
| Spatial fields | One matching historical case, final checkpoint; 192 final response statistics reconciled | No arbitrary field reconstruction or general spatial coverage |
| Custom fit | Private 23-case challenger fit and evaluated | Not automatically selected for serving or qualified |
| Preparation | Two prepared QA-passing candidates, no solver execution | General browser-driven adaptive execution pending |
| Installation | Two same-machine reconstructions; packaged bootstrap passed | Separate-machine acceptance pending |
| Distribution | Private kit, dependency inventory and closure | Rights and public-safe evidence architecture unresolved |

## Interpret results correctly

Verification checks a stated numerical, software or contract criterion. Validation concerns suitability relative to the intended physical use. A physical acceptance gate is bounded to its applicable case and policy; it is not independent scientific validation. SHA-256 integrity does not establish numerical truth. A retrospective score is not a guarantee of prediction accuracy. The reference reported median endpoint and interior normalized MAE of approximately 6.911% and 7.012%, respectively, with exploratory held-out coverage 21/24. See the [ROM reference](../engineering-reference/Volume_II_Reduced_Order_Modelling.md) for definitions and caveats.

## Future scientific work

Freeze comparison questions, physical inputs, response definitions and tolerances before generating new comparison evidence. For mesh sensitivity compare matched physical states and report discretization changes and quantity-specific differences. For ANSYS comparisons reconcile geometry, contact, loads, material, mesh and output definitions before interpreting discrepancies. For experiments record measurement calibration, uncertainty, boundary conditions and repeatability. Do not use independent comparison data for model selection and then describe it as untouched validation. No new solve, fit or validation is claimed by this document.

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Release status](../RESEARCH_RELEASE_STATUS.md)
