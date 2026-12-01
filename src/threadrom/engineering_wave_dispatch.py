"""Bounded dispatch of an already authorized four-case DOE wave.

No new DOE plan or authority is issued here. The original launch CLI enforces
its prepared registry and preflight pins. Caller must hold an exclusive project
execution/admission window (including legacy writers), and independently review
cross-campaign duplicate/holdout scope before dispatch. No automatic retry of a
solver failure. Closed-wave replay uses an independently pinned closure only.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import re
import sqlite3
import subprocess
import sys

from threadrom.engineering_gateway import ATLAS, POLICY, _require, _file, _sha, _digest
from threadrom.engineering_observations import DESIGN_POLICY, _checked_json
from threadrom.engineering_observation_registry import _database_path, _check_path
from threadrom.engineering_request import route_engineering_request
from threadrom.engineering_factory_handoff import finalize_factory_handoff, resume_factory_handoff
from threadrom.engineering_atlas_versions import _index, _load_parent, plan_successor_atlas, publish_successor_atlas
from threadrom.engineering_successor_review import publish_successor_review
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.factory.governed_wave_owner_authorization import load_and_verify_wave_owner_authorization
from threadrom.factory.governed_wave_closure import GovernedWaveExpectedCase, recover_governed_wave_acceptance_evidence
from threadrom.case.serialization import case_sha256
from threadrom.case.contract import ThreadROMCase

LAUNCHER = 'scripts/start_phase3_governed_wave_v1.py'
ENGINE_PINS = {
    LAUNCHER: 'de613558113d5f8b49bfbadbe0ba8e2b25d48ddedb1b423ae9b904f5a4351718',
    'src/threadrom/factory/governed_wave_runner.py': 'b944340afe9c94d1b2f0e503913745c11d79d285883147520bed99479bf13128',
    'src/threadrom/factory/governed_wave_runtime.py': '7c147da95c002e1f11f7c4df0bcd047cf4225e0113d23cec4f8230d265746d15',
}
PENDING = 'PENDING_GOVERNED_ATLAS_ADMISSION'


@dataclass(frozen=True)
class PreparedWaveAuthority:
    wave_id: str
    wave_sha256: str
    preparation_sha256: str
    authorization_sha256: str
    preflight_sha256: str
    registry_sha256: str


@dataclass(frozen=True)
class WaveDispatchReceipt:
    status: str
    closure_sha256: str
    completed_case_count: int
    pending_atlas_case_count: int
    successor_sha256: str | None = None
    successor_already_published: bool | None = None
    review_sha256: str | None = None
    review_already_published: bool | None = None
    applicability_counts: tuple[tuple[str,int], ...] = ()
    population_sha256: str | None = None
    solver_invoked: bool = False
    source_inspection_authorized: bool = False
    dataset_admission_authorized: bool = False
    training_authorized: bool = False
    production_promotion_authorized: bool = False


def _writes(root, directory, flags):
    _require(all(v is True for v in flags), 'Explicit private, metadata and review write authority required')
    _database_path(root, directory)


def _finish(root, directory, wave, handoff, frozen, parent, policy, *, solver_invoked):
    w = handoff.workflow
    _require(w.closure_sha256 == handoff.closure_sha256 and w.atlas_sha256 == frozen and
             w.policy_sha256 == policy and type(w.completed_case_count) is int and
             not any((w.training_authorized,w.dataset_admission_authorized,w.production_promotion_authorized,w.solver_launch_authorized)),
             'Invalid handoff receipt')
    if w.status != PENDING:
        _require(w.status == 'CANDIDATE_POPULATION_READY_TRAINING_BLOCKED' and w.pending_atlas_case_count == 0 and
                 _digest(w.population_sha256), 'Unexpected completion disposition')
        return WaveDispatchReceipt(w.status,handoff.closure_sha256,w.completed_case_count,0,
                                   population_sha256=w.population_sha256,solver_invoked=solver_invoked)
    _require(w.registry is None and w.population_sha256 is None and w.pending_atlas_case_count > 0,
             'Unexpected pending completion disposition')
    kw = dict(repo_root=root,expected_frozen_atlas_sha256=frozen,expected_parent_sha256=parent,
              expected_policy_sha256=policy,wave_id=wave,expected_closure_sha256=handoff.closure_sha256)
    # Retry using the SAME pre-wave parent, not an unrelated current tip.
    plan=plan_successor_atlas(**kw)
    _require(plan.new_case_count > 0, 'Use the original pre-wave parent for completion replay')
    snapshot, existed=publish_successor_atlas(**kw,owner_authorizes_metadata_version_write=True)
    _require(snapshot==plan and not snapshot.source_inspection_authorized and not snapshot.training_authorized,
             'Unexpected metadata publication')
    review, reviewed=publish_successor_review(repo_root=root,registry_directory=directory,
        expected_frozen_atlas_sha256=frozen,expected_successor_sha256=snapshot.sha256,
        expected_policy_sha256=policy,owner_authorizes_private_review_write=True)
    _require(review.successor_sha256 == snapshot.sha256 and review.new_case_count == snapshot.new_case_count and
             review.canonical_input_count == snapshot.new_case_count and not review.source_inspection_authorized and
             not review.training_authorized, 'Unexpected review publication')
    return WaveDispatchReceipt(review.status,handoff.closure_sha256,w.completed_case_count,w.pending_atlas_case_count,
        snapshot.sha256,existed,review.sha256,reviewed,review.applicability_counts,solver_invoked=solver_invoked)


def process_closed_wave(*,repo_root:Path,registry_directory:Path,wave_id:str,expected_closure_sha256:str,
                        expected_frozen_atlas_sha256:str,expected_parent_sha256:str,expected_policy_sha256:str,
                        owner_authorizes_private_quarantine_write:bool=False,owner_authorizes_private_manifest_write:bool=False,
                        owner_authorizes_metadata_version_write:bool=False,owner_authorizes_private_review_write:bool=False):
    """Replay from a trusted closure; never invoke a solver or physics recovery."""
    root=Path(repo_root).resolve(strict=True); directory=Path(registry_directory)
    _writes(root,directory,(owner_authorizes_private_quarantine_write,owner_authorizes_private_manifest_write,
                            owner_authorizes_metadata_version_write,owner_authorizes_private_review_write))
    result=resume_factory_handoff(repo_root=root,registry_directory=directory,wave_id=wave_id,
        expected_closure_sha256=expected_closure_sha256,expected_atlas_sha256=expected_frozen_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256,owner_authorizes_private_quarantine_write=True,
        owner_authorizes_private_manifest_write=True)
    return _finish(root,directory,wave_id,result,expected_frozen_atlas_sha256,expected_parent_sha256,
                   expected_policy_sha256,solver_invoked=False)


def _bind(root, authority, cases, frozen, parent, policy):
    _require(isinstance(authority,PreparedWaveAuthority), 'Invalid launch authority')
    match=re.fullmatch(r'(TRM-DDOE-001)-(W[0-9]{2})',authority.wave_id)
    _require(match is not None, 'Unsupported prepared wave family')
    campaign,token=match.groups()
    contract=build_governed_wave_execution_contract(campaign_id=campaign,wave_token=token,
        expected_owner_authorization_sha256=authority.authorization_sha256,
        expected_preparation_index_sha256=authority.preparation_sha256,authorized_case_count=4,
        maximum_concurrent_solver_slots=4,maximum_trial_index=6)
    closure=root/'docs/phase3_governed_wave_closure'/f'{authority.wave_id}.wave_closure.json'
    _check_path(closure,directory=False,missing_leaf=True)
    _require(not closure.exists(), 'Closed wave must use closure replay, never launch')
    auth=contract.owner_authorization_path.as_posix(); prep=contract.preparation_index_path.as_posix()
    plan=f'docs/phase3_diversified_doe/waves/{authority.wave_id}/wave_plan.json'
    preflight=f'docs/phase3_diversified_doe/waves/{authority.wave_id}/governed_execution_preflight.json'
    db=contract.factory_database_path.as_posix()
    pins={**ENGINE_PINS,auth:authority.authorization_sha256,prep:authority.preparation_sha256,
          plan:authority.wave_sha256,preflight:authority.preflight_sha256,db:authority.registry_sha256}
    for rel,sha in pins.items():
        _require(_digest(sha) and _sha(_file(root,rel))==sha,'Prepared wave authority drift: '+rel)
    approved=load_and_verify_wave_owner_authorization(repository_root=root,contract=contract)
    _require(approved.raw_payload['bound_artifacts'].get('wave_plan_sha256')==authority.wave_sha256,
             'Owner authorization not bound to exact wave plan')
    p=_checked_json(root,prep,authority.preparation_sha256); q=_checked_json(root,plan,authority.wave_sha256)
    _require(p.get('schema')=='threadrom.phase3_diversified_doe_wave_preparation.v1' and p.get('record_status')=='FINAL' and
             p.get('campaign_id')==campaign and p.get('wave_id')==authority.wave_id and p.get('wave_plan_sha256')==authority.wave_sha256 and
             p.get('factory_ready') is True and p.get('solver_launched') is False and p.get('holdouts_accessed') is False and
             p.get('prepared_trial_count')==4 and q.get('wave_id')==authority.wave_id and
             q.get('holdout_configurations_generated') is False and q.get('record_status')=='FINAL' and
             q.get('selection_status')=='FROZEN_SELECTION' and q.get('wave_size')==4 and
             q.get('initial_trial_index')==1, 'Invalid pre-solve cohort authority')
    expected=tuple(GovernedWaveExpectedCase(r['case_id'],r['case_hash'],r['case_run_id']) for r in p['prepared_trials'])
    _require(len(expected)==4 and all(len({getattr(c,k) for c in expected})==4 for k in ('case_id','case_hash','case_run_id')),
             'Invalid prepared cohort')
    selected=q['selected_cases']
    _require(len(selected)==4 and {(r.get('proposal_id') or r.get('case_id'),r['case_hash']) for r in selected}==
             {(c.case_id,c.case_hash) for c in expected}, 'Wave plan and prepared cohort differ')
    _require(isinstance(cases,tuple) and len(cases)==4 and all(isinstance(c,ThreadROMCase) for c in cases) and
             {case_sha256(c) for c in cases}=={c.case_hash for c in expected}, 'Full canonical request cohort differs from authority')
    catalog,_,lineage=_load_parent(root,parent,frozen,policy)
    ids,hashes,runs,_=_index(catalog,policy)
    _require(not any(c.case_id in ids or c.case_hash in hashes or c.case_run_id in runs for c in expected),
             'Prepared cohort overlaps registered evidence')
    design_sha=q.get('policy_sha256')
    _require(_digest(design_sha) and _sha(_file(root,DESIGN_POLICY))==design_sha,'Wave design policy SHA drift')
    pins.update({ATLAS:frozen,POLICY:policy,DESIGN_POLICY:design_sha,**dict(lineage)})
    for case in cases:
        r=route_engineering_request(repo_root=root,case=case,expected_atlas_sha256=frozen,expected_policy_sha256=policy,
            expected_successor_sha256=None if parent==frozen else parent)
        _require(r.route=='FEM_REVIEW_REQUIRED_RECIPE_NOT_SUPPLIED' and not r.solver_launch_authorized,
                 'Request does not permit prepared FEM routing')
    # Read-only cohort validation before the existing launcher independently
    # checks every pristine-job property and its preflight semantic contract.
    con=sqlite3.connect(_file(root,db).as_uri()+'?mode=ro',uri=True)
    try:
        con.execute('PRAGMA query_only=ON')
        jobs=con.execute('SELECT case_id,case_hash,trial_index,run_id,state,lease_owner FROM fem_jobs').fetchall()
    finally:con.close()
    _require(len(jobs)==4 and set(jobs)=={(c.case_id,c.case_hash,1,c.case_run_id+'_cal_01','prepared',None) for c in expected},
             'Prepared registry is not the exact pristine request cohort')
    for rel,sha in pins.items():_require(_sha(_file(root,rel))==sha,'Prepared authority changed during binding')
    return contract,expected,pins


def _launch(root,authority):
    _require(os.name=='nt' and root==Path(r'D:\ThreadROM').resolve(), 'Original launcher supports only the Windows production root')
    subprocess.run([sys.executable,'-B','-u',str(root/LAUNCHER),'--wave-id',authority.wave_id,
        '--expected-wave-sha',authority.wave_sha256,'--expected-preparation-sha',authority.preparation_sha256,
        '--expected-authorization-sha',authority.authorization_sha256,'--expected-preflight-sha',authority.preflight_sha256,
        '--expected-registry-sha',authority.registry_sha256,'--execute'],cwd=root,check=True)


def _quiescent():
    from threadrom.factory.production_doe_launch_fence import count_running_ccx
    _require(count_running_ccx()==0,'CalculiX still active; closure recovery blocked')


def dispatch_prepared_wave(*,repo_root:Path,registry_directory:Path,authority:PreparedWaveAuthority,
                           cases:tuple[ThreadROMCase,...],expected_frozen_atlas_sha256:str,expected_parent_sha256:str,
                           expected_policy_sha256:str,owner_authorizes_execution:bool=False,
                           owner_confirms_exclusive_window_and_cross_campaign_review:bool=False,
                           owner_authorizes_factory_closure_write:bool=False,owner_authorizes_private_quarantine_write:bool=False,
                           owner_authorizes_private_manifest_write:bool=False,owner_authorizes_metadata_version_write:bool=False,
                           owner_authorizes_private_review_write:bool=False):
    """Run an existing approved wave, recover producer evidence, then hand off.

    This cannot prepare a new arbitrary product case. Explicit owner confirmation
    is a caller responsibility, not independently verified source/holdout clearance.
    A failure before closure must be resolved by the original factory recovery
    procedure. Never automatically retry the launcher or infer authority pins.
    """
    root=Path(repo_root).resolve(strict=True);directory=Path(registry_directory)
    _writes(root,directory,(owner_authorizes_execution,owner_confirms_exclusive_window_and_cross_campaign_review,
        owner_authorizes_factory_closure_write,owner_authorizes_private_quarantine_write,owner_authorizes_private_manifest_write,
        owner_authorizes_metadata_version_write,owner_authorizes_private_review_write))
    contract,expected,pins=_bind(root,authority,cases,expected_frozen_atlas_sha256,expected_parent_sha256,expected_policy_sha256)
    _quiescent()
    _launch(root,authority)
    _quiescent()
    # Registry has legitimately changed. All immutable launch authorities must not.
    for rel,sha in pins.items():
        if rel!=contract.factory_database_path.as_posix():_require(_sha(_file(root,rel))==sha,'Post-execution authority drift')
    evidence=recover_governed_wave_acceptance_evidence(repo_root=root,wave_id=contract.wave_id,
        factory_database_path=root/contract.factory_database_path,expected_cases=expected)
    handoff=finalize_factory_handoff(repo_root=root,registry_directory=directory,contract=contract,
        expected_contract_sha256=contract.contract_sha256,producer_verified_evidence=evidence,
        expected_atlas_sha256=expected_frozen_atlas_sha256,expected_policy_sha256=expected_policy_sha256,
        owner_authorizes_factory_closure_write=True,owner_authorizes_private_quarantine_write=True,
        owner_authorizes_private_manifest_write=True)
    return _finish(root,directory,contract.wave_id,handoff,expected_frozen_atlas_sha256,expected_parent_sha256,
                   expected_policy_sha256,solver_invoked=True)
