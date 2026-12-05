# Volume II companion — CAD, FEM and adaptive preload calibration

**Revision 0.2 · Publication candidate · 5 December 2026.** Derived from the 4 December private Volume II snapshot review; read with the engineering reference. This describes the bounded historical backend, not a full audit of the current checkout or a public distribution claim. The private RC1 application was subsequently verified for preparation review and offline same-machine installation; live browser-driven FEM remains open.

## 1. From requested physics to a solver deck

The canonical case resolves fastener standards and material selections into physical dimensions and a supported assembly. Preflight checks compatibility and selects an admissible FEM profile before allocating any expensive work. The original source includes separate modules for bolt blank, external profile, helical cutter/ridge, direct internal thread, complete bolt/nut and complete joint assembly under `src/threadrom/geometry/`. `canonical_screw_geometry.py` and `thread_registration.py` represent reusable geometric construction and registration rather than an arbitrary remesh of a pre-existing CAD file. A geometric contract can be more general than the verified mesh or solve envelope. The reviewed R02 preparation route only supports its explicitly bounded templates, member geometry and preload variations.

Geometry preparation precedes meshing. The Gmsh pipeline imports STEP, creates grouped meshes and classifies surfaces and boundary regions; relevant modules are `meshing/gmsh_step.py`, `grouped_complete_joint_mesh.py`, `complete_joint_surface_classification.py`, `complete_joint_local_refinement.py`, `tetrahedral_quality.py`. The deck transfer and contact construction are implemented under `solver/complete_joint_calculix_transfer.py`, `complete_joint_contact.py`, and `complete_joint_boundary_regions.py`. The four contact interactions are thread, under-head bearing, nut bearing and member interface. Keep surface identities, master/slave directions, physical normals and deck set membership explicit. The R02 contact replay uses original native pair names, not inferred geometric proximity.

A usable prepared candidate binds canonical input, geometry/mesh recipe, deck and preparation fingerprints. No solver authorization follows from successful preparation. Generalized planning and preparation review are distinct from a demonstrated end-to-end live user campaign.

## 2. Mesh quality versus mesh sufficiency

Historical Phase 3 mesh-quality criteria included nondegenerate tetrahedra, consistent orientation, a minimum dimensionless mean ratio and a maximum edge ratio. Targeted local refinement was compared against an existing finer reference at matched preload. These are bounded historical checks, not universal mesh sufficiency or convergence criteria. Use the actual versioned policy for any new recipe.

A new mesh investigation holds physics, contact and loading contracts fixed, measures mesh quality, compares like-for-like outputs at matched actual clamp, and retains failed cases. Local stress peaks require separate treatment, especially at contact edges. Further targeted evidence is needed; do not transfer mesh counts or convergence conclusions between different configurations.

## 3. Equivalent thermal preload and initial seed

The historical accepted M10 baseline uses bolt-only thermal eigenstrain as a numerical preload actuator. With positive expansion coefficient α, the free axial contraction is α ΔT L_a. For positive clamp force F and elastic series compliance C_b+C_m, compatibility gives:

$$\Delta T_{seed}=-\frac{F(C_b+C_m)}{\alpha L_a}.$$

This is a numerical actuator and not a prediction of service temperature or a tightening process. The V2 seed in `factory/preload_calibration_seed.py` deliberately differs from the general bolt-compliance reference: actuation span is the resolved grip; bolt mechanical compliance is free-span plus engaged-thread transfer compliance, excluding generic effective head/nut participation. If thread transfer shares are s_i at axial centroids z_i, the equivalent transfer length is Σ s_i z_i. The code derives the engaged contribution from the discrete load distribution. Initial analytical or governed knowledge-based seeds are proposals, not accepted physical loads. Actual clamp comes only from the solved state.

`solver/complete_joint_thermal_preload.py` defines thermal actuator state and renders expansion, initial reference and in-step bolt temperature keywords. Changes to reference temperature, expansion coefficient, actuation set or engagement definition must be reflected in the recipe and provenance. Do not reuse a historical temperature for an unrelated case.

## 4. Calibration controller

`factory/preload_calibration_controller.py:ClampForceMeasurement` measures positive planar force magnitudes F_h, F_n and F_m:

$$\bar F=(F_h+F_n+F_m)/3,\quad e=(\bar F-F^*)/F^*,\quad s=(\max(F_h,F_n,F_m)-\min(F_h,F_n,F_m))/\bar F.$$

The controller accepts when absolute target error and relative spread meet their governed tolerances. The earlier 20 kN baseline used 1% and 0.5% respectively; always obtain the actual campaign policy rather than hardcoding these historical values. The native thread normal force is not a fourth planar clamp path.

Given two distinct temperature-force observations (T_1,F_1), (T_2,F_2), `factory/preload_calibration.py:derive_secant_delta_temperature` computes:

$$m=(F_2-F_1)/(T_2-T_1),\qquad T_{next}=T_1+(F^*-F_1)/m.$$

Here T denotes the equivalent ΔT, not absolute temperature. It must remain finite and negative; the slope must be negative for contraction with increasing clamp. Coincident points and nonphysical monotonicity are rejected. The controller may request a further trial before a two-point update is available. The outer campaign logic owns trial preparation, limits and failure decisions, not this isolated scalar formula.

## 5. Factory lifecycle and acceptance

The reviewed December factory snapshot contains `governed_wave_contract.py`, `governed_wave_runner.py`, `governed_wave_runtime.py`, `diversified_calculix_worker_adapter.py`, `diversified_factory_worker.py` and `diversified_fem_physics_certificate.py`. Resource admission must account for RAM, storage, solver and staging overhead. Shared publication must remain serialized. Preserve failed/incomplete trials and require a new explicit recovery decision; no automatic restart or training follows.

The generic factory supports preflight, prepare/register trial, execute batch, calibration-state recovery and full physics assessment. Preparation, execution and certificate publication are distinct authority boundaries. The single-case owner adapter must remain exclusive; do not bypass its limit to obtain parallelism. Reserved prospective comparisons must not be executed outside their explicitly bound route.

The original physics acceptance function (`factory/fem_physics_acceptance.py`) composes checks for preload, native thread contact, axial state, deformation, external support equilibrium, flank directionality and numerical completion. Policy controls the specific required checks. A solver exit code alone is insufficient. The R02 B/D replay verified 13/13 original hard gates each and 20 accepted increments; translational reaction completeness and residual were rechecked, while rotational moment equilibrium was not assessed. This is not independent numerical qualification. The generic execution path has not yet been accepted on a fresh two-case user campaign.

## 6. Contact and deformation observables

The R3.2 replay binds native DAT contact records to the accepted path. It exposes scalar normal force magnitude, native signed normal vector, shear magnitude and area separately for each pair. A scalar normal magnitude on the helical thread is not axial total traction; the Cartesian normal Z component and shear magnitude cannot be added as scalars to infer total axial transfer. Four cases × 20 accepted points × four pairs = 320 contact records. The path coordinate is normalized solver progression, not a physical-time or load-fraction axis.

The original endpoint deformation record and R3.2 `gauge()` check these exact definitions (all axial displacements in mm):

- member shortening = mean head-bearing Uz − mean nut-bearing Uz;
- bolt geometric change = mean engagement-entry Uz − mean under-head Uz;
- mechanical bolt extension = geometric change − recorded thermal free change;
- free-span length = end Z − start Z.

R3.1 derives positive preload-only proxies k_b,FEM=F̄/δ_b,mech, k_m,FEM=F̄/δ_m and k_s,FEM=F̄/(δ_b,mech+δ_m). They are secants, not tangent stiffness or validated service-load stiffness. The analytical model can include effective participation while the FEM free-span gauge does not. This makes the differences descriptive; no arbitrary correction or equivalence claim is justified.

## 7. Maintenance and qualification checklist

For a new mesh or solver adapter: version the recipe and all input/output contracts; enforce physical and numerical preflight; verify deck groups and contact semantics; preserve raw logs and accepted increment identities; verify reaction completeness before declaring equilibrium; extract matching quantities with explicitly recorded gauges and units; retain failure states; test restart and write fences; perform a scoped mesh sensitivity and cross-solver comparison where justified. The product interface must expose progress, failure and evidence eligibility rather than hide these details. The current R4 validation plan remains proposed, and ANSYS and experiments are pending. See Volume V when consolidated.

---

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Glossary](../GLOSSARY.md)
