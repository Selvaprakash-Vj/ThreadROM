"""Full-case research support adapter for the existing frozen response candidate.
No solver, data admission, fit, exact-evidence replacement or production authority.
Support is restricted, not a retrained full-input model. Caller excludes writers.
"""
from dataclasses import replace
from pathlib import Path
import json
from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.contract import ThreadROMCase, AnalysisSelection
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import case_sha256
from threadrom.engineering_request import _anchor_case, _project, CATALOG, MISS, EXACT
from threadrom.engineering_gateway import ATLAS, POLICY, _file, _sha, _require, review_prediction_request
from threadrom.engineering_atlas_versions import _load_parent
from threadrom.factory.rom_dataset_input_resolution import _load_safe_case_policy
from threadrom.factory.rom_dataset_applicability import evaluate_rom_case_applicability
from threadrom import engineering_response_model as M

DOMAIN = 'docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json'
DESIGN = 'config/phase3_diversified_doe.toml'

def bind_anchors(model, templates):
    """Use only historical template candidates; prove each exact canonical hash.
    No speculative enumeration of unknown lengths, protected identities or labels.
    """
    _require(isinstance(model, M.FrozenModel), 'Expected frozen response candidate')
    templates = tuple(templates)
    _require(bool(templates) and all(isinstance(t, ThreadROMCase) for t in templates), 'Invalid templates')
    b = model._model.endpoint.base
    bound = {}; missing = []
    for r, x in zip(b.train, b.inputs):
        matches = {}
        for template in templates:
            if template.fastener.thread_designation != x['thread_designation']:
                continue
            c = _anchor_case(template, x)
            if case_sha256(c) == r.case_hash:
                _require(_project(c) == x, 'Canonical projection drift')
                matches[r.case_hash] = c
        if matches:
            bound.update(matches)
        else:
            missing.append(r.case_hash)
    return bound, tuple(missing)


def historical_templates(root, expected_design_sha256):
    """Only source-known reference and diversified size templates, no holdout construction."""
    root = Path(root).resolve(strict=True)
    path = _file(root, DESIGN)
    _require(_sha(path) == expected_design_sha256, 'Design policy digest drift')
    policy, digest = _load_safe_case_policy(root)
    _require(digest == expected_design_sha256 and _sha(path) == digest, 'Design policy changed')
    base = phase2_certification_case()
    return (base, *(replace(base, fastener=replace(base.fastener,
        thread_designation=s['designation'], bolt_length_mm=float(s['bolt_length_mm'])))
        for s in policy['size_candidates']))


class CanonicalResponseSession:
    def __init__(self, *, root, model, bindings, atlas_sha256, policy_sha256,
                 successor_sha256, domain_sha256):
        _require(isinstance(model, M.FrozenModel), 'Expected verified frozen model')
        self.root = Path(root).resolve(strict=True)
        self.model = model
        self.atlas_sha256 = atlas_sha256; self.policy_sha256 = policy_sha256
        self.successor_sha256 = successor_sha256
        self.domain_sha256 = domain_sha256
        self._pins = [(ATLAS, atlas_sha256), (POLICY, policy_sha256), (DOMAIN, domain_sha256)]
        self._check_pins()
        p = _file(self.root, DOMAIN); raw = p.read_bytes()
        _require(M.sha256(raw).hexdigest() == domain_sha256, 'Domain snapshot drift')
        self.domain = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=M.H.obj, parse_constant=M.H.bad_constant)
        atlas, _, lineage = _load_parent(self.root, successor_sha256, atlas_sha256, policy_sha256)
        self._pins.extend(lineage)
        self._check_pins()
        self._registered = frozenset(r['case_hash'] for r in atlas['cases'])
        b = model._model.endpoint.base
        self._anchors = tuple((r.case_hash, dict(x)) for r, x in zip(b.train, b.inputs))
        self._bindings = dict(bindings)
        _require(set(self._bindings) <= {h for h, _ in self._anchors}, 'Unknown binding')
        for h, x in self._anchors:
            if h in self._bindings:
                c = self._bindings[h]
                _require(case_sha256(c) == h and _project(c) == x, 'Invalid binding')

    def _check_pins(self):
        for p,h in self._pins:
            _require(_sha(_file(self.root,p)) == h, 'Canonical authority drift: '+p)

    def query(self, case, *, owner_authorizes_research_query=False,
              exploratory=False, trajectory=False):
        _require(isinstance(case, ThreadROMCase) and all(type(v) is bool for v in
            (owner_authorizes_research_query, exploratory, trajectory)), 'Invalid canonical query')
        self._check_pins()
        out = {'case_hash':case_sha256(case),'model_sha256':self.model.sha256,
               'status':'ABSTAIN','reason':None,'prediction':None,
               'prediction_preflight_target':'RESOLUTION','canonical_support_checked':False,'compatible_anchor_count':0,
               'category_anchor_count':0,'strict_canonical_support':None,
               'canonical_local_support':None,'full_input_model_fit':False,
               'prediction_interval':None,'production_use_authorized':False,
               'formal_numerical_qualification':False,'formal_training_authorized':False,
               'solver_launch_authorized':False,'promotion_authorized':False}
        def stop(reason):
            out['reason']=reason; self._check_pins(); return out
        if not owner_authorizes_research_query:
            return stop('RESEARCH_AUTHORIZATION_REQUIRED')
        if case.analysis.calculation_mode not in (CalculationMode.AUTO, CalculationMode.ROM) or case.analysis.fidelity is AnalysisFidelity.CERTIFICATION:
            return stop('BACKEND_OR_FIDELITY_NOT_RESEARCH_ROM')
        if case.loading.target_preload_n <= 0 or case.loading.external_axial_load_n != 0:
            return stop('OUTSIDE_PRELOAD_ONLY_SCOPE')
        # Check both actual request and historical default analysis identity;
        # the analysis selector must not bypass existing evidence vetoes.
        default = replace(case,analysis=AnalysisSelection())
        variants = {case_sha256(c):c for c in (case,default)}
        for h,c in variants.items():
            decision = review_prediction_request(repo_root=self.root,case=c,
                expected_atlas_sha256=self.atlas_sha256,expected_policy_sha256=self.policy_sha256,
                material_catalog=CATALOG)
            _require(decision.case_hash == h, 'Gateway identity drift')
            if decision.route not in (MISS,EXACT):
                return stop('EXISTING_GATEWAY_VETO')
            if decision.route == MISS and h in self._registered:
                return stop('SUCCESSOR_METADATA_REVIEW_REQUIRED')
        x = _project(case)
        if x is None:
            return stop('FULL_CASE_NOT_REPRESENTABLE')
        # Original member-shortening DA10 is a conservative physical scope check,
        # not a multi-response numerical qualification.
        if not evaluate_rom_case_applicability(engineering_inputs=x,supported_domain=self.domain).passed:
            return stop('ORIGINAL_PHYSICAL_SCOPE_NOT_PASSED')
        same = [(h,a) for h,a in self._anchors if all(a[k]==x[k] for k in M.L.CATS)]
        compatible = []
        for h,a in same:
            # Keep all omitted fields exactly as requested. Match original full
            # anchor identity, not just its compact projection or case category.
            if h in self._bindings and case_sha256(_anchor_case(default,a)) == h:
                compatible.append(a)
        out['category_anchor_count']=len(same);out['compatible_anchor_count']=len(compatible)
        out['canonical_support_checked']=True
        if not compatible:
            return stop('NO_FULL_CASE_COMPATIBLE_SUPPORT_ANCHOR')
        # Frozen category means, nearest neighbors and templates were built using
        # all anchors of the category. Do not query a mixed omitted-field cohort.
        if len(compatible)!=len(same):
            return stop('MIXED_OR_UNBOUND_OMITTED_FIELDS_IN_CATEGORY')
        strict=M.L.support(x,compatible);local=M.L.local_geometry_support(x,compatible,M.L.PRIMARY)
        out.update(strict_canonical_support=strict,canonical_local_support=local)
        if 'reason' in local or (not exploratory and strict not in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION')):
            return stop('OUTSIDE_CANONICAL_SUPPORT')
        result=self.model.query(x,exploratory=exploratory,trajectory=trajectory)
        _require(result['status']=='RESEARCH_PREDICTION' and result['prediction'] is not None and
                 result['production_use_authorized'] is False,'Frozen query/support discrepancy')
        self._check_pins()
        out.update(status='CANONICAL_SUPPORT_RESEARCH_PREDICTION_NOT_QUALIFIED',prediction=result['prediction'],
                   exploratory_opt_in=exploratory, source_kind=result['source_kind'],
                   response_keys=[list(k) for k in M.KEYS],
                   accuracy_scope=self.model.accuracy.get('scope', 'Retrospective research only; not a prediction interval'))
        for k in ('path_grid','endpoint_fallbacks','trajectory_fallbacks'):
            if k in result:out[k]=result[k]
        return out
