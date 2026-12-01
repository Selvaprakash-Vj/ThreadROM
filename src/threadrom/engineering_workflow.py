"""Resumable completion-to-candidate workflow, with no training authority.

The producer must serialize calls with atlas/policy and registry writers.
The immutable closure and producer-issued pins are the retry input. Each
stage commits independently; replay after a publication failure is safe.
Full reconciliation is an explicit bootstrap/recovery operation, not a
substitute for governed atlas admission. No real model fitting or switching.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from threadrom.engineering_completion import route_completed_wave
from threadrom.engineering_dataset import publish_candidate_population
from threadrom.engineering_gateway import _require
from threadrom.engineering_observation_registry import (
    RegistryReceipt, register_current_observations,
)


@dataclass(frozen=True)
class WorkflowReceipt:
    status: str
    atlas_sha256: str
    policy_sha256: str
    closure_sha256: str | None = None
    completed_case_count: int | None = None
    pending_atlas_case_count: int = 0
    registry: RegistryReceipt | None = None
    population_sha256: str | None = None
    population_observation_count: int | None = None
    geometry_group_count: int | None = None
    population_already_published: bool | None = None
    formal_training_boundary: str = 'BLOCKED'
    training_authorized: bool = False
    dataset_admission_authorized: bool = False
    production_promotion_authorized: bool = False
    solver_launch_authorized: bool = False


def run_candidate_workflow(*, repo_root: Path, registry_directory: Path,
                           expected_atlas_sha256: str, expected_policy_sha256: str,
                           mode: str, wave_id: str | None = None,
                           closure_relative_path: str | None = None,
                           expected_closure_sha256: str | None = None,
                           owner_authorizes_private_quarantine_write: bool = False,
                           owner_authorizes_private_manifest_write: bool = False) -> WorkflowReceipt:
    """Route completion, register observations and publish current population.

    In completion mode only the completed cases are registered. Publication
    revalidates the full supported population; if another fresh observation
    is unregistered, publication fails and the committed intake is retained.
    Explicit reconciliation mode can recover such gaps. Pending closure mode
    never opens the registry or publishes a population. Neither mode trains.
    """
    _require(owner_authorizes_private_quarantine_write is True and
             owner_authorizes_private_manifest_write is True, 'Workflow writes not authorized')
    _require(mode in ('completion', 'reconcile'), 'Unknown workflow mode')
    common = dict(repo_root=repo_root, registry_directory=registry_directory,
                  expected_atlas_sha256=expected_atlas_sha256,
                  expected_policy_sha256=expected_policy_sha256)
    closure_args = (wave_id, closure_relative_path, expected_closure_sha256)
    completed = None
    if mode == 'completion':
        _require(all(isinstance(v, str) and bool(v.strip()) for v in closure_args),
                 'Completion requires all closure arguments')
        result = route_completed_wave(**common, wave_id=wave_id,
            closure_relative_path=closure_relative_path,
            expected_closure_sha256=expected_closure_sha256,
            owner_authorizes_private_quarantine_write=True)
        completed = result.completed_case_count
        if result.pending_atlas_case_count:
            _require(result.status == 'PENDING_GOVERNED_ATLAS_ADMISSION' and result.registry is None,
                     'Unexpected pending completion receipt')
            return WorkflowReceipt(result.status, expected_atlas_sha256, expected_policy_sha256,
                expected_closure_sha256, completed, result.pending_atlas_case_count)
        _require(result.status == 'QUARANTINE_INTAKE_PROCESSED' and result.registry is not None,
                 'Unexpected completion receipt')
        registry = result.registry
    else:
        _require(all(v is None for v in closure_args), 'Reconciliation does not accept closure arguments')
        registry = register_current_observations(**common, owner_authorizes_private_quarantine_write=True)
    _require(not registry.training_authorized and not registry.dataset_admission_authorized,
             'Unexpected registry authority')
    # Deliberately do not invoke the formal ingress, even as a probe. A future
    # issuer implementation must not silently change this workflow's authority.
    population, existed = publish_candidate_population(**common,
        owner_authorizes_private_manifest_write=True)
    _require(population.status == 'QUARANTINED_NOT_ADMITTED' and
             not population.training_authorized and not population.dataset_admission_authorized
             and not population.partitions_assigned, 'Unexpected population authority')
    _require(population.registry_unique_count == registry.unique_observations,
             'Registry changed during workflow')
    return WorkflowReceipt('CANDIDATE_POPULATION_READY_TRAINING_BLOCKED',
        expected_atlas_sha256, expected_policy_sha256, expected_closure_sha256,
        completed, registry=registry, population_sha256=population.sha256,
        population_observation_count=population.observation_count,
        geometry_group_count=population.geometry_group_count, population_already_published=existed)
