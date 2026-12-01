"""Synthetic case scopes exercise real DA11, resolver and calibration predictor."""
from dataclasses import replace
import json
from pathlib import Path
import pytest
from threadrom.case.resolver import resolve_case
from threadrom.engineering_gateway import ATLAS, POLICY, GatewayIntegrityError, _sha
from threadrom.engineering_preparation import MESH_ATLAS
from threadrom.engineering_warm_start import (
    CalibrationSource, PREDICTOR_POLICY, preview_warm_start,
)
from threadrom.factory.fem_calibration_knowledge import (
    FemGeometryRealizationIdentity, build_fem_calibration_feature_vector,
)
from threadrom.factory.fem_calibration_observation_store import (
    new_calibration_observation_store, register_calibration_observation,
)
from threadrom.factory.fem_calibration_trial1_predictor import Trial1PredictionSource
from threadrom.factory.geometry_mesh_reuse import GEOMETRY_GENERATION_ID
from threadrom.factory.preload_calibration_seed import derive_analytical_thermal_preload_seed_v2
from tests.unit.test_engineering_gateway import authority, write
from tests.unit.test_engineering_preparation import setup
from tests.unit.test_fem_calibration_observation_store import _observation

POLICY_BYTES = b'''[identity]
policy_id = "fixture-policy"
[neighbors]
maximum_neighbors = 4
maximum_distance = 1.0
inverse_distance_power = 2.0
[applicability]
minimum_neighbors_for_reuse = 2
require_target_preload_bracketing = true
maximum_correction_factor_relative_spread = 0.2
[correction]
minimum_factor = 0.5
maximum_factor = 2.0
'''

@pytest.fixture
def scenario(setup):
    root, base, candidate, recipe, assets, run, register = setup
    p = run()
    atlas = json.loads((root / ATLAS).read_bytes())
    second = replace(base, loading=replace(base.loading, target_preload_n=12000.0))
    r2 = resolve_case(second)
    atlas['cases'].append(dict(atlas['cases'][0], case_id='fixture-second', case_hash=r2.case_hash))
    atlas['distinct_case_count'] = 2
    asha = write(root, ATLAS, json.dumps(atlas).encode())
    psha = _sha(root / POLICY)
    msha = _sha(root / MESH_ATLAS)
    predsha = write(root, PREDICTOR_POLICY, POLICY_BYTES)
    store = new_calibration_observation_store()
    for cid, c in [('fixture-case', base), ('fixture-second', second)]:
        r = resolve_case(c)
        seed = derive_analytical_thermal_preload_seed_v2(r)
        geo = FemGeometryRealizationIdentity(GEOMETRY_GENERATION_ID, p.identity.geometry_id)
        feature = build_fem_calibration_feature_vector(r, seed, geo, 'fixture-execution')
        dat = f'simulations/staging/fixture/{cid}.dat'
        prep = f'simulations/staging/fixture/{cid}.json'
        f = c.loading.target_preload_n
        obs = replace(_observation(), case_id=cid, case_hash=r.case_hash, resolution_hash=r.resolution_hash,
                      geometry_identity=geo, execution_generation_id='fixture-execution', feature=feature,
                      target_force_n=f, under_head_force_n=f, nut_bearing_force_n=f, member_interface_force_n=f,
                      delta_temperature_c=seed.predicted_delta_temperature_c * 1.1,
                      analytical_delta_temperature_c=seed.predicted_delta_temperature_c,
                      dat_relative_path=dat, dat_sha256=write(root, dat, b'dat'),
                      preparation_relative_path=prep, preparation_sha256=write(root, prep, b'prep'))
        register_calibration_observation(store, obs)
    rel = 'docs/phase3_calibration_knowledge/fixture.json'
    scope = tuple((r['case_id'], r['case_hash']) for r in atlas['cases'])
    source = CalibrationSource(rel, write(root, rel, json.dumps(store).encode()), scope)
    args = dict(repo_root=root, case=candidate, recipe=recipe, expected_atlas_sha256=asha,
                expected_policy_sha256=psha, expected_mesh_atlas_sha256=msha,
                execution_generation_id='fixture-execution', calibration_sources=(source,),
                expected_predictor_policy_sha256=predsha)
    return root, args, source, atlas, store, base


def test_learned_interpolation(scenario):
    root, args, *_ = scenario
    before = {p.relative_to(root): _sha(p) for p in root.rglob('*') if p.is_file()}
    q = preview_warm_start(**args)
    assert q.status == 'PREDICTOR_EVALUATED'
    assert q.prediction.source is Trial1PredictionSource.OBSERVATION_NEIGHBORS
    assert q.prediction.reused_case_count == 2 and q.verified_observation_count == 2
    assert q.selected_delta_temperature_c == pytest.approx(q.preparation.analytical_delta_temperature_c * 1.1)
    assert not q.preparation_authorized and not q.solver_launch_authorized
    assert q == preview_warm_start(**args)
    assert before == {p.relative_to(root): _sha(p) for p in root.rglob('*') if p.is_file()}


def test_no_scope_never_opens_store(scenario):
    root, args, source, *_ = scenario
    (root / source.relative_path).unlink()
    (root / PREDICTOR_POLICY).unlink()
    q = preview_warm_start(**dict(args, calibration_sources=(), expected_predictor_policy_sha256=None))
    assert q.status == 'ANALYTICAL_ONLY_NO_TRUSTED_CALIBRATION_SCOPE'
    assert q.prediction is None and q.selected_delta_temperature_c == q.preparation.analytical_delta_temperature_c


def test_execution_generation_boundary(scenario):
    _, args, *_ = scenario
    q = preview_warm_start(**dict(args, execution_generation_id='other-execution'))
    assert q.prediction.source is Trial1PredictionSource.ANALYTICAL_FALLBACK


def test_existing_exact_evidence_bypasses_store(scenario):
    root, args, source, _, _, base = scenario
    (root / source.relative_path).unlink()
    q = preview_warm_start(**dict(args, case=base))
    assert q.status == 'NOT_NEEDED_OR_BLOCKED' and q.prediction is None


def test_scope_denied_before_source_read(scenario, monkeypatch):
    root, args, source, atlas, *_ = scenario
    atlas['cases'][1]['case_id'] = 'sealed-fixture-0'
    args['expected_atlas_sha256'] = write(root, ATLAS, json.dumps(atlas).encode())
    scope = tuple((r['case_id'], r['case_hash']) for r in atlas['cases'])
    args['calibration_sources'] = (replace(source, case_scope=scope),)
    orig = Path.read_bytes
    def guard(p):
        assert p != root / source.relative_path, 'Protected source read'
        return orig(p)
    monkeypatch.setattr(Path, 'read_bytes', guard)
    with pytest.raises(GatewayIntegrityError, match='not cleared'):
        preview_warm_start(**args)


def test_source_pin_drift(scenario):
    root, args, source, *_ = scenario
    (root / source.relative_path).write_text('not json')
    with pytest.raises(GatewayIntegrityError, match='source SHA drift'):
        preview_warm_start(**args)


def test_scope_mismatch(scenario):
    _, args, source, *_ = scenario
    with pytest.raises(GatewayIntegrityError, match='scope mismatch'):
        preview_warm_start(**dict(args, calibration_sources=(replace(source, case_scope=source.case_scope[:1]),)))


def test_provenance_drift(scenario):
    root, args, *_ = scenario
    (root / 'simulations/staging/fixture/fixture-case.dat').write_bytes(b'drift')
    with pytest.raises(GatewayIntegrityError, match='evidence SHA drift'):
        preview_warm_start(**args)


def test_duplicate_sources_are_idempotent_by_observation(scenario):
    root, args, source, *_ = scenario
    rel = 'docs/phase3_calibration_knowledge/copy.json'
    copy = replace(source, relative_path=rel, sha256=write(root, rel, (root / source.relative_path).read_bytes()))
    q = preview_warm_start(**dict(args, calibration_sources=(source, copy)))
    assert q.verified_source_count == 2 and q.verified_observation_count == 2


def test_policy_pin_drift(scenario):
    _, args, *_ = scenario
    with pytest.raises(GatewayIntegrityError, match='Predictor policy SHA'):
        preview_warm_start(**dict(args, expected_predictor_policy_sha256='0'*64))


def test_scope_conflict_across_sources(scenario, monkeypatch):
    root, args, source, *_ = scenario
    other = replace(source, relative_path='docs/phase3_calibration_knowledge/other.json',
                    case_scope=(('fixture-case', 'f'*64),))
    orig = Path.read_bytes
    def guard(p):
        assert p != root / source.relative_path, 'Source read before validating all scopes'
        return orig(p)
    monkeypatch.setattr(Path, 'read_bytes', guard)
    with pytest.raises(GatewayIntegrityError, match='Conflicting calibration scope'):
        preview_warm_start(**dict(args, calibration_sources=(source, other)))


def test_duplicate_run_conflict(scenario):
    root, args, source, _, store, _ = scenario
    first = next(iter(store['observations'].values()))
    first['under_head_force_n'] *= 1.1
    rel = 'docs/phase3_calibration_knowledge/conflict.json'
    other = replace(source, relative_path=rel, sha256=write(root, rel, json.dumps(store).encode()))
    from threadrom.factory.fem_calibration_observation_store import FemCalibrationObservationStoreError
    with pytest.raises(FemCalibrationObservationStoreError, match='conflicting evidence'):
        preview_warm_start(**dict(args, calibration_sources=(source, other)))
