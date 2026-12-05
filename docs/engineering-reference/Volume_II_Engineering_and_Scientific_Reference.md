# ThreadROM | Volume II — Engineering and scientific reference

**Revision:** 0.2, publication candidate · 5 December 2026
**Scope:** Existing bounded research implementation, not a design standard or industrial qualification.
**Source boundary:** Derived from the 4 December 2026 private Volume II review of the November analytical/geometry snapshot and December E3 and factory snapshots. This is a historical implementation reference, not a fresh audit of every module at the December repository checkpoint. See the [research release status](../RESEARCH_RELEASE_STATUS.md) for the current release boundary.

## 1. Engineering purpose and interpretation

ThreadROM connects a canonical physical joint to analytical estimates, explicit threaded CAD, finite-element preparation, adaptive preload simulation, retained evidence, and screened reduced-order predictions. These paths differ in meaning. A resolved case is not a mesh; a completed solve is not accepted evidence; accepted evidence is not a formally admitted dataset; an exploratory fit is not a qualified prediction. The product-level case may describe a wider set of physical inputs than any one backend supports. Capability checks must precede each route. No automatic promotion or protected evaluation is implied by a research workflow.

Three output types must remain visibly distinct: analytical model quantities, exact recovered FEM quantities, and model estimates. Never substitute one for another merely because a label or unit matches. The currently demonstrated multi-response prediction concerns the recorded preload path, not physical time, tightening torque, cyclic loading, external service loads, arbitrary new thread designs, or field reconstruction. A supplied research model is not a design allowable.

## 2. Canonical case, units and conventions

`case/contract.py` defines `FastenerSelection`, `MemberLayerSelection`, `MembersSelection`, `InterfacesSelection` and the load/analysis selections. Fastener standards, material IDs, classes, nominal length, designation, handedness and starts are separate inputs. Member layers have a unique ID, thickness, outer and clearance diameters, and material ID. Four friction coefficients are independent physical inputs; the reviewed FEM recipe can constrain them more tightly. The contract validates positive dimensions, outer > hole diameter and unique layers; downstream standards resolution and preflight enforce actual compatibility. `case/serialization.py` serializes and hashes the canonical case. The identity of a case is not the identity of a specific mesh or solver attempt.

The earlier `docs/engineering/UNITS_CONVENTION.md` was a **draft** SI exchange convention. The actual reviewed case and analytical interfaces use explicitly named engineering units:

| Quantity | Reviewed interface | Conversion to SI |
|---|---|---|
| Length/displacement | mm | × 10⁻³ m |
| Area | mm² | × 10⁻⁶ m² |
| Force | N | unchanged |
| Stress/modulus | MPa = N/mm² | × 10⁶ Pa |
| Compliance | mm/N | × 10⁻³ m/N |
| Stiffness | N/mm | × 10³ N/m |
| Energy | N·mm | × 10⁻³ J |
| Temperature difference | °C increment | numerically equal K increment |
| Strain, friction | dimensionless | unchanged |

Angle fields explicitly bearing `_deg` use degrees; trigonometry uses radians after conversion. No universal implicit conversion is assumed for arbitrary source fields, density or solver decks. Audit every new adapter for dimensional consistency, absolute versus differential temperature, coordinate frame, and sign convention. A negative signed axial stress is compression in the reviewed axial diagnostic. Positive shortening is a specifically defined gauge, not a sign convention for every displacement component. See the FEM companion for gauge definitions.

## 3. Basic metric-thread mechanics

`engineering/metric_thread.py:calculate_metric_thread_basic_dimensions` implements the nominal 60° basic profile. For nominal diameter d and pitch P (mm):

$$H=\frac{\sqrt{3}}{2}P,\quad d_2=d-\frac34 H,\quad D_1=d-\frac54 H,\quad d_3=d-\frac{17}{12}H.$$

$$A_s=\frac{\pi}{4}(d-0.938194P)^2.$$

These are basic dimensions and an idealized tensile stress area, not manufacturing-limit dimensions. The standard resolver and geometry modules handle their respective dimensional definitions; the external minor-diameter convention must not be silently interchanged with the internal minor diameter or a manufacturing root profile. Do not copy standard tables into a public release without checking redistribution rights.

Illustrative calculation, not a new FEM result: M8×1.25 gives A_s ≈ 36.609 mm² and nominal tensile stress F/A_s ≈ 289.5 MPa at 10.60 kN. Nominal tensile stress must not be interpreted as a regional nodal p95 von Mises stress.

## 4. Bolt and member compliance

`engineering/analytical_bolt_mechanics.py:calculate_analytical_bolt_mechanics` sums elastic segment compliances. For a segment i with effective area A_i, length L_i, modulus E_i and tensile force F:

$$C_i=L_i/(E_i A_i),\quad \sigma_i=F/A_i,\quad \epsilon_i=\sigma_i/E_i,\quad \delta_i=FC_i,\quad U_i=F\delta_i/2.$$

$$C_b=\sum_i C_i,\quad k_b=1/C_b,\quad \delta_b=FC_b.$$

Threaded regions use tensile stress area, unthreaded circular regions use their specified diameter, and explicit-area segments use the supplied area. Effective head and nut participation are modelled separately in the segmented method, with lengths equal to the corresponding participation factors times nominal diameter. The reviewed default factory analytical profile (`factory/analytical_profile.py`) uses 0.5 for each participation factor, segmented bolt compliance, uniform annular member compression, basic spring-ratio external load and discrete spring thread distribution. Its identifier `phase2_certified_m10_v1` records its provenance; use of this profile for another case does not confer M10 certification on that case.

The resolved-case analytical adapter constructs a threaded grip segment using the resolved total grip. Effective participation is not a physical free-span measurement. Nominal stress, root reference stress and local extrapolated nodal stress are not interchangeable. The elastic idealization does not model plastic redistribution or damage.

`engineering/analytical_member_mechanics.py` implements uniform annular compression for each layer:

$$A_i=\pi(D_{o,i}^2-D_{h,i}^2)/4,\quad C_i=L_i/(E_i A_i),\quad C_m=\sum_i C_i.$$

$$k_m=1/C_m,\qquad \delta_m=FC_m.$$

The model ignores local pressure variation in this uniform branch. `analytical_compression_cone.py` and `analytical_member_cone_stack.py` implement an alternative spread model. For a frustum with outer diameter D(z)=D_0+2z tan θ, constant hole diameter h and E, its compliance is the integral of 1/(E A(z)) along length. For nonzero h and θ:

$$ C_f=\frac{1}{\pi E h\tan\theta}\ln\frac{(D_1-h)(D_0+h)}{(D_1+h)(D_0-h)}.$$

The implementation caps the outer diameter at the member limit and adds the remaining annular-cylinder compliance. The zero-hole and nearly cylindrical branches are handled separately. This optional method is not the default annular model. Model choice and bearing geometry must accompany any comparison.

## 5. Joint equilibrium and service-load idealization

`engineering/analytical_joint_behaviour.py` computes the basic elastic load fraction φ=k_b/(k_b+k_m), optionally modified by an explicit load-introduction factor in the corresponding method. With initial clamp F_0 and nonnegative separating axial load W, the closed-joint approximation is:

$$F_b=F_0+\phi W,\quad F_m=F_0-(1-\phi)W,\quad W_{sep}=F_0/(1-\phi).$$

After separation, the implemented idealization sets F_m=0, F_b=W and opening=(W−W_sep)/k_b. The analytical load balance is F_b−F_m−W=0. The backend rejects unsupported load inputs. This analytical capability is not evidence that nonlinear service-load FEM or ROM predictions are validated. Contact slip, nonlinear opening, cyclic response and moment loading need dedicated evidence.

For preload compatibility only, the series stiffness is k_s=1/(C_b+C_m). Do not confuse series stiffness with the parallel load-sharing denominator k_b+k_m.

## 6. Thread load distribution

`engineering/analytical_thread_distribution.py:calculate_thread_load_distribution` assembles an axial bar-chain/coupling-spring network for bolt and nut, using stiffnesses derived in `analytical_thread_stiffness.py`. An axial bar contributes EA/L times the matrix [[1,−1],[−1,1]]; a coupling spring contributes its transfer stiffness times the same two-degree matrix. The assembled system is solved with a constrained degree and applied transfer load; turn force is k_i times relative displacement and turn share is F_i/F. The implementation checks load conservation and global reaction balance. This is a reduced analytical engagement model, not native FEM per-thread traction extraction. Its effective transfer length is used by the V2 preload seed (see FEM companion).

## 7. Numerical example and engineering interpretation

In a historical M10 preload comparison, the analytical member shortening and FEM gauge were close but not identical. A maximum local nodal displacement is not an engineering elongation gauge. The FEM gauge, reference quantities and mesh must be specified whenever numerical differences are reported. This chapter does not reproduce the private case evidence.

## 8. Extension and maintenance

When modifying the analytical engine: define the physical input contract and applicability; identify its material and dimensional evidence; derive equations with units and sign conventions; implement pure calculation functions; test limiting cases, energy and load balance, and exact reference calculations; update capability routing and document comparisons to like-for-like FEM observables. Do not alter pinned historical reference outputs to make a new implementation pass. New standard or material entries require their own provenance and downstream compatibility checks. For the actual solver and ROM paths, see the two companion chapters.

## 9. Review boundary

The formulas above were read from the available source snapshots, not inferred from a generic bolt textbook. The November analytical snapshot must be checked against the actual December checkpoint before publishing this as the current implementation reference. Full geometry construction derivations, dimensional catalog licensing, exact current configuration policy values and formal qualification mapping remain follow-up work. Scientific validation remains separate from this documentation. No solver or fit was run.

---

[Research documentation index](../RESEARCH_DOCUMENTATION_INDEX.md) · [Glossary](../GLOSSARY.md)
