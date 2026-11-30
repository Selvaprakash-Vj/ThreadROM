"""M5C isolated synthetic-only exercise of the future grouped numerical core.

Does not open FEM datasets/DA11, certify any FEM, issue release authority or
train a production model. This script refuses to accept a data-file argument.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from threadrom.rom_core import grouped_regression_core as g
from threadrom.rom_core import synthetic_training_sandbox as sb
from threadrom.rom_v1 import dataset_boundary as db
from threadrom.rom_v1 import member_shortening_training_gate as gate

ANCHORS = {
    'docs/phase4/M4Z_C04_THREE_SENTINEL_EXPLORATORY_NUMERICAL_CLOSURE_v1.json': '4988f4e2de147572ff6f1c2e9150a6225cd17d4c76b2f538f8695e0b7e5731d8',
    'docs/phase4/M4AA_C04_DA08_V2_INDEPENDENT_METHOD_REVIEW_PACKET_v1.json': '1bb66b25b8f6ef3342f21aa25b7c610ee720fa49e34e651ed420aee7821c3d6b',
    'docs/phase4/M5A_SYNTHETIC_TRAINING_SANDBOX_v1.json': '13796a59bba298138372fb620d63d1938fd88c773308146847f902def328a09c',
    'docs/phase4/M5B_SYNTHETIC_MODEL_ARTIFACT_v1.json': '17319f134427e72ec2d1eb14edcbf5b09ba1bdf698750ae073b9a5d3e505149d',
}
REPORT = 'docs/phase4/M5C_GROUPED_TRAINING_CORE_v1.json'


def need(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError('STOP: ' + message)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + '\n').encode('utf-8')


def get_internal_demo():
    part = sb.partitions(sb.make_internal_fixture())
    def adapt(rows, label):
        return tuple(g.TrainingRow(r.sample_id, r.group_id, r.features, r.value, label)
                     for r in rows)
    train, validation = adapt(part['train'], 'train'), adapt(part['validation'], 'validation')
    selection = g.fit_select_numeric_core(train, validation, sb.FEATURES)
    need(selection.train_count == 64 and selection.validation_count == 16,
         'synthetic grouping drift')
    need(not selection.model.model_deployable and
         selection.model.authority == 'NUMERIC_CORE_NOT_AUTHORIZATION',
         'model authority drift')
    need(len(part['synthetic_test']) == 16, 'synthetic reserved test drift')
    snapshot = db.QuarantinedSnapshot(db.SNAPSHOT_SCHEMA, (), (), 'a'*64,
                                      admitted=True, training_allowed=True)
    try:
        gate.require_authoritative_release(snapshot)
    except gate.GovernedTrainingBlocked:
        blocked = True
    else:
        blocked = False
    need(blocked, 'candidate training gate unexpectedly opened')
    return {
        'schema': 'threadrom.phase4.m5c.grouped_training_core.v1',
        'status': 'SYNTHETIC_NUMERIC_ENGINE_VERIFIED_REAL_TRAINING_BLOCKED',
        'target': 'synthetic_fixture_member_shortening_mm',
        'numeric_algorithm': g.ALG,
        'synthetic_train_count': selection.train_count,
        'synthetic_validation_count': selection.validation_count,
        'synthetic_reserved_test_count_not_opened_for_selection': len(part['synthetic_test']),
        'training_group_count': len({r.group_id for r in train}),
        'validation_group_count': len({r.group_id for r in validation}),
        'hyperparameter_selection_only_on_validation': True,
        'training_scaler_fit_only_on_training': True,
        'selected_ridge': selection.model.ridge,
        'train_metrics': selection.train_metrics,
        'validation_metrics': selection.validation_metrics,
        'candidate_ridge_validation_mae': [{'ridge': ridge, 'mae_mm': mae}
                                            for ridge, mae in selection.compared_ridges],
        'authentic_real_fem_rows_opened': 0,
        'formal_da08_certificates_issued': 0,
        'admitted_real_fem_rows': 0,
        'sealed_holdouts_accessed': False,
        'real_fem_training_authorized': False,
        'model_deployable': False,
        'independent_release_issuer_present': False,
        'quarantined_candidate_release_rejected': True,
        'source_evidence_sha256': ANCHORS.copy(),
        'scope_note': 'Numerical regression core only; no real FEM data is imported or admitted.'
    }


def verify_pins(root: Path):
    for rel, expected in ANCHORS.items():
        p = root / rel
        need(p.is_file() and sha(p.read_bytes()) == expected,
             'pinned prerequisite absent or changed: ' + rel)
        print('PASS: existing prerequisite SHA pinned:', rel)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',required=True)
    args=ap.parse_args()
    root=Path(args.root).resolve(strict=True)
    need((root/'src/threadrom/rom_v1/dataset_boundary.py').is_file(), 'M1A dataset boundary missing')
    verify_pins(root)
    report=get_internal_demo()
    out=root/REPORT
    raw=canonical(report)
    pin=sha(raw)
    side=out.with_suffix(out.suffix+'.sha256')
    if out.exists() or side.exists():
        need(out.is_file() and side.is_file() and
             out.read_bytes()==raw and side.read_text(encoding='ascii')==pin+'\n',
             'conflicting/missing M5C report or sidecar; no rewrite')
        print('PASS: identical existing M5C evidence retained')
    else:
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('xb') as f: f.write(raw)
        with side.open('x',encoding='ascii',newline='\n') as f: f.write(pin+'\n')
        print('CREATED:', REPORT)
    print('M5C: 64/16 grouped synthetic train/validation; 16 reserved synthetic test rows not used for selection')
    print('M5C: selected ridge:', report['selected_ridge'])
    print('M5C: validation MAE (synthetic only): %.9f mm' % report['validation_metrics']['mae_mm'])
    print('SHA256:',pin)
    print('PASS: candidate training authority blocked, no real data, no sealed holdout, no solver, no deployment')

if __name__=='__main__':
    main()
