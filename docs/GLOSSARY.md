# ThreadROM glossary and notation

Use the same terminology in the manuals, developer reference, validation results and eventual paper. A term's detailed contract is governed by the implementation and versioned evidence, not by this summary.

| Term | Meaning in this documentation |
|---|---|
| Canonical case | Normalized engineering input contract; canonical case hash identifies that representation, not necessarily every physically equivalent setup. |
| Geometry group | Grouping used to keep related geometries together in research evaluation; not a claim of statistical independence. |
| Evidence atlas | Inventory and lineage of recorded evidence. An inventory entry need not be response-ready or qualified. |
| Cleared input | Input record whose particular source-inspection requirements were satisfied. Not a data redistribution authorization. |
| Exact history | Extracted history for a particular cleared FEM configuration, not a new inference. |
| Checkpoint | Accepted sample of normalized solver path. Not physical time or equal clamp-force spacing. |
| Target preload | Requested initial clamp force, in N in the current canonical interface. |
| Realized clamp force | Measured planar load-path result; distinct from the scalar magnitude of thread normal contact force. |
| Mechanical bolt extension | Gauge-defined extension with applicable thermal contribution removed; gauge length and reference matter. |
| Secant stiffness | Force divided by relevant deformation at a stated state; not tangent stiffness or service-load behaviour. |
| Adaptive calibration | Iterative adjustment of the original loading parameter to achieve the requested physical preload. |
| Physics acceptance | Pass under the applicable original hard gates for the particular case and scope; not independent validation. |
| Translational reaction observability | Availability and reconciliation of required reaction components; does not establish moment equilibrium unless assessed. |
| FEM | Finite element method; numerical result depends on modelling and discretization assumptions. |
| DOE | Design of experiments; a proposal does not authorize preparation or solver execution. |
| ROM | Reduced-order model; current multi-response model predicts statistical trajectories, not full spatial fields. |
| p95 | 95th percentile of the defined nodal sample; not an uncertainty interval or allowable stress. |
| MAE | Mean absolute prediction error in response units. |
| NMAE | Normalized MAE under the specific report's reference scale and aggregation. Compare only compatible cohorts and scopes. |
| Coverage | Fraction of queries covered under a specified prediction policy; abstentions remain visible. |
| Strict support | More restrictive applicability policy; a zero-coverage result is not zero error. |
| Exploratory support | Explicit research-only prediction route with support and empirical error screening. |
| Abstention | No prediction issued under the stated policy. Not a numerical zero. |
| Prospective comparison | Prediction frozen before the comparison FEM evidence is available, subject to recorded provenance limitations. |
| Retrospective evaluation | Evaluation using previously available evidence; repeated use limits independent conclusions. |
| Verification | Assessment against specified numerical, software or contract criteria. |
| Validation | Assessment of suitability relative to the intended physical use, including independent reference evidence. |
| Qualification | Separate authority and evidence for a defined use; never implied by completion percentage. |
| Fingerprint | SHA-256 identity of exact bytes. Integrity alone does not establish truth or scientific validity. |
| Research model selection | Explicit choice of a candidate for bounded research use; not production promotion. |

Units: the current canonical interface uses named mm and N fields; MPa is N/mm². Historical SI-based analytical conventions must be reconciled at each source boundary, not globally replaced. Use quantity-specific units in plots and data files. See [engineering reference](engineering-reference/Volume_II_Engineering_and_Scientific_Reference.md).

[Research documentation index](RESEARCH_DOCUMENTATION_INDEX.md)
