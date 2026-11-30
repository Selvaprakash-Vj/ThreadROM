"""ThreadROM Phase 4 M5B: frozen synthetic-only model artifact and fixture inference.

No generic real-data fit, no real FEM inference interface, no certificate or admission.
The artifact can be recreated only from the internal deterministic M5A fixture.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

from threadrom.rom_core import synthetic_training_sandbox as sb

SCHEMA = 'threadrom.phase4.synthetic_model_artifact.v1'
STATUS = sb.STATUS
M5A_REPORT_SHA256 = '13796a59bba298138372fb620d63d1938fd88c773308146847f902def328a09c'
M5A_SOURCE_SHA256 = 'f92ddd5dff972a4abe2d5a9acf5024b2863dc85cf3acca46bfcbabd9ef3e8f1f'
MODEL_FILENAME = 'M5B_SYNTHETIC_MODEL_ARTIFACT_v1.json'


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError('M5B SYNTHETIC: ' + message)


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _exact_keys(value: object, keys: set[str], name: str) -> dict:
    require(type(value) is dict and set(value) == keys, name + ' keys changed')
    return value


def _numeric(values: object, count: int, name: str) -> tuple[float, ...]:
    require(type(values) is list and len(values) == count, name + ' vector width')
    require(all(type(v) in (float, int) and math.isfinite(float(v)) for v in values),
            name + ' nonfinite or invalid')
    return tuple(float(x) for x in values)


def _frozen_m5a(root: Path) -> dict:
    src = root / 'src/threadrom/rom_core/synthetic_training_sandbox.py'
    report = root / 'docs/phase4/M5A_SYNTHETIC_TRAINING_SANDBOX_v1.json'
    require(src.is_file() and digest(src.read_bytes()) == M5A_SOURCE_SHA256,
            'M5A source identity drift')
    require(report.is_file() and digest(report.read_bytes()) == M5A_REPORT_SHA256,
            'M5A report identity drift')
    original = json.loads(report.read_text(encoding='utf-8'))
    require(canonical(original) == report.read_bytes(), 'noncanonical M5A report')
    require(original == sb.run_internal_synthetic_demo(), 'M5A report/recomputed fixture drift')
    require(original['status'] == STATUS and original['training_authorized'] is False and
            original['dataset_admitted'] is False and original['model_deployable'] is False and
            original['governed_fem_rows'] == 0 and original['formal_da08_certificates_issued'] == 0,
            'M5A governance boundary changed')
    return original


def build_artifact(root: Path) -> dict:
    """Only internal synthetic fixture data are read for model construction."""
    report = _frozen_m5a(root)
    parts = sb.partitions(sb.make_internal_fixture())
    model = sb.fit_internal_synthetic(parts['train'])
    require(tuple(report['feature_columns']) == model.names, 'feature-column drift')
    require(tuple(report['preprocessing']['mean']) == model.means, 'mean drift')
    require(tuple(report['preprocessing']['scale']) == model.scales, 'scale drift')
    require(tuple(report['intercept_and_coefficients']) == model.weights,
            'model coefficient drift')
    require(report['training_rows_sha256'] == sb.run_internal_synthetic_demo()['training_rows_sha256'],
            'training evidence drift')
    output = {
        'schema': SCHEMA,
        'status': STATUS,
        'source': 'internal_m5a_deterministic_synthetic_fixture_only',
        'target_id': sb.TARGET,
        'feature_columns': list(model.names),
        'preprocessing': {
            'means': list(model.means),
            'scales': list(model.scales),
            'fit_partition': model.fit_partition,
        },
        'model': {
            'algorithm': 'pure_python_synthetic_ridge_linear_regression',
            'intercept_and_coefficients': list(model.weights),
            'ridge_strength': 1e-8,
        },
        'source_evidence': {
            'm5a_source_sha256': M5A_SOURCE_SHA256,
            'm5a_report_sha256': M5A_REPORT_SHA256,
            'synthetic_training_rows_sha256': report['training_rows_sha256'],
            'partition_sample_ids_sha256': sb.sha256(report['partition_sample_ids']),
        },
        'governance': {
            'model_deployable': False,
            'training_authorized': False,
            'dataset_admitted': False,
            'real_fem_rows_used': 0,
            'formal_da08_certificates_issued': 0,
            'real_holdouts_accessed': False,
            'fixture_only_prediction': True,
        },
    }
    load_artifact(canonical(output), digest(canonical(output)))
    return output


@dataclass(frozen=True)
class SyntheticArtifact:
    sha256: str
    model: sb.DemoModel
    target_id: str
    training_rows_sha256: str

    def predict_fixture_id(self, sample_id: str) -> float:
        """No external feature-vector API. Only existing internal fixture IDs."""
        require(type(sample_id) is str and sample_id.startswith('SYN_'),
                'non-synthetic fixture ID forbidden')
        matches = [s for s in sb.make_internal_fixture() if s.sample_id == sample_id]
        require(len(matches) == 1, 'unknown synthetic fixture ID')
        return self.model.predict_synthetic(matches[0].features)


def load_artifact(raw: bytes, expected_sha256: str) -> SyntheticArtifact:
    require(type(raw) is bytes and type(expected_sha256) is str and
            len(expected_sha256) == 64 and
            digest(raw) == expected_sha256,
            'artifact SHA256 mismatch')
    try:
        data = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeError) as exc:
        raise ValueError('M5B SYNTHETIC: unreadable artifact') from exc
    require(canonical(data) == raw, 'noncanonical artifact')
    _exact_keys(data, {'schema', 'status', 'source', 'target_id', 'feature_columns',
                      'preprocessing', 'model', 'source_evidence', 'governance'}, 'artifact')
    require(data['schema'] == SCHEMA and data['status'] == STATUS and
            data['source'] == 'internal_m5a_deterministic_synthetic_fixture_only' and
            data['target_id'] == sb.TARGET,
            'schema or synthetic target mismatch')
    require(type(data['feature_columns']) is list and
            tuple(data['feature_columns']) == sb.FEATURES,
            'synthetic features changed')
    pre = _exact_keys(data['preprocessing'], {'means','scales','fit_partition'}, 'preprocessing')
    mod = _exact_keys(data['model'], {'algorithm','intercept_and_coefficients','ridge_strength'}, 'model')
    evidence = _exact_keys(data['source_evidence'],
                           {'m5a_source_sha256','m5a_report_sha256',
                            'synthetic_training_rows_sha256','partition_sample_ids_sha256'}, 'evidence')
    gov = _exact_keys(data['governance'],
                      {'model_deployable','training_authorized','dataset_admitted',
                       'real_fem_rows_used','formal_da08_certificates_issued',
                       'real_holdouts_accessed','fixture_only_prediction'}, 'governance')
    require(pre['fit_partition'] == 'synthetic_train_only', 'non-synthetic scaler')
    require(mod['algorithm'] == 'pure_python_synthetic_ridge_linear_regression' and
            type(mod['ridge_strength']) is float and mod['ridge_strength'] == 1e-8,
            'unrecognized model')
    require(evidence['m5a_source_sha256'] == M5A_SOURCE_SHA256 and
            evidence['m5a_report_sha256'] == M5A_REPORT_SHA256,
            'source identity mismatch')
    require(all(type(evidence[key]) is str and len(evidence[key]) == 64 and
                all(c in '0123456789abcdef' for c in evidence[key])
                for key in ('synthetic_training_rows_sha256','partition_sample_ids_sha256')),
            'invalid source evidence')
    require(gov == {
        'model_deployable': False, 'training_authorized': False,
        'dataset_admitted': False, 'real_fem_rows_used': 0,
        'formal_da08_certificates_issued': 0, 'real_holdouts_accessed': False,
        'fixture_only_prediction': True,
    } and type(gov['real_fem_rows_used']) is int and
    type(gov['formal_da08_certificates_issued']) is int,
        'release authority forbidden')
    names = tuple(data['feature_columns'])
    means = _numeric(pre['means'], len(names), 'means')
    scales = _numeric(pre['scales'], len(names), 'scales')
    weights = _numeric(mod['intercept_and_coefficients'], len(names) + 1, 'weights')
    require(all(s > 0.0 for s in scales), 'invalid scales')
    model = sb.DemoModel(names, means, scales, weights)
    return SyntheticArtifact(expected_sha256, model, sb.TARGET,
                             evidence['synthetic_training_rows_sha256'])


def verify_exact_replay(root: Path, raw: bytes) -> dict:
    report = _frozen_m5a(root)
    expected = canonical(build_artifact(root))
    require(raw == expected, 'model artifact differs from expected internal fixture')
    frozen = load_artifact(raw, digest(raw))
    parts = sb.partitions(sb.make_internal_fixture())
    trained = sb.fit_internal_synthetic(parts['train'])
    worst_delta = 0.0
    count = 0
    for samples in parts.values():
        for sample in samples:
            from_artifact = frozen.predict_fixture_id(sample.sample_id)
            direct = trained.predict_synthetic(sample.features)
            worst_delta = max(worst_delta, abs(from_artifact - direct))
            require(from_artifact == direct, 'serialized prediction replay mismatch')
            count += 1
    require(count == 96, 'synthetic fixture population drift')
    require(frozen.training_rows_sha256 == report['training_rows_sha256'],
            'training-row evidence drift')
    require(sb.sha256(report['partition_sample_ids']) ==
            build_artifact(root)['source_evidence']['partition_sample_ids_sha256'],
            'partition-fingerprint drift')
    return {
        'fixture_predictions_verified': count,
        'max_replay_delta_mm': worst_delta,
        'artifact_sha256': frozen.sha256,
        'governed_fem_rows_used': 0,
        'deployment_authorized': False,
    }
