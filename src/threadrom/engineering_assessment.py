"""Solver-independent engineering assessment using the existing analytical core.

No numerical qualification, design acceptance, evidence access or FEM execution.
The optional research ROM provider is queried separately, with its own gates.
"""
from dataclasses import asdict, replace
import json
from threadrom.case import AnalysisFidelity, CalculationMode
from threadrom.case.contract import ThreadROMCase
from threadrom.case.preflight import PreflightTarget
from threadrom.case.preflight_engine import preflight_case
from threadrom.case.resolver import resolve_case
from threadrom.case.serialization import case_sha256
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.factory.analytical_adapter import build_analytical_joint_input
from threadrom.materials.diversified_candidate_catalog import DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG as CATALOG
from threadrom.factory.analytical_profile import CERTIFIED_PHASE2_ANALYTICAL_PROFILE as PROFILE
from threadrom.engineering.analytical_joint_result import evaluate_analytical_joint
from threadrom.engineering.analytical_joint_envelope import PreloadCase, ExternalLoadCase
from threadrom.engineering.analytical_member_mechanics import calculate_analytical_member_mechanics
from threadrom.engineering.analytical_thread_distribution import calculate_thread_load_distribution
from threadrom.engineering.analytical_thread_distribution_validation import validate_thread_load_distribution


def analytical_assessment(case: ThreadROMCase):
    """Linear elastic, centered axial screening; never a failure certificate."""
    if not isinstance(case, ThreadROMCase):
        raise TypeError('Expected ThreadROMCase')
    out = {'case_hash': case_sha256(case), 'status': 'ABSTAIN',
           'source_kind': 'ANALYTICAL_LINEAR_ELASTIC_AXIAL', 'reason': None,
           'assessment': None, 'production_use_authorized': False,
           'formal_numerical_qualification': False, 'solver_launch_authorized': False,
           'design_adequacy_established': False}
    if (case.analysis.calculation_mode not in (CalculationMode.AUTO, CalculationMode.ANALYTICAL, CalculationMode.ROM)
            or case.analysis.fidelity is AnalysisFidelity.CERTIFICATION):
        out['reason'] = 'BACKEND_OR_FIDELITY_NOT_SCREENING'; return out
    if case.fastener.starts != 1:
        out['reason'] = 'SINGLE_START_REQUIRED'; return out
    report = preflight_case(case, PreflightTarget.ANALYTICAL, material_catalog=CATALOG)
    out['preflight_findings'] = [asdict(f) for f in report.findings]
    if not report.can_proceed:
        out['reason'] = 'ANALYTICAL_PREFLIGHT_BLOCKED'; return out
    resolved = resolve_case(case, material_catalog=CATALOG)
    if resolved.case_hash != out['case_hash'] or report.case_hash != resolved.case_hash:
        raise RuntimeError('Analytical identity drift')
    joint = build_analytical_joint_input(resolved, material_catalog=CATALOG)
    result = evaluate_analytical_joint(joint)
    points = [p for p in result.envelope.points if p.preload_case is PreloadCase.NOMINAL and p.external_load_case is ExternalLoadCase.STATIC]
    if len(points) != 1 or not result.validation.passed:
        raise RuntimeError('Nominal analytical state not verified')
    state = points[0].state
    strength = result.strength
    # Evaluate nominal bearing and bulk compression at the *remaining* clamp
    # load, rather than at initial preload. This is not a local contact field.
    clamped_joint = replace(joint, loading=replace(joint.loading, preload_n=state.member_compression_force_n, external_axial_load_n=0.0))
    member = calculate_analytical_member_mechanics(clamped_joint)
    distribution = None
    if state.bolt_force_n > 0:
        thread = calculate_thread_load_distribution(joint, total_transferred_load_n=state.bolt_force_n)
        validate_thread_load_distribution(thread).require_valid()
        distribution = {'method':thread.method,'boundary_condition':thread.boundary_condition,
                        'total_transferred_load_n':thread.total_transferred_load_n,
                        'turns':[asdict(t) for t in thread.turn_loads],
                        'first_turn_load_share':thread.first_turn_load_share,
                        'maximum_turn_load_share':thread.maximum_turn_load_share,
                        'load_conservation_error_n':thread.load_conservation_error_n}
    out.update(status='ANALYTICAL_SCREENING_NOT_DESIGN_CERTIFICATION', resolution_hash=resolution_sha256(resolved),
               assessment={'material_catalog_id':CATALOG.catalog_id,'profile_id':PROFILE.profile_id,'profile_source':PROFILE.source_reference,
                   'methods':asdict(joint.methods), 'materials':[asdict(m) for m in joint.materials], 'axial_state':asdict(state),
                   'bolt_nominal_strength_reference':asdict(strength),
                   'bulk_member_compression_reference':asdict(member),
                   'elastic_thread_load_reference':distribution,
                   'analytical_identity_checks_passed':True,
                   'assumptions':['Linear elastic centered axial two-spring model','Uniform annular member compression and nominal bearing areas; not local contact pressure',
                                  'Fully threaded grip and fixed head/nut participation profile','No preload scatter or cyclic loading specified by current canonical case',
                                  'No frictional torque, shear, bending, plasticity, fatigue, or thread stripping assessment',
                                  'Nominal stress utilization is not local yield or proof of design adequacy',
                                  'Thread spring-chain load transfer is an analytical reference, not validated per-thread FEM stress']})
    # Reject non-finite quantities, including in nested records.
    json.dumps(out, allow_nan=False)
    return out


def engineering_assessment(case, *, response_session=None, owner_authorizes_research_query=False,
                           exploratory=False, trajectory=False):
    """Compose independent sources; never substitute analytical values for ROM.

    No session is needed for analytical-only operation. A supplied session must
    be the existing canonical research session, with all of its own vetoes.
    """
    if not all(type(v) is bool for v in (owner_authorizes_research_query,exploratory,trajectory)):
        raise TypeError('Expected explicit boolean query controls')
    a = analytical_assessment(case)
    rom = None
    if response_session is not None:
        from threadrom.engineering_response_canonical import CanonicalResponseSession
        if not isinstance(response_session, CanonicalResponseSession):
            raise TypeError('Expected canonical response session')
        if case.analysis.calculation_mode is not CalculationMode.ANALYTICAL:
            rom = response_session.query(case, owner_authorizes_research_query=owner_authorizes_research_query,
                                         exploratory=exploratory, trajectory=trajectory)
            if rom['case_hash'] != a['case_hash'] or rom['production_use_authorized'] is not False or rom['solver_launch_authorized'] is not False:
                raise RuntimeError('Research provider identity/authority drift')
    return {'schema':'threadrom.engineering.assessment.v1','case_hash':a['case_hash'],
            'analytical':a,'research_rom':rom,'production_use_authorized':False,
            'solver_launch_authorized':False,'design_adequacy_established':False}
