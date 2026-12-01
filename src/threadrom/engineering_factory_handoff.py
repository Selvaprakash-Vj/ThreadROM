"""Producer-facing governed closure publication and E2 terminal handoff.

Call finalize only inside the trusted factory closure producer, after its
existing full-physics recovery has returned accepted evidence. This API does
not itself recover physics, authorize a solve, or perform atlas admission.
The caller must hold the exclusive factory/admission window. Historical retry
uses an independently supplied closure pin and never recovers certificates.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from threadrom.engineering_completion import _atlas_index, _validated_closure
from threadrom.engineering_gateway import _digest, _file, _require, _sha
from threadrom.engineering_observation_registry import _check_path
from threadrom.engineering_observations import _checked_json
from threadrom.engineering_workflow import WorkflowReceipt, run_candidate_workflow
from threadrom.factory.governed_wave_closure import (
    GovernedWaveAcceptanceEvidence, build_governed_wave_closure_record,
    canonical_json_bytes, persist_governed_wave_closure, recover_governed_wave_closure,
)
from threadrom.factory.governed_wave_contract import GovernedWaveExecutionContract
from threadrom.factory.diversified_fem_physics_certificate import CERTIFICATE_FILENAME
from threadrom.factory.governed_wave_owner_authorization import load_and_verify_wave_owner_authorization

CLOSURE_DIR = 'docs/phase3_governed_wave_closure'


@dataclass(frozen=True)
class FactoryHandoffReceipt:
    closure_sha256: str
    closure_created: bool | None
    workflow: WorkflowReceipt
    solver_launch_authorized: bool = False
    atlas_admission_authorized: bool = False
    training_authorized: bool = False
    production_promotion_authorized: bool = False


def _relative(wave_id: str) -> str:
    _require(isinstance(wave_id, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', wave_id) is not None,
             'Unsupported wave identity')
    return f'{CLOSURE_DIR}/{wave_id}.wave_closure.json'


def _write_authority(quarantine, manifest):
    _require(quarantine is True and manifest is True, 'Factory handoff writes not authorized')


def resume_factory_handoff(*, repo_root: Path, registry_directory: Path,
                           wave_id: str, expected_closure_sha256: str,
                           expected_atlas_sha256: str, expected_policy_sha256: str,
                           owner_authorizes_private_quarantine_write: bool = False,
                           owner_authorizes_private_manifest_write: bool = False) -> FactoryHandoffReceipt:
    """Terminal post-wave stage; retry from a producer-issued immutable closure.

    This is also the historical replay path. It does not create a closure, run
    the legacy admission transaction, inspect unregistered response labels, or
    infer a new authority pin from the current atlas. Pending is not success.
    """
    _write_authority(owner_authorizes_private_quarantine_write, owner_authorizes_private_manifest_write)
    workflow = run_candidate_workflow(repo_root=repo_root, registry_directory=registry_directory,
        mode='completion', wave_id=wave_id, closure_relative_path=_relative(wave_id),
        expected_closure_sha256=expected_closure_sha256, expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256,
        owner_authorizes_private_quarantine_write=True, owner_authorizes_private_manifest_write=True)
    return FactoryHandoffReceipt(expected_closure_sha256, None, workflow)


def _certificate_relative(root, value):
    p = Path(value)
    if p.is_absolute():
        _require(p.is_relative_to(root), 'Factory acceptance path outside repository')
        p = p.relative_to(root)
    return p.as_posix()


def _verify_producer(root, contract, evidence, contract_sha):
    _require(isinstance(contract, GovernedWaveExecutionContract) and
             _digest(contract_sha) and contract.contract_sha256 == contract_sha,
             'Factory execution contract identity mismatch')
    _require(isinstance(evidence, GovernedWaveAcceptanceEvidence) and
             evidence.wave_id == contract.wave_id and
             evidence.authorized_case_count == contract.authorized_case_count,
             'Factory acceptance cohort mismatch')
    auth = contract.owner_authorization_path.as_posix()
    prep = contract.preparation_index_path.as_posix()
    _require(_sha(_file(root, auth)) == contract.expected_owner_authorization_sha256,
             'Factory owner authority drift')
    load_and_verify_wave_owner_authorization(repository_root=root, contract=contract)
    prepared = _checked_json(root, prep, contract.expected_preparation_index_sha256)['prepared_trials']
    _require(isinstance(prepared, list) and len(prepared) == contract.authorized_case_count,
             'Factory preparation population mismatch')
    cohort = {(r['case_id'], r['case_hash'], r['case_run_id']) for r in prepared}
    accepted = {(c.case_id, c.case_hash, c.case_run_id) for c in evidence.cases}
    _require(len(cohort) == len(accepted) == contract.authorized_case_count and cohort == accepted,
             'Factory acceptance does not match prepared cohort')
    db = _file(root, contract.factory_database_path.as_posix())
    con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, isolation_level=None)
    try:
        con.execute('PRAGMA query_only=ON')
        con.execute('PRAGMA trusted_schema=OFF')
        con.execute('BEGIN')
        jobs = con.execute('SELECT case_id, case_hash, trial_index, run_id, state, acceptance_record, lease_owner FROM fem_jobs').fetchall()
        _require(all((j[0],j[1]) in {(c[0],c[1]) for c in cohort} for j in jobs),
                 'Unexpected factory registry cohort')
        _require(not any(str(j[4]).lower() in ('prepared','running') or bool(j[6]) for j in jobs),
                 'Factory work remains executable or leased')
        rows = [j for j in jobs if str(j[4]).lower() == 'accepted']
        _require(len(rows) == contract.authorized_case_count, 'Factory accepted row count mismatch')
        by_id = {j[0]:j for j in rows}
        _require(len(by_id) == len(rows), 'Duplicate factory acceptance')
        for c in evidence.cases:
            j = by_id.get(c.case_id)
            _require(j is not None and j[:4] == (c.case_id,c.case_hash,c.trial_index,c.run_id)
                     and j[5] == c.acceptance_record and type(c.trial_index) is int
                     and 1 <= c.trial_index <= contract.maximum_trial_index,
                     'Factory accepted execution mismatch')
            relative = _certificate_relative(root, c.acceptance_record)
            expected_relative = (contract.solver_root / c.case_run_id / c.run_id / CERTIFICATE_FILENAME).as_posix()
            _require(relative == expected_relative, 'Unexpected factory certificate location')
            _require(_digest(c.certificate_sha256) and _sha(_file(root, relative)) == c.certificate_sha256,
                     'Producer certificate byte drift')
    finally:
        con.close()
    _require(_sha(_file(root, auth)) == contract.expected_owner_authorization_sha256 and
             _sha(_file(root, prep)) == contract.expected_preparation_index_sha256,
             'Factory authorities changed during handoff')


def _publish(root, record, evidence, relative):
    """Use the original canonical producer, with exclusive atomic publication.

    The historical closure directory must already exist. Never overwrite an
    existing closure; no sidecar or historical certificate is rewritten.
    """
    target = root / relative
    _check_path(target.parent, directory=True)
    _check_path(target, directory=False, missing_leaf=True)
    encoded = canonical_json_bytes(record)
    expected = hashlib.sha256(encoded).hexdigest()
    created = False
    if not target.exists():
        with tempfile.TemporaryDirectory(prefix='.handoff_', dir=target.parent) as temp:
            staged_root = Path(temp)
            staged = staged_root / relative
            actual = persist_governed_wave_closure(path=staged, record=record)
            _require(actual == expected, 'Factory closure serialization mismatch')
            _validated_closure(staged_root, relative, expected, evidence.wave_id)
            with staged.open('r+b') as stream:
                os.fsync(stream.fileno())
            try:
                os.link(staged, target)
                created = True
            except FileExistsError:
                pass
    _require(_sha(_file(root, relative)) == expected, 'Immutable factory closure conflict')
    _validated_closure(root, relative, expected, evidence.wave_id)
    recovered = recover_governed_wave_closure(path=target, expected_wave_id=evidence.wave_id,
                                               expected_evidence=evidence)
    _require(recovered == record, 'Factory closure recovery mismatch')
    return expected, created


def finalize_factory_handoff(*, repo_root: Path, registry_directory: Path,
                             contract: GovernedWaveExecutionContract,
                             expected_contract_sha256: str,
                             producer_verified_evidence: GovernedWaveAcceptanceEvidence,
                             expected_atlas_sha256: str, expected_policy_sha256: str,
                             owner_authorizes_factory_closure_write: bool = False,
                             owner_authorizes_private_quarantine_write: bool = False,
                             owner_authorizes_private_manifest_write: bool = False) -> FactoryHandoffReceipt:
    """Publish the canonical closure and automatically invoke the E2 terminal stage.

    The producer must supply actual evidence returned by its verified physics
    recovery and ensure there is no concurrent solver or admission writer.
    This trusted in-process API is not an issuer or substitute for recovery.
    A failure downstream leaves the immutable closure available for resume.
    """
    _write_authority(owner_authorizes_private_quarantine_write, owner_authorizes_private_manifest_write)
    _require(owner_authorizes_factory_closure_write is True, 'Factory closure write not authorized')
    root = Path(repo_root).resolve(strict=True)
    _require(isinstance(contract, GovernedWaveExecutionContract), 'Invalid factory contract')
    relative = _relative(contract.wave_id)
    _atlas_index(root, expected_atlas_sha256, expected_policy_sha256)
    _verify_producer(root, contract, producer_verified_evidence, expected_contract_sha256)
    record = build_governed_wave_closure_record(evidence=producer_verified_evidence,
        execution_contract_sha256=expected_contract_sha256,
        owner_authorization_sha256=contract.expected_owner_authorization_sha256,
        preparation_index_sha256=contract.expected_preparation_index_sha256)
    closure_sha, created = _publish(root, record, producer_verified_evidence, relative)
    result = resume_factory_handoff(repo_root=root, registry_directory=registry_directory,
        wave_id=contract.wave_id, expected_closure_sha256=closure_sha,
        expected_atlas_sha256=expected_atlas_sha256, expected_policy_sha256=expected_policy_sha256,
        owner_authorizes_private_quarantine_write=True, owner_authorizes_private_manifest_write=True)
    return FactoryHandoffReceipt(closure_sha, created, result.workflow)
