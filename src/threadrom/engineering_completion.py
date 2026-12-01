"""Closure-bound post-FEM intake for the existing governed wave family.

Only completion metadata is read here. Labels are accessed by the existing
case-cleared intake. A caller supplies trusted closure/atlas/policy pins and
must serialize this hook with FEM evidence admission. No solve or training.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_observations import _checked_json, KIND
from threadrom.engineering_observation_registry import RegistryReceipt, register_current_observations
from threadrom.factory.rom_dataset_holdout_protection import (
    HoldoutProtectionDecision, evaluate_member_shortening_holdout_protection,
)


@dataclass(frozen=True)
class CompletionReceipt:
    closure_sha256: str
    completed_case_count: int
    registry: RegistryReceipt


def _validated_closure(root, closure_relative_path, closure_sha, wave_id):
    _require(isinstance(wave_id, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', wave_id) is not None,
             'Invalid wave identity')
    _require(closure_relative_path.startswith('docs/phase3_governed_wave_closure/') and
             Path(closure_relative_path).name == wave_id + '.wave_closure.json', 'Unexpected closure path')
    closure = _checked_json(root, closure_relative_path, closure_sha)
    _require(set(closure) == {'schema','record_status','disposition','wave_id','authorized_case_count',
        'accepted_case_count','execution_contract_sha256','owner_authorization_sha256',
        'preparation_index_sha256','cases','governance'}, 'Unsupported closure envelope')
    _require(closure.get('schema') == 'threadrom.governed_wave_closure.v1' and
             closure.get('record_status') == 'FINAL' and
             closure.get('disposition') == 'GOVERNED_WAVE_FULL_PHYSICS_CLOSED' and
             closure.get('wave_id') == wave_id, 'Invalid closure authority')
    gov = closure.get('governance')
    _require(isinstance(gov, dict) and all(gov.get(k) is False for k in (
        'new_fem_authorized', 'additional_wave_authorized', 'dataset_admission_authorized',
        'holdout_access_authorized', 'artifact_retirement_authorized',
        'rotational_moment_equilibrium_certified')), 'Unexpected closure governance')
    _require(all(_digest(closure.get(k)) for k in ('execution_contract_sha256',
        'owner_authorization_sha256', 'preparation_index_sha256')), 'Missing closure provenance')
    closed = closure.get('cases')
    n = closure.get('authorized_case_count')
    _require(type(n) is int and n > 0 and type(closure.get('accepted_case_count')) is int and
             closure['accepted_case_count'] == n and isinstance(closed, list) and len(closed) == n,
             'Incomplete closure population')
    # The existing closure writer contains metadata, not response values.
    allowed = {'case_id','case_hash','case_run_id','run_id','trial_index','acceptance_record',
               'certificate_sha256','hard_gate_count','accepted_increment_count',
               'rotational_moment_equilibrium_status'}
    ids, hashes, runs = set(), set(), set()
    for c in closed:
        _require(isinstance(c, dict) and set(c) == allowed, 'Unsupported closure row contract')
        cid, ch, cr, trial = c['case_id'], c['case_hash'], c['case_run_id'], c['trial_index']
        _require(isinstance(cid,str) and bool(cid) and cid == cid.strip() and cid not in ids and
                 _digest(ch) and ch not in hashes and isinstance(cr,str) and
                 re.fullmatch(r'trm_fem_[0-9a-f]{12}',cr) is not None and cr not in runs and type(trial) is int and trial >= 1 and
                 c['run_id'] == f'{cr}_cal_{trial:02d}' and _digest(c['certificate_sha256']) and
                 isinstance(c['acceptance_record'],str) and bool(c['acceptance_record'].strip()) and
                 c['hard_gate_count'] == 13 and c['accepted_increment_count'] == 20 and
                 c['rotational_moment_equilibrium_status'] == 'not_assessed', 'Invalid closure case identity or acceptance')
        ids.add(cid); hashes.add(ch); runs.add(cr)
    return closed


def _atlas_index(root, atlas_sha, policy_sha):
    atlas = _checked_json(root, ATLAS, atlas_sha)
    _require(_digest(policy_sha) and _sha(_file(root,POLICY)) == policy_sha and
             atlas.get('schema_version') == 1 and atlas.get('atlas_name') == 'threadrom_phase3_accepted_fem_evidence' and
             atlas.get('governing_c01_policy_sha256') == policy_sha, 'Invalid atlas or policy authority')
    rows = atlas.get('cases')
    _require(isinstance(rows,list) and atlas.get('distinct_case_count') == len(rows), 'Invalid atlas count')
    index, atlas_hashes, runs = {}, set(), set()
    for row in rows:
        cid, ch = row.get('case_id'), row.get('case_hash')
        _require(isinstance(cid,str) and bool(cid) and cid not in index and _digest(ch) and ch not in atlas_hashes,
                 'Ambiguous atlas identity')
        run = row.get('case_run_id')
        _require(isinstance(run, str) and bool(run) and run not in runs, 'Ambiguous atlas run identity')
        index[cid] = row; atlas_hashes.add(ch); runs.add(run)
    return index, atlas_hashes, runs


def _scope(root, closure_relative_path, closure_sha, atlas_sha, policy_sha, wave_id):
    closed = _validated_closure(root, closure_relative_path, closure_sha, wave_id)
    index, _, _ = _atlas_index(root, atlas_sha, policy_sha)
    scope = []
    for c in closed:
        cid, ch = c['case_id'], c['case_hash']
        row = index.get(cid)
        _require(row is not None and row.get('case_hash') == ch and row.get('case_run_id') == c['case_run_id'],
                 'Completion not registered in current atlas')
        scope.append((cid,ch))
        # Never inspect evidence references for protected/partitioned cases.
        if row.get('dataset_partition') is not None:
            continue
        clearance = evaluate_member_shortening_holdout_protection(repo_root=root,
            expected_atlas_sha256=atlas_sha, expected_policy_sha256=policy_sha, case_id=cid,case_hash=ch)
        if clearance is not HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED:
            continue
        primary = [e for e in row['evidence'] if e.get('path') == row.get('primary_evidence_path')]
        _require(len(primary) == 1 and primary[0].get('kind') == KIND and
                 primary[0].get('accepted_run_id') == c['run_id'] and
                 primary[0].get('sha256') == c['certificate_sha256'],
                 'Completion certificate does not match registered primary evidence')
    for relative, expected in ((closure_relative_path,closure_sha),(ATLAS,atlas_sha),(POLICY,policy_sha)):
        _require(_sha(_file(root,relative)) == expected, 'Completion authority changed during scope resolution')
    return tuple(sorted(scope))


def register_completed_wave(*, repo_root: Path, registry_directory: Path, wave_id: str,
                            closure_relative_path: str, expected_closure_sha256: str,
                            expected_atlas_sha256: str, expected_policy_sha256: str,
                            owner_authorizes_private_quarantine_write: bool = False) -> CompletionReceipt:
    """Register only the final closure's cases after FEM atlas admission.

    Call while holding the producer's exclusive admission window; no concurrent
    atlas/closure/policy writer is supported. A failed hook may be retried without
    rerunning the solver. The receipt is metadata, not admission authority.
    """
    _require(owner_authorizes_private_quarantine_write is True,'Completion write not authorized')
    root = Path(repo_root).resolve(strict=True)
    scope = _scope(root,closure_relative_path,expected_closure_sha256,expected_atlas_sha256,
                   expected_policy_sha256,wave_id)
    receipt = register_current_observations(repo_root=root,registry_directory=registry_directory,
        expected_atlas_sha256=expected_atlas_sha256,expected_policy_sha256=expected_policy_sha256,
        owner_authorizes_private_quarantine_write=True,case_scope=scope)
    return CompletionReceipt(expected_closure_sha256,len(scope),receipt)


@dataclass(frozen=True)
class CompletionRoutingReceipt:
    closure_sha256: str
    atlas_sha256: str
    status: str
    completed_case_count: int
    registered_case_count: int
    pending_atlas_case_count: int
    registry: RegistryReceipt | None = None
    solver_launch_authorized: bool = False
    training_authorized: bool = False
    dataset_admission_authorized: bool = False


def route_completed_wave(*, repo_root: Path, registry_directory: Path, wave_id: str,
                         closure_relative_path: str, expected_closure_sha256: str,
                         expected_atlas_sha256: str, expected_policy_sha256: str,
                         owner_authorizes_private_quarantine_write: bool = False) -> CompletionRoutingReceipt:
    """Resume a final closure after atlas admission, or report a pending dependency.

    The immutable closure is the durable retry input. No atlas writes, certificate
    parsing, oracle query, or registry access occur on the pending path. Mixed
    populations wait as a whole; no partial completion transaction is committed.
    The producer must serialize calls with atlas/policy writers. An updated atlas
    pin must come from the governed admission producer, never from self-pinning.
    """
    _require(owner_authorizes_private_quarantine_write is True, 'Completion write not authorized')
    root = Path(repo_root).resolve(strict=True)
    closed = _validated_closure(root, closure_relative_path, expected_closure_sha256, wave_id)
    index, hashes, runs = _atlas_index(root, expected_atlas_sha256, expected_policy_sha256)
    registered = 0
    for case in closed:
        cid, ch, cr = case['case_id'], case['case_hash'], case['case_run_id']
        row = index.get(cid)
        if row is not None:
            _require(row.get('case_hash') == ch and row.get('case_run_id') == cr,
                     'Conflicting completion identity')
            registered += 1
        else:
            _require(ch not in hashes and cr not in runs, 'Conflicting completion identity')
    for relative, expected in ((closure_relative_path, expected_closure_sha256),
                               (ATLAS, expected_atlas_sha256), (POLICY, expected_policy_sha256)):
        _require(_sha(_file(root, relative)) == expected, 'Completion authority changed during routing')
    pending = len(closed) - registered
    if pending:
        return CompletionRoutingReceipt(expected_closure_sha256, expected_atlas_sha256,
                                        'PENDING_GOVERNED_ATLAS_ADMISSION', len(closed), registered, pending)
    receipt = register_completed_wave(repo_root=root, registry_directory=registry_directory, wave_id=wave_id,
        closure_relative_path=closure_relative_path, expected_closure_sha256=expected_closure_sha256,
        expected_atlas_sha256=expected_atlas_sha256, expected_policy_sha256=expected_policy_sha256,
        owner_authorizes_private_quarantine_write=True)
    return CompletionRoutingReceipt(expected_closure_sha256, expected_atlas_sha256,
                                    'QUARANTINE_INTAKE_PROCESSED', len(closed), registered, 0, receipt.registry)
