# Volume II companion — Reduced-order modelling and research evaluation

**Revision 0.2 · Publication candidate · 5 December 2026.** Derived from the 4 December private Volume II snapshot review and updated for the recorded private RC1 scope. It describes the reviewed implementation and reported retrospective evaluation, not independent validation, formal dataset admission or production deployment. The exact learning-source audit remains incomplete.

## 1. What is reduced?

ThreadROM's current ROM predicts a compact collection of scalar nodal statistics, not a reduced finite-element displacement basis or an arbitrary spatial stress field. The initial Phase 4 model targeted member shortening. The E3 implementation expanded to explicit response keys and normalized solver-path histories. Keeping these target definitions separate prevents a user from interpreting the minimum, mean, percentile or maximum of a regional nodal population as a displacement gauge, volume average or local design stress.

`engineering_response_history_v1_1.py` defines a key by region, quantity and statistic. The four regions are BOLT, NUT, HEAD_SIDE_MEMBER and NUT_SIDE_MEMBER. The twelve quantities are displacement magnitude and axial displacement (mm), axial stress, von Mises stress, minimum and maximum principal stress (MPa), and six reported total-strain components EXX, EYY, EZZ, EXY, EYZ and EZX (dimensionless). Statistics are min, mean, p95 and max. Thus 4 × 12 × 4 = 192 scalar response series. The 20-point grid is t_j=j/20, j=1,…,20. Each case contributes 3,840 values. The R02 private population has 24 cases and 92,160 values; these are not 92,160 independent training observations.

The original extractor groups physical nodal values using explicit deck C3D4 sets. Statistics are unweighted across nodes; stress is extrapolated nodal stress, not integration-point stress; total-strain shear convention remains unresolved and no mechanical/plastic inference is made. The contact DAT replay and genuine surface visualization are separate evidence providers. A scalar ROM prediction cannot generate a truthful spatial field. Mesh density affects nodal sampling, especially extremes. Do not mix histories from incompatible output contracts.

## 2. Population and geometry grouping

The evidence inventory is broader than the eligible research population. Calibration-only, rejected or unresolved cases must not be treated as stronger training evidence. The reported private reference population consists of 24 cases across 19 geometry groups.

All comparisons use geometry groups to avoid mixing related configurations between training and evaluation. Group identity and compact feature projection are derived by the existing learning functions; the exact learning-feature implementation is a source-review gap in this package. The compact model omits bolt length, so canonical binding must verify omitted physical fields against compatible anchors. `engineering_response_canonical.py` explicitly rejects mixed or unbound omitted fields. A compact match alone is insufficient proof of physical equivalence. A wider physical domain needs an explicit feature and applicability review.

## 3. Physics-inspired scale and candidate estimators

`engineering_response_screening.py:scales` computes an empirical response scale for each key. Let F be target preload, A_s the idealized metric-thread tensile stress area, A_m=π(D_o²−D_h²)/4 the annulus area, and L the total member thickness. For bolt and nut use s=F/A_s; for the members use s=F/A_m. For displacement quantities multiply this scale by L. All other keys use the stress-like scale, including reported total strain. These are positive empirical normalization factors, not dimensionally complete physical predictions of displacement or strain. The model learns the normalized targets and multiplies by the same scale on reconstruction; no modulus is included in this scaling formula. Do not confuse it with the analytical compliance equations in the main chapter.

For geometry group g, assign w_i=1/n_g where n_g is its number of cases in the current training fold. Group weighting avoids giving a repeatedly sampled geometry excessive influence. The four endpoint candidate estimators are:

| Method | Reconstruction |
|---|---|
| `category_mean` | Group-balanced mean of y in the matching category |
| `scaled_category_mean` | s(x) times group-balanced mean of y_i/s_i in the category |
| `scaled_nearest` | s(x) times normalized target from a locally supported nearest anchor |
| `scaled_ridge` | s(x) times standardized feature regression |

The ridge branch standardizes numeric features using weighted training-fold mean and standard deviation (removes near-constant columns), encodes categorical levels relative to a reference level and includes an intercept. With normalized target matrix Y and design X, it solves the weighted regularized least-squares objective ||W^½(XB−Y)||²_F + α||B_nonintercept||²_F, α=1. The source uses an augmented least-squares system with zero penalty on the intercept. No validation-fold labels enter standardization or fitting.

Nearest distance is a Euclidean norm of log-ratios of positive variables scaled by log(PRIMARY) and friction differences scaled by FRICTION_TOL. Eligibility is checked first, and equal distances are resolved by case hash. This is not a physical distance metric or universal trust region. The actual configured support constants and compact feature list require a pinned learning-source audit before release.

## 4. Nested selection and physical statistic guards

`engineering_response_selection.py` selects one estimator per (region, quantity) family, so four statistics are selected together. Outer leave-one-geometry-group-out (LOGO) folds estimate retrospective performance. Within each outer training set, inner LOGO folds choose the method minimizing the mean of defined group-balanced normalized MAEs across the four statistics. At least three covered inner groups are required for scored selection; the fixed default is scaled category mean. Exact score ties follow a fixed ordering: scaled category mean, scaled nearest, category mean, scaled ridge. Zero-scale nonzero errors invalidate a candidate score. This is nested method selection, not an independent blind test.

For a family vector (min, mean, p95, max), min ≤ max; mean and p95 must each be inside that interval to numerical tolerance; nonnegative quantities must not have a negative minimum. Mean need not be below p95. If a method fails these guards, replace the complete family by the fixed scaled-mean family, not by clipping or sorting individual numbers. If fallback is invalid, reject. These checks enforce limited statistical consistency, not all mechanics constraints or global field equilibrium.

## 5. Trajectory reconstruction

`engineering_response_trajectory.py:TrajectoryModel` fits the nested endpoint model and computes category-specific group-balanced average normalized history. Let h_x(t) denote that history rescaled for the query, and ŷ_1 its endpoint prediction. The three trajectory comparisons are linear endpoint t ŷ_1, scaled history mean h_x(t), and guarded shape correction:

$$\hat y(t)=t\hat y_1+h_x(t)-t h_x(1).$$

The correction vanishes at t=1, and the code explicitly assigns the endpoint. If the corrected trajectory violates any statistic family guard, the entire affected family falls back to the linear endpoint path. Do not interpret t as actual time, proportional clamp force, service-load magnitude or a continuously validated interpolant. The reported interior errors use the first 19 recorded checkpoints only; final-state errors are reported separately.

## 6. Applicability, historical screening and abstention

`engineering_response_canonical.py` binds the physical case and canonical support. Strict observed-input or pairwise-interpolation support differs from local exploratory support, which may permit an extrapolation or a point inside marginal axis ranges without proven interpolation. Exploratory mode is explicit. Unsupported or incompatible cases abstain. A prediction must be screened for its matching category and support class rather than borrow error statistics from unrelated evidence.

`engineering_response_quality.py:QualityProfile` verifies truth against the recovered histories, replays group support, and constructs per-key metrics in matched strata. With error e_i=|y_i−ŷ_i| and weights w_i=1/n_g, define group-balanced MAE=sum(w_i e_i)/sum(w_i) and NMAE=100 MAE/[sum(w_i |y_i|)/sum(w_i)] when denominator is positive. For interior paths the average over the 19 checkpoints is taken before group weighting. The maximum absolute error is a finite observed sample maximum, not a confidence or prediction bound. Near-zero targets must retain absolute errors. The screen requires an explicit minimum group count (at least two), a physical-unit endpoint tolerance, and an optional interior tolerance; no implicit pooling fallback. Meeting the historical screen means `HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED`, not proven future accuracy.

## 7. Observed research results and proper comparisons

The reported December private reference evaluation is summarized in the [research technical overview](../RESEARCH_TECHNICAL_OVERVIEW.md). These are retrospective coverage-dependent metrics, not independently validated prediction accuracy. Distinct evaluation cohorts must not be compared as controlled experiments; a median improvement does not imply every response improved. Neither local coverage nor a retrospective percentage is the probability of a future prediction being accurate.

Prospective validation requires predictions and comparison criteria to be frozen before comparison evidence is available. That is distinct from an independently timestamped experiment, a completed comparison or a design acceptance tolerance. Detailed private pilot records are outside this documentation scope.

## 8. Model artifacts and future researcher workflow

The frozen model stores source and evaluation pins, NumPy version, key order, grid, compact inputs, anchor groups, final targets, fitted arrays, per-family selected method and category trajectory templates. `engineering_response_model.py:FrozenModel` validates identities, array shapes, finite values, ordering and runtime version. Loading does not refit the model and does not authorize formal training, promotion or production use. Artifacts are JSON, not executable pickle payloads. Treat a user-owned candidate model as a distinct immutable version; bind its input population and evaluation contract, make model selection explicit, and never modify the baseline in place.

The target self-service product workflow is: choose eligible accepted evidence; define compatible response keys and group partitions; train candidate with fold-local transforms; compare candidate and baseline on fixed cohorts, inspect coverage and per-response regressions; explicitly select a research model; preserve its version and provenance. Private RC1 demonstrated dataset construction and custom model fitting through the Workbench, with two offline same-machine reconstructions. Independent clean-machine acceptance, public distribution and live adaptive execution remain open; the private challenger is not automatically a serving or qualified model.

For adding a new response, start with a precise physical quantity and unit, obtain compatible raw observations, define extractor tests and metadata, decide whether scalar reduction is appropriate, expand the schema and key ordering intentionally, validate complete histories and re-evaluate support and physical guards. Existing frozen models must reject incompatible schema versions rather than silently reinterpret arrays. For adding an estimator, use training-fold-only transforms and paired evaluation, preserve reference baselines and record selection criteria before judging results.

---

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Glossary](../GLOSSARY.md)
