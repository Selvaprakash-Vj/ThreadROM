"""Closure-bound, label-free input preflight for successor source-scope review.

This produces a review request, never permission to query DA11 or inspect
response labels. The original DA11 oracle and formal release ingress remain
unchanged. Caller supplies trusted successor/frozen/policy digests and
serializes against all evidence writers. Only the bound pre-solve wave plan
and preparation index are interpreted; other campaigns are not scanned.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import sys
import tempfile

from threadrom import engineering_atlas_versions as av
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_completion import _validated_closure
from threadrom.engineering_observation_registry import _database_path, _check_path
from threadrom.factory import rom_dataset_input_resolution as ir
from threadrom.factory.rom_dataset_applicability import evaluate_rom_case_applicability

SCHEMA = 'threadrom.engineering.successor_source_review_request.v1'
STATUS = 'REVIEW_REQUIRED_SOURCE_INSPECTION_BLOCKED'


@dataclass(frozen=True)
class SuccessorReview:
    sha256: str
    payload: bytes = field(repr=False)
    successor_sha256: str
    new_case_count: int
    canonical_input_count: int
    applicability_counts: tuple[tuple[str, int], ...]
    status: str = STATUS
    source_inspection_authorized: bool = False
    dataset_admission_authorized: bool = False
    training_authorized: bool = False
    production_promotion_authorized: bool = False
    solver_launch_authorized: bool = False


def _index_records(rows, *, key):
    _require(isinstance(rows, list) and all(isinstance(r,dict) for r in rows), 'Invalid pre-solve cohort')
    result = {}
    for row in rows:
        ident = key(row)
        _require(eo._nonblank(ident) and ident not in result, 'Ambiguous pre-solve identity')
        result[ident] = row
    return result


def _build(root, *, frozen_sha, successor_sha, policy_sha, pins):
    root = Path(root).resolve(strict=True)
    _require(_digest(successor_sha) and successor_sha != frozen_sha, 'Explicit successor version required')
    _require(_digest(policy_sha) and _sha(_file(root,POLICY)) == policy_sha, 'Policy SHA mismatch')
    atlas, path, lineage = av._load_parent(root, successor_sha, frozen_sha, policy_sha)
    record = eo._checked_json(root,path,successor_sha)
    parent, _, _ = av._load_parent(root,record['parent_sha256'],frozen_sha,policy_sha)
    old, *_ = av._index(parent,policy_sha)
    current, *_ = av._index(atlas,policy_sha)
    new = {cid:row for cid,row in current.items() if cid not in old}
    _require(len(new) == record['new_case_count'] > 0, 'Invalid successor review scope')
    closure_path = record['closure_relative_path']; closure_sha = record['closure_sha256']
    wave = Path(closure_path).name.removesuffix('.wave_closure.json')
    closed = _validated_closure(root,closure_path,closure_sha,wave)
    closure = eo._checked_json(root,closure_path,closure_sha)
    # This is the existing diversified design adapter, not a generic future
    # campaign decoder. Unsupported producer families fail closed.
    match = re.fullmatch(r'(TRM-DDOE-001)-(W[0-9]{2})',wave)
    _require(match is not None, 'Unsupported pre-solve input adapter')
    campaign, token = match.groups()
    prep_path = f'simulations/staging/phase3_diversified_doe/{campaign}/{token}/{token.lower()}_trial1_preparation.json'
    prep_sha = closure['preparation_index_sha256']
    prep = eo._checked_json(root,prep_path,prep_sha)
    _require(prep.get('schema') == 'threadrom.phase3_diversified_doe_wave_preparation.v1' and
             prep.get('record_status') == 'FINAL' and prep.get('campaign_id') == campaign and
             prep.get('wave_id') == wave and prep.get('factory_ready') is True and
             prep.get('solver_launched') is False and prep.get('holdouts_accessed') is False,
             'Unsupported pre-solve preparation authority')
    plan_path = f'docs/phase3_diversified_doe/waves/{wave}/wave_plan.json'
    plan_sha = prep['wave_plan_sha256']
    plan = eo._checked_json(root,plan_path,plan_sha)
    _require(plan.get('wave_id') == wave and plan.get('holdout_configurations_generated') is False and
             plan.get('policy_sha256') == pins[eo.DESIGN_POLICY], 'Wave plan authority mismatch')
    prepared = _index_records(prep['prepared_trials'],key=lambda r:r.get('case_id'))
    selected = _index_records(plan['selected_cases'],key=lambda r:r.get('proposal_id') or r.get('case_id'))
    closed_index = {c['case_id']:c for c in closed}
    _require(set(prepared) == set(selected) == set(closed_index) and
             type(prep.get('prepared_trial_count')) is int and prep['prepared_trial_count'] == len(closed),
             'Pre-solve and closure cohorts differ')
    for cid,c in closed_index.items():
        _require(eo._ident(prepared[cid]) == eo._ident(c) and selected[cid].get('case_hash') == c['case_hash'],
                 'Pre-solve identity mismatch')
    # Only the existing safe design-policy projection is parsed. The sealed
    # Production DOE policy is never parsed and no membership queries occur.
    _require(_sha(_file(root,eo.DESIGN_POLICY)) == pins[eo.DESIGN_POLICY], 'Design policy SHA mismatch')
    design, design_sha = ir._load_safe_case_policy(root)
    _require(design_sha == pins[eo.DESIGN_POLICY], 'Design projection authority mismatch')
    domain = eo._checked_json(root,eo.DOMAIN,pins[eo.DOMAIN])
    admission = eo._checked_json(root,eo.ADMISSION,pins[eo.ADMISSION])
    required = admission['canonical_sample_schema']['engineering_inputs']['minimum_semantic_fields']
    _require(tuple(required) == ir.CANONICAL_DA04_FIELDS, 'Canonical input contract mismatch')
    target = eo._checked_json(root,eo.TARGET,pins[eo.TARGET])
    _require(target['target']['source_field'] == eo.FIELD,'Target contract mismatch')
    rows, counts = [], Counter()
    for cid,row in sorted(new.items()):
        c=closed_index.get(cid)
        _require(c is not None and eo._ident(row)==eo._ident(c) and row.get('dataset_partition') is None,
                 'New case outside review scope')
        item=selected[cid]; coordinates=item.get('normalized_coordinates')
        _require(isinstance(coordinates,list) and len(coordinates)==3 and
                 all(eo._finite(x) and 0<=x<=1 for x in coordinates), 'Invalid design coordinates')
        thread=item.get('thread_designation'); material=item.get('member_material_id')
        _require(eo._nonblank(thread) and eo._nonblank(material),'Invalid design input')
        size=ir._size_for_designation(policy=design,case_id=cid,thread_designation=thread)
        case,_=ir._build_case(design,size,material,tuple(float(x) for x in coordinates))
        resolved=ir.resolve_case(case,material_catalog=ir.DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG)
        _require(resolved.case_hash == c['case_hash'], 'Canonical case reconstruction mismatch')
        values=ir._engineering_inputs_from_resolved(case_id=cid,resolved=resolved)
        _require(tuple(values) == ir.CANONICAL_DA04_FIELDS and
                 all(eo._nonblank(v) if k.endswith('_id') or k=='thread_designation' else eo._finite(v) for k,v in values.items()),
                 'Invalid canonical engineering input')
        # Campaign coordinates are not DA10 physical coordinates.
        app=evaluate_rom_case_applicability(engineering_inputs=values,supported_domain=domain)
        counts[app.decision.value]+=1
        rows.append({'case_id':cid,'case_hash':c['case_hash'],'case_run_id':c['case_run_id'],
                     'accepted_run_id':c['run_id'],'certificate_sha256':c['certificate_sha256'],
                     'engineering_inputs':values,'canonical_input_sha256':eo.digest(eo.canonical(values)),
                     'applicability':app.decision.value,'source_inspection':'NOT_AUTHORIZED'})
    authority={**pins, ATLAS:frozen_sha,POLICY:policy_sha,**dict(lineage),path:successor_sha,
               closure_path:closure_sha,prep_path:prep_sha,plan_path:plan_sha}
    for rel,sha in authority.items():
        _require(_sha(_file(root,rel))==sha,'Review authority drift')
    payload=eo.canonical({'schema':SCHEMA,'status':STATUS,'target_id':'member_shortening_v1',
                          'successor_sha256':successor_sha,'authority_pins':authority,'cases':rows,
                          'applicability_counts':dict(counts),'source_inspection_authorized':False,
                          'dataset_admission_authorized':False,'training_authorized':False,
                          'independent_source_scope_required':True})
    return SuccessorReview(eo.digest(payload),payload,successor_sha,len(new),len(rows),tuple(sorted(counts.items())))


def build_successor_review(*,repo_root:Path,expected_frozen_atlas_sha256:str,
                           expected_successor_sha256:str,expected_policy_sha256:str):
    root=Path(repo_root).resolve(strict=True)
    # Use the same frozen dependencies as E2 ingestion. No caller-supplied
    # substitute policy/target or mutable source adapter is accepted here.
    pins={**eo.TARGET_PINS,**eo.CODE_PINS}
    for rel,sha in eo.CODE_PINS.items():
        path=_file(root,rel); name=rel.removeprefix('src/').removesuffix('.py').replace('/','.')
        _require(_sha(path)==sha and Path(sys.modules[name].__file__).resolve()==path,'Admission dependency source identity drift')
    return _build(root,frozen_sha=expected_frozen_atlas_sha256,successor_sha=expected_successor_sha256,
                  policy_sha=expected_policy_sha256,pins=pins)


def publish_successor_review(*,registry_directory:Path,owner_authorizes_private_review_write:bool=False,**kwargs):
    _require(owner_authorizes_private_review_write is True,'Review publication not authorized')
    root=Path(kwargs['repo_root']).resolve(strict=True); directory=Path(registry_directory)
    _database_path(root,directory)  # path validation only; no database open
    request=build_successor_review(**kwargs)
    target=directory/f'successor_review_{request.sha256}.json'
    _check_path(target,directory=False,missing_leaf=True)
    if target.exists():
        _require(target.read_bytes()==request.payload,'Existing review request conflict')
        return request,True
    fd,tmp=tempfile.mkstemp(prefix='.review_',suffix='.tmp',dir=directory)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(request.payload); stream.flush(); os.fsync(stream.fileno())
        _require(build_successor_review(**kwargs)==request,'Review inputs changed during publication')
        existed=False
        try: os.link(tmp,target)
        except FileExistsError: existed=True
        _check_path(target,directory=False)
        _require(target.read_bytes()==request.payload,'Published review request conflict')
        return request,existed
    finally:
        Path(tmp).unlink(missing_ok=True)
