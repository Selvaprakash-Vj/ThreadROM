"""Read exact, explicitly pinned owner-research evidence, not a released ROM.

Trust is in the caller's previously verified compact record digest. This is a
snapshot read, NOT fresh verification of raw solver artifacts or source pins.
No protected historical label access, archive access, training or solver work.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re

from threadrom.case.serialization import canonical_case_payload, case_sha256
from threadrom.engineering_gateway import _require, _digest
from threadrom.engineering_observations import canonical, digest, _object, _constant
from threadrom.engineering_observation_registry import _database_path, _check_path

STATUS = 'REGISTERED_OWNER_RESEARCH_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED'
DENIED = ('independent_clearance_issued','formal_numerical_qualification',
          'historical_source_inspection_authorized','holdout_access_authorized',
          'dataset_admission_authorized','training_authorized','production_promotion_authorized',
          'prospective_prediction_error_applicable','historical_physical_equivalence_search_complete')
FIELDS = ('target_clamp_force_n','actual_clamp_force_n','member_shortening_mm',
          'bolt_mechanical_extension_mm','thread_normal_force_n')

@dataclass(frozen=True)
class OwnerEvidencePin:
    case_hash: str
    sha256: str

@dataclass(frozen=True)
class OwnerEvidenceResult:
    status: str
    case_hash: str
    evidence_sha256: str
    accepted_run_id: str
    target_clamp_force_n: float
    actual_clamp_force_n: float
    member_shortening_mm: float
    bolt_mechanical_extension_mm: float
    thread_normal_force_n: float
    hard_gates_passed: int
    accepted_increment_count: int
    rotational_equilibrium: str
    certificate_sha256: str
    raw_artifacts_reverified: bool = False
    formal_numerical_qualification: bool = False
    training_authorized: bool = False
    dataset_admission_authorized: bool = False
    production_use_authorized: bool = False


def select_owner_pin(pins, case_hash):
    _require(type(pins) is tuple, 'Expected immutable owner evidence pins')
    index = {}
    for p in pins:
        _require(type(p) is OwnerEvidencePin and _digest(p.case_hash) and _digest(p.sha256)
                 and p.case_hash not in index, 'Invalid or duplicate owner evidence pin')
        index[p.case_hash] = p
    return index.get(case_hash)


def read_owner_evidence(*, root, case, directory, pin):
    """Only called after gateway vetoes and explicit research consent."""
    _require(type(pin) is OwnerEvidencePin and _digest(pin.sha256) and
             pin.case_hash == case_sha256(case), 'Owner evidence case pin mismatch')
    db = _database_path(root, Path(directory))
    path = db.parent / ('owner_research_evidence_'+pin.case_hash+'.json')
    _check_path(path, directory=False)
    pending = path.with_name(path.name+'.pending')
    _check_path(pending, directory=False, missing_leaf=True)
    _require(not pending.exists(), 'Interrupted evidence publication')
    _require(path.stat().st_size <= 100000, 'Oversized compact evidence')
    raw = path.read_bytes()
    _require(digest(raw)==pin.sha256, 'Owner evidence SHA mismatch')
    r=json.loads(raw,object_pairs_hook=_object,parse_constant=_constant)
    _require(type(r) is dict and canonical(r)==raw and
             r.get('schema')=='threadrom.engineering.owner_research_evidence.v1' and
             r.get('status')==STATUS and all(r.get(k) is False for k in DENIED), 'Invalid owner evidence scope')
    _require(r.get('case_hash')==pin.case_hash and r.get('case_id')=='OWNER-R-'+pin.case_hash[:16] and
             r.get('case')==canonical_case_payload(case) and
             digest(json.dumps(r['case'],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())==pin.case_hash,
             'Owner evidence canonical case mismatch')
    cr,run,n = (r.get(k) for k in ('case_run_id','accepted_run_id','trial_index'))
    _require(isinstance(cr,str) and re.fullmatch(r'trm_fem_[0-9a-f]{12}',cr) is not None and
             type(n) is int and 1<=n<=6 and run==f'{cr}_cal_{n:02d}', 'Invalid owner evidence run')
    _require(type(r.get('hard_gates_passed')) is int and r['hard_gates_passed']==13 and
             type(r.get('accepted_increment_count')) is int and r['accepted_increment_count']==20 and
             r.get('rotational_equilibrium')=='not_assessed', 'Invalid physics acceptance scope')
    for k in ('completion','certificate','input_binding'):
        ref=r.get(k)
        _require(type(ref) is dict and set(ref)=={'path','sha256'} and _digest(ref['sha256']) and
                 isinstance(ref['path'],str) and ref['path'].startswith('simulations/staging/'), 'Invalid evidence reference')
    vals=r.get('responses')
    _require(type(vals) is dict and set(vals)==set(FIELDS) and
             all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in vals.values()) and
             vals['target_clamp_force_n']==case.loading.target_preload_n and case.loading.external_axial_load_n==0,
             'Invalid owner evidence responses')
    return OwnerEvidenceResult(STATUS,pin.case_hash,pin.sha256,run,**vals,
        hard_gates_passed=13,accepted_increment_count=20,rotational_equilibrium=r['rotational_equilibrium'],
        certificate_sha256=r['certificate']['sha256'])
