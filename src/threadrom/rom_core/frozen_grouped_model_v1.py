"""M5D. Deterministic freeze/replay of M5C's isolated synthetic grouped model.

This component does NOT accept uploaded/real FEM rows and confers no model,
training, certification, or deployment authority. It is an executable proof
of the model-freeze/replay mechanics that a future independently admitted
release may reuse AFTER an external governed issuer is implemented.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from threadrom.rom_core import grouped_regression_core as core
from threadrom.rom_core import synthetic_training_sandbox as fixture

SCHEMA = 'threadrom.phase4.m5d.frozen_grouped_synthetic_model.v1'
STATUS = 'SYNTHETIC_GROUPED_MODEL_ONLY_NOT_DEPLOYABLE'
SOURCE = 'internal_deterministic_synthetic_fixture_only'
EXACT_FIELDS = frozenset({
    'schema', 'status', 'source', 'target_id', 'target_unit', 'algorithm',
    'feature_names', 'means', 'scales', 'coefficients', 'selected_ridge',
    'ridge_validation_mae', 'train_count', 'validation_count',
    'reserved_synthetic_test_count_not_opened', 'train_group_count',
    'validation_group_count', 'train_input_sha256', 'validation_input_sha256',
    'replay_prediction_sha256', 'train_metrics', 'validation_metrics',
    'model_authority', 'model_deployable', 'real_fem_rows_opened',
    'dataset_admitted', 'holdout_accessed', 'training_release_issuer_present',
})

class FrozenArtifactError(ValueError):
    pass

def require(ok: bool, why: str) -> None:
    if not ok:
        raise FrozenArtifactError('M5D: ' + why)

def canonical(obj: object) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False, ensure_ascii=True) + '\n').encode('utf-8')

def digest(obj: object) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()

def adapt(rows: tuple[fixture.Sample, ...], part: str) -> tuple[core.TrainingRow, ...]:
    return tuple(core.TrainingRow(s.sample_id, s.group_id, s.features, s.value, part) for s in rows)

def prepare_fixture():
    parts = fixture.partitions(fixture.make_internal_fixture())
    train, validation = adapt(parts['train'], 'train'), adapt(parts['validation'], 'validation')
    require(len(train) == 64 and len(validation) == 16 and len(parts['synthetic_test']) == 16,
            'fixture counts drift')
    selection = core.fit_select_numeric_core(train, validation, fixture.FEATURES)
    require(selection.status == 'NUMERICAL_ONLY_NOT_AUTHORIZED_FOR_REAL_FEM'
            and selection.model.authority == 'NUMERIC_CORE_NOT_AUTHORIZATION'
            and not selection.model.model_deployable,
            'numerical core authority changed')
    return train, validation, parts, selection

def _rows_digest(rows: tuple[core.TrainingRow, ...]) -> str:
    return digest([{'row_id': r.row_id, 'group_id': r.group_id,
                    'features': list(r.feature_values), 'target_mm': r.target_mm,
                    'partition': r.partition} for r in rows])

def _replay_digest(model: core.FrozenNumericModel, train, validation) -> str:
    return digest([{'row_id': r.row_id, 'prediction_mm': model.predict_numeric(r.feature_values)}
                   for r in (*train, *validation)])

def _strict_model_from_dict(data: dict[str, Any]) -> core.FrozenNumericModel:
    require(type(data) is dict and set(data) == EXACT_FIELDS, 'artifact fields drift')
    require(data['schema'] == SCHEMA and data['status'] == STATUS and data['source'] == SOURCE,
            'artifact type/source not trusted')
    require(data['target_id'] == fixture.TARGET and data['target_unit'] == 'mm', 'target binding drift')
    require(data['algorithm'] == core.ALG and data['feature_names'] == list(fixture.FEATURES),
            'algorithm or ordered features drift')
    require(data['model_authority'] == 'NUMERIC_CORE_NOT_AUTHORIZATION'
            and data['model_deployable'] is False
            and data['real_fem_rows_opened'] == 0
            and data['dataset_admitted'] is False
            and data['holdout_accessed'] is False
            and data['training_release_issuer_present'] is False,
            'model authority or holdout status drift')
    p = len(fixture.FEATURES)
    for key, width in [('means', p), ('scales', p), ('coefficients', p + 1)]:
        vals = data[key]
        require(type(vals) is list and len(vals) == width
                and all(type(v) in (float, int) and math.isfinite(float(v)) for v in vals),
                key + ' numerical contract invalid')
    require(all(v > 0 for v in data['scales']), 'invalid scaler')
    require(type(data['selected_ridge']) in (float, int)
            and math.isfinite(data['selected_ridge']) and 0 <= data['selected_ridge'] <= 1e3,
            'ridge invalid')
    return core.FrozenNumericModel(
        fixture.FEATURES, tuple(data['means']), tuple(data['scales']),
        tuple(data['coefficients']), float(data['selected_ridge']))

def build_internal_synthetic_artifact() -> dict[str, Any]:
    train, validation, parts, selection = prepare_fixture()
    model = selection.model
    artifact: dict[str, Any] = {
        'schema': SCHEMA, 'status': STATUS, 'source': SOURCE,
        'target_id': fixture.TARGET, 'target_unit': 'mm',
        'algorithm': core.ALG, 'feature_names': list(fixture.FEATURES),
        'means': list(model.means), 'scales': list(model.scales),
        'coefficients': list(model.coefficients), 'selected_ridge': model.ridge,
        'ridge_validation_mae': [{'ridge': ridge, 'validation_mae_mm': mae}
                                for ridge, mae in selection.compared_ridges],
        'train_count': len(train), 'validation_count': len(validation),
        'reserved_synthetic_test_count_not_opened': len(parts['synthetic_test']),
        'train_group_count': len({r.group_id for r in train}),
        'validation_group_count': len({r.group_id for r in validation}),
        'train_input_sha256': _rows_digest(train),
        'validation_input_sha256': _rows_digest(validation),
        'replay_prediction_sha256': _replay_digest(model, train, validation),
        'train_metrics': selection.train_metrics,
        'validation_metrics': selection.validation_metrics,
        'model_authority': 'NUMERIC_CORE_NOT_AUTHORIZATION',
        'model_deployable': False, 'real_fem_rows_opened': 0,
        'dataset_admitted': False, 'holdout_accessed': False,
        'training_release_issuer_present': False,
    }
    require(set(artifact) == EXACT_FIELDS, 'internal manifest fields inconsistent')
    return artifact

def verify_replay_from_bytes(raw: bytes) -> dict[str, Any]:
    """Strict syntactic + entire-fixture-equivalence check, no real inference gateway."""
    require(type(raw) is bytes, 'model artifact must be byte string')
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise FrozenArtifactError('M5D: model JSON invalid') from exc
    require(type(data) is dict, 'model must be mapping')
    require(canonical(data) == raw, 'noncanonical model bytes')
    restored = _strict_model_from_dict(data)
    train, validation, parts, selection = prepare_fixture()
    expected = build_internal_synthetic_artifact()
    require(data == expected, 'synthetic artifact does not match independently rebuilt training fixture')
    require(canonical(data) == canonical(expected), 'model serialization identity mismatch')
    for r in (*train, *validation):
        original = selection.model.predict_numeric(r.feature_values)
        replay = restored.predict_numeric(r.feature_values)
        require(original == replay, 'frozen model does not replay exactly')
    require(_replay_digest(restored, train, validation) == data['replay_prediction_sha256'],
            'prediction replay commitment invalid')
    require(core.metrics(restored, train) == data['train_metrics']
            and core.metrics(restored, validation) == data['validation_metrics'],
            'score replay mismatched')
    return {'replayed_prediction_count': len(train) + len(validation),
            'max_absolute_prediction_delta_mm': 0.0,
            'selected_ridge': restored.ridge,
            'validation_mae_mm': data['validation_metrics']['mae_mm'],
            'reserved_test_rows_used_for_selection_or_replay': 0}
