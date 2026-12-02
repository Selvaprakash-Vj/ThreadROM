"""One read-only product-case route into the frozen research ROM or FEM preparation.

No arbitrary solver launch, new source clearance, fit, or production prediction.
Caller serializes against evidence/model writers. The successor is metadata only.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import importlib.util
import math
from pathlib import Path

from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.contract import ThreadROMCase, AnalysisSelection
from threadrom.case.resolver import resolve_case
from threadrom.case.serialization import case_sha256
from threadrom.engineering_gateway import ATLAS, POLICY, GatewayDecision, _file, _require, _sha, plan_fem_request
from threadrom.engineering_atlas_versions import _load_parent
from threadrom.engineering_warm_start import CalibrationSource, WarmStartPreview, preview_warm_start
from threadrom.engineering_preparation import MeshRecipe
from threadrom.engineering_owner_evidence import OwnerEvidencePin, OwnerEvidenceResult, select_owner_pin, read_owner_evidence
from threadrom.factory.rom_dataset_input_resolution import CANONICAL_DA04_FIELDS, _engineering_inputs_from_resolved
from threadrom.materials.diversified_candidate_catalog import DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG

M5O = 'scripts/threadrom_phase4_m5o_research_query_interface_v1.py'
M5O_SHA = 'e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79'
M5N = 'scripts/threadrom_phase4_m5n_local_support_research_v1.py'
M5N_SHA = '48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009'
CATALOG = DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG
MISS = 'NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED'
EXACT = 'EXACT_REGISTERED_EVIDENCE_VERIFIED_FOR_REVIEW'


@dataclass(frozen=True)
class ResearchResult:
    status: str
    reason: str | None = None
    member_shortening_mm: float | None = None
    support: str | None = None
    compatible_anchor_count: int = 0
    model_sha256: str | None = None
    prediction_interval: None = None
    production_use_authorized: bool = False


@dataclass(frozen=True)
class EngineeringRequestResult:
    route: str
    case_hash: str
    gateway: GatewayDecision | None = None
    research: ResearchResult | None = None
    warm_start: WarmStartPreview | None = None
    successor_sha256: str | None = None
    evidence_search_complete: bool = False
    solver_launch_authorized: bool = False
    preparation_authorized: bool = False
    training_authorized: bool = False
    production_prediction_authorized: bool = False
    owner_evidence: OwnerEvidenceResult | None = None


def _project(case):
    # The canonical projection assumes common diameters. Never silently average
    # or discard unequal member geometry, even within the old adapter tolerance.
    if len(case.members.layers) != 2:
        return None
    a, b = case.members.layers
    if (a.outer_diameter_mm != b.outer_diameter_mm or
            a.clearance_hole_diameter_mm != b.clearance_hole_diameter_mm):
        return None
    return _engineering_inputs_from_resolved(case_id='request', resolved=resolve_case(case, material_catalog=CATALOG))


def _anchor_case(case, x):
    """Change exactly the represented fields; preserve EVERY omitted field."""
    a, b = case.members.layers
    def layer(old, side):
        return replace(old, material_id=x[f'{side}_member_material_id'],
                       thickness_mm=x[f'{side}_member_thickness_mm'],
                       outer_diameter_mm=x['member_outer_diameter_mm'],
                       clearance_hole_diameter_mm=x['member_clearance_hole_diameter_mm'])
    return replace(case, fastener=replace(case.fastener, thread_designation=x['thread_designation'],
                   bolt_material_id=x['bolt_material_id'], nut_material_id=x['nut_material_id']),
                   members=replace(case.members, layers=(layer(a, 'head'), layer(b, 'nut'))),
                   interfaces=replace(case.interfaces, **{k:x[k] for k in CANONICAL_DA04_FIELDS if 'friction_coefficient' in k}),
                   loading=replace(case.loading, target_preload_n=x['target_preload_n'], external_axial_load_n=x['external_axial_load_n']))


def _load_research(root):
    # Reuse the exact existing owner-authorized research reader, not a second fit.
    path = _file(root, M5O)
    _require(_sha(path)==M5O_SHA and _sha(_file(root,M5N))==M5N_SHA, 'Research script SHA drift')
    spec = importlib.util.spec_from_file_location('threadrom_e1_pinned_m5o', path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    n = m.module()
    model, anchors, evaluate, _ = m.authorize_and_load(root,n,True)
    snapshot = n.load(root,n.INPUT)
    return m,n,model,anchors,evaluate,snapshot


def _compatible_prediction(case, x, m, n, model, anchors, evaluate, snapshot):
    # The original M5O reader has already renewed clearance on every PASS row.
    # Verify a support anchor against the canonical hash, not just its 15 fields.
    rows = [r for r in snapshot['rows'] if r['da10_replay']=='PASS']
    compatible = []
    for anchor in anchors:
        if any(anchor[k]!=x[k] for k in n.CATS):
            continue
        reconstructed = _anchor_case(case,anchor)
        # Backend preference is part of the historical case hash but is not a
        # physical ROM input. Permit only the known default historical analysis
        # selection as an alternative, without changing any physical field.
        hashes = {case_sha256(reconstructed), case_sha256(replace(reconstructed,analysis=AnalysisSelection()))}
        if any(r['case_hash'] in hashes and n.compact(r['engineering_inputs'])==anchor for r in rows):
            compatible.append(anchor)
    if not compatible:
        return ResearchResult('ABSTAIN','NO_FULL_CASE_COMPATIBLE_SUPPORT_ANCHOR')
    p = m.predict_query(n,x,model,compatible,evaluate,False)
    if p['status']=='ABSTAIN':
        return ResearchResult('ABSTAIN',p['reason'],compatible_anchor_count=len(compatible))
    y=p.get('member_shortening_mm')
    _require(p['status']=='RESEARCH_PREDICTION_NOT_DEPLOYABLE' and p['mode']=='STRICT_RESEARCH' and
             p['support'] in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') and type(y) in (float,int) and math.isfinite(y) and y>0 and
             p['production_use_authorized'] is False and p['prediction_interval'] is None, 'Unexpected research result')
    return ResearchResult(p['status'],member_shortening_mm=y,support=p['support'],compatible_anchor_count=len(compatible),model_sha256=n.FIT_HASH)


def _research(root,case,atlas_sha,policy_sha):
    x=_project(case)
    if x is None:
        return ResearchResult('ABSTAIN','FULL_CASE_NOT_REPRESENTABLE')
    # Explicitly require the original pinned research authority before loading.
    _require(atlas_sha=='2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515' and
             policy_sha=='43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1', 'Research snapshot mismatch')
    m,n,model,anchors,evaluate,snapshot = _load_research(root)
    result=_compatible_prediction(case,x,m,n,model,anchors,evaluate,snapshot)
    for rel,sha in {**n.PINS,n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:m.N_SHA,M5O:M5O_SHA,M5N:M5N_SHA}.items():
        _require(_sha(_file(root,rel))==sha,'Research authority changed during query')
    return result


def route_engineering_request(*,repo_root:Path,case:ThreadROMCase,expected_atlas_sha256:str,
                              expected_policy_sha256:str,expected_successor_sha256:str|None=None,
                              owner_authorizes_research_query:bool=False,recipe:MeshRecipe|None=None,
                              expected_mesh_atlas_sha256:str|None=None, execution_generation_id:str|None=None,
                              calibration_sources:tuple[CalibrationSource,...]=(),
                              expected_predictor_policy_sha256:str|None=None,
                              owner_evidence_pins:tuple[OwnerEvidencePin,...]=(),
                              owner_evidence_directory:Path|None=None) -> EngineeringRequestResult:
    """Respect explicit backend intent. Strict research is opt-in; FEM is preview only.

    Compatible anchor hashes restrict support, not the frozen training population.
    A miss is not proof of no evidence. The successor cannot grant DA11 clearance.
    """
    _require(isinstance(case,ThreadROMCase) and type(owner_authorizes_research_query) is bool,'Invalid request')
    _require(isinstance(case.analysis.calculation_mode,CalculationMode) and isinstance(case.analysis.fidelity,AnalysisFidelity),'Invalid analysis selection')
    pin=select_owner_pin(owner_evidence_pins,case_sha256(case))
    if pin is not None:
        _require(owner_evidence_directory is not None and expected_successor_sha256 is not None,
                 "Owner evidence requires explicit private directory and successor snapshot")
    root=Path(repo_root).resolve(strict=True)
    mode=case.analysis.calculation_mode
    if mode is CalculationMode.ANALYTICAL:
        return EngineeringRequestResult('ANALYTICAL_BACKEND_NOT_ROUTED',case_sha256(case))
    gateway=plan_fem_request(repo_root=root,case=case,expected_atlas_sha256=expected_atlas_sha256,
                             expected_policy_sha256=expected_policy_sha256,material_catalog=CATALOG)
    research=None; warm=None; successor=None; lineage=[]; owner_evidence=None
    def done(route):
        if gateway.route!='FEM_PREFLIGHT_BLOCKED':
            _require(_sha(_file(root,ATLAS))==expected_atlas_sha256 and _sha(_file(root,POLICY))==expected_policy_sha256,'Request authority changed')
        for rel,sha in lineage:
            _require(_sha(_file(root,rel))==sha,'Successor authority changed during request')
        return EngineeringRequestResult(route,gateway.case_hash,gateway,research,warm,successor,owner_evidence=owner_evidence)
    if gateway.route not in (MISS,EXACT):
        return done(gateway.route)
    if expected_successor_sha256 is not None:
        atlas,path,lineage=_load_parent(root,expected_successor_sha256,expected_atlas_sha256,expected_policy_sha256)
        for rel,sha in lineage:
            _require(_sha(_file(root,rel))==sha,'Successor authority changed')
        successor=expected_successor_sha256
        if gateway.route==MISS and any(r['case_hash']==gateway.case_hash for r in atlas['cases']):
            return done('SUCCESSOR_METADATA_REVIEW_REQUIRED')
    # No bypass of original catalog/holdout vetoes or successor metadata review.
    # Only the exact registered canonical case, not an inferred physical alias.
    if pin is not None and gateway.route==MISS and mode in (CalculationMode.AUTO,CalculationMode.FEM) and case.analysis.fidelity is not AnalysisFidelity.CERTIFICATION:
        if not owner_authorizes_research_query:
            return done('OWNER_RESEARCH_EVIDENCE_AUTHORIZATION_REQUIRED')
        owner_evidence=read_owner_evidence(root=root,case=case,directory=owner_evidence_directory,pin=pin)
        return done('EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED')
    if mode is not CalculationMode.FEM and owner_authorizes_research_query and case.analysis.fidelity is not AnalysisFidelity.CERTIFICATION:
        research=_research(root,case,expected_atlas_sha256,expected_policy_sha256)
        if research.status!='ABSTAIN':
            return done('STRICT_RESEARCH_PREDICTION_NOT_DEPLOYABLE')
    if gateway.route==EXACT:
        return done(EXACT)
    if mode is CalculationMode.ROM:
        if case.analysis.fidelity is AnalysisFidelity.CERTIFICATION:
            return done('ROM_CERTIFICATION_NOT_AUTHORIZED')
        return done('ROM_RESEARCH_ABSTAINED' if research else 'ROM_RESEARCH_AUTHORIZATION_REQUIRED')
    if recipe is None:
        return done('FEM_REVIEW_REQUIRED_RECIPE_NOT_SUPPLIED')
    warm=preview_warm_start(repo_root=root,case=case,recipe=recipe,expected_atlas_sha256=expected_atlas_sha256,
                            expected_policy_sha256=expected_policy_sha256,expected_mesh_atlas_sha256=expected_mesh_atlas_sha256,
                            execution_generation_id=execution_generation_id,calibration_sources=calibration_sources,
                            expected_predictor_policy_sha256=expected_predictor_policy_sha256,material_catalog=CATALOG)
    _require(warm.preparation.gateway==gateway and warm.preparation.identity is not None,'Preparation routing drift')
    return done('FEM_PREPARATION_REVIEW_REQUIRED')
