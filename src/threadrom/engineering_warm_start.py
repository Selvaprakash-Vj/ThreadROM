"""Read-only connection to the existing calibration observation predictor.

A trusted source descriptor binds a complete case scope to exact store bytes.
It must come from the governed producer/authority, not from inspecting an
unreleased bulk store. This module does not issue such authority. Each source
may contain one or many registered cases; future producers can shard by case.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
import hashlib
import json
import math
from pathlib import Path

from threadrom.case.contract import ThreadROMCase
from threadrom.case.resolver import resolve_case
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_preparation import MeshRecipe, PreparationPreview, preview_fem_preparation
from threadrom.factory.fem_calibration_knowledge import (
    FemGeometryRealizationIdentity, build_fem_calibration_feature_vector,
)
from threadrom.factory.fem_calibration_observation_store import (
    STORE_SCHEMA, STORE_SCHEMA_VERSION, observation_from_dict, observation_id,
    new_calibration_observation_store, register_calibration_observation, calibration_observations,
)
from threadrom.factory.fem_calibration_trial1_predictor import (
    Trial1ObservationPrediction, load_trial1_observation_predictor_policy,
    predict_trial1_from_observations,
)
from threadrom.factory.geometry_mesh_reuse import GEOMETRY_GENERATION_ID
from threadrom.factory.preload_calibration_seed import derive_analytical_thermal_preload_seed_v2
from threadrom.factory.rom_dataset_holdout_protection import (
    HoldoutProtectionDecision, evaluate_member_shortening_holdout_protection,
)
from threadrom.materials.baseline_catalog import BASELINE_MATERIAL_CATALOG
from threadrom.materials.catalog import MaterialCatalog

PREDICTOR_POLICY = 'config/fem_calibration_trial1_predictor.toml'


@dataclass(frozen=True)
class CalibrationSource:
    """Externally authorized exact bytes and complete non-label case scope.

    This is an input contract, NOT an attestation generator. A caller must
    obtain these pins and scope from a trusted producer or approved authority.
    """
    relative_path: str
    sha256: str
    case_scope: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class WarmStartPreview:
    preparation: PreparationPreview
    status: str
    selected_delta_temperature_c: float | None = None
    prediction: Trial1ObservationPrediction | None = None
    verified_source_count: int = 0
    verified_observation_count: int = 0
    execution_generation_id: str | None = None
    predictor_policy_sha256: str | None = None
    source_sha256s: tuple[str, ...] = ()
    preparation_authorized: bool = False
    solver_launch_authorized: bool = False


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, 'Duplicate calibration JSON key')
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Nonfinite calibration JSON constant")


def _nonblank(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _load_cleared_sources(root, sources, atlas_sha, policy_sha):
    """Preclear the complete declared population before reading any store bytes."""
    _require(_digest(atlas_sha) and _digest(policy_sha), 'Missing authority pins')
    _require(_sha(_file(root, ATLAS)) == atlas_sha and _sha(_file(root, POLICY)) == policy_sha,
             'Authority SHA drift')
    paths, checked, id_hash, hash_id = set(), set(), {}, {}
    for source in sources:
        _require(isinstance(source, CalibrationSource) and _digest(source.sha256)
                 and isinstance(source.relative_path, str)
                 and source.relative_path.startswith('docs/phase3_calibration_knowledge/')
                 and source.relative_path.endswith('.json')
                 and source.relative_path not in paths
                 and isinstance(source.case_scope, tuple) and bool(source.case_scope),
                 'Invalid or duplicate calibration source descriptor')
        paths.add(source.relative_path)
        seen = set()
        for pair in source.case_scope:
            _require(isinstance(pair, tuple) and len(pair) == 2 and _nonblank(pair[0])
                     and _digest(pair[1]) and pair not in seen, 'Invalid or duplicate calibration scope')
            cid, chash = pair
            _require(id_hash.get(cid, chash) == chash and hash_id.get(chash, cid) == cid,
                     'Conflicting calibration scope identities')
            id_hash[cid], hash_id[chash] = chash, cid
            seen.add(pair)
            if pair not in checked:
                decision = evaluate_member_shortening_holdout_protection(
                    repo_root=root, expected_atlas_sha256=atlas_sha,
                    expected_policy_sha256=policy_sha, case_id=cid, case_hash=chash)
                _require(decision is HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,
                         'Calibration source not cleared for research')
                checked.add(pair)
    merged = new_calibration_observation_store()
    provenance = {}
    for source in sorted(sources, key=lambda x: x.relative_path):
        path = _file(root, source.relative_path)
        raw = path.read_bytes()
        _require(hashlib.sha256(raw).hexdigest() == source.sha256, 'Calibration source SHA drift')
        store = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique_object,
                           parse_constant=_reject_constant)
        _require(isinstance(store, dict) and store.get('schema') == STORE_SCHEMA
                 and store.get('schema_version') == STORE_SCHEMA_VERSION
                 and isinstance(store.get('observations'), dict), 'Invalid calibration store schema')
        rows = store['observations']
        # Do not deserialize or use unexpected records. Scope trust is an external prerequisite.
        _require(all(isinstance(row, dict) and _nonblank(row.get('case_id')) and _digest(row.get('case_hash'))
                     for row in rows.values()), 'Invalid calibration observation identity')
        actual = {(row['case_id'], row['case_hash']) for row in rows.values()}
        _require(actual == set(source.case_scope), 'Calibration source scope mismatch')
        for key, row in rows.items():
            item = observation_from_dict(row)
            _require(all(type(getattr(item.feature, f.name)) in (int, float)
                         and math.isfinite(getattr(item.feature, f.name))
                         for f in fields(item.feature) if f.name != 'compatibility'),
                     'Nonfinite or invalid calibration feature')
            _require(observation_id(item) == key, 'Calibration observation identity drift')
            _require(item.feature.compatibility.geometry_generation_id == item.geometry_identity.generation_id
                     and item.feature.compatibility.execution_generation_id == item.execution_generation_id
                     and math.isclose(item.feature.target_preload_n, item.target_force_n, rel_tol=1e-12)
                     and math.isclose(item.feature.analytical_delta_temperature_abs_c,
                                      abs(item.analytical_delta_temperature_c), rel_tol=1e-12),
                     'Calibration feature provenance mismatch')
            for relative, digest in ((item.dat_relative_path, item.dat_sha256),
                                     (item.preparation_relative_path, item.preparation_sha256)):
                _require(relative.startswith(('simulations/staging/', 'simulations/archive/'))
                         and _digest(digest) and provenance.get(relative, digest) == digest,
                         'Invalid or conflicting calibration evidence reference')
                if relative not in provenance:
                    _require(_sha(_file(root, relative)) == digest, 'Calibration evidence SHA drift')
                    provenance[relative] = digest
            register_calibration_observation(merged, item)
        _require(_sha(path) == source.sha256, 'Calibration source changed during load')
    _require(_sha(_file(root, ATLAS)) == atlas_sha and _sha(_file(root, POLICY)) == policy_sha,
             'Authority changed during calibration load')
    return calibration_observations(merged)


def preview_warm_start(*, repo_root: Path, case: ThreadROMCase, recipe: MeshRecipe,
                       expected_atlas_sha256: str, expected_policy_sha256: str,
                       expected_mesh_atlas_sha256: str,
                       execution_generation_id: str | None = None,
                       calibration_sources: tuple[CalibrationSource, ...] = (),
                       expected_predictor_policy_sha256: str | None = None,
                       material_catalog: MaterialCatalog = BASELINE_MATERIAL_CATALOG) -> WarmStartPreview:
    """Use canonical preparation and existing Trial-1 predictor, never launch.

    No trusted sources means explicit analytical fallback, not an evaluation of
    learned knowledge. Integrity failures propagate; they are not masked as
    analytical fallback. Existing exact evidence/blocked requests short circuit.
    """
    root = Path(repo_root).resolve(strict=True)
    preparation = preview_fem_preparation(
        repo_root=root, case=case, recipe=recipe, expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256, expected_mesh_atlas_sha256=expected_mesh_atlas_sha256,
        material_catalog=material_catalog)
    if preparation.identity is None:
        return WarmStartPreview(preparation, 'NOT_NEEDED_OR_BLOCKED')
    delta = preparation.analytical_delta_temperature_c
    if not calibration_sources:
        return WarmStartPreview(preparation, 'ANALYTICAL_ONLY_NO_TRUSTED_CALIBRATION_SCOPE', delta)
    _require(_nonblank(execution_generation_id) and _digest(expected_predictor_policy_sha256),
             'Explicit execution generation and predictor policy pin required')
    policy_path = _file(root, PREDICTOR_POLICY)
    _require(_sha(policy_path) == expected_predictor_policy_sha256, 'Predictor policy SHA drift')
    policy = load_trial1_observation_predictor_policy(policy_path)
    observations = _load_cleared_sources(root, calibration_sources, expected_atlas_sha256, expected_policy_sha256)
    resolved = resolve_case(case, material_catalog=material_catalog)
    _require(resolved.case_hash == preparation.gateway.case_hash and
             resolution_sha256(resolved) == preparation.gateway.resolution_hash, 'Warm-start case identity drift')
    seed = derive_analytical_thermal_preload_seed_v2(resolved, material_catalog=material_catalog)
    _require(seed.predicted_delta_temperature_c == delta, 'Warm-start analytical seed drift')
    feature = build_fem_calibration_feature_vector(resolved, seed, FemGeometryRealizationIdentity(
        GEOMETRY_GENERATION_ID, preparation.identity.geometry_id), execution_generation_id)
    prediction = predict_trial1_from_observations(
        target_case_hash=resolved.case_hash, target_resolution_hash=resolved.resolution_hash,
        target_feature=feature, analytical_delta_temperature_c=delta, observations=observations, policy=policy)
    _require(math.isfinite(prediction.predicted_delta_temperature_c) and prediction.predicted_delta_temperature_c < 0,
             'Nonphysical learned seed')
    _require(_sha(policy_path) == expected_predictor_policy_sha256 and
             _sha(_file(root, ATLAS)) == expected_atlas_sha256 and
             _sha(_file(root, POLICY)) == expected_policy_sha256,
             'Authority changed during warm-start evaluation')
    return WarmStartPreview(preparation, 'PREDICTOR_EVALUATED', prediction.predicted_delta_temperature_c,
                            prediction, len(calibration_sources), len(observations), execution_generation_id,
                            expected_predictor_policy_sha256,
                            tuple(sorted(s.sha256 for s in calibration_sources)))
