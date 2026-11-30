"""M5D: pin, freeze, replay grouped SYNTHETIC-only numeric model; evidence create-once.

No FEM, DA11 queries, real training release, numerical certification, blind opening,
or model deployment. The real-FEM training ingress remains denied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from threadrom.rom_core import frozen_grouped_model_v1 as model
from threadrom.rom_v1 import independent_release_ingress_v1 as ingress

ANCHORS = {
    'docs/phase4/M4Z_C04_THREE_SENTINEL_EXPLORATORY_NUMERICAL_CLOSURE_v1.json': '4988f4e2de147572ff6f1c2e9150a6225cd17d4c76b2f538f8695e0b7e5731d8',
    'docs/phase4/M4AA_C04_DA08_V2_INDEPENDENT_METHOD_REVIEW_PACKET_v1.json': '1bb66b25b8f6ef3342f21aa25b7c610ee720fa49e34e651ed420aee7821c3d6b',
    'docs/phase4/M5A_SYNTHETIC_TRAINING_SANDBOX_v1.json': '13796a59bba298138372fb620d63d1938fd88c773308146847f902def328a09c',
    'docs/phase4/M5B_SYNTHETIC_MODEL_ARTIFACT_v1.json': '17319f134427e72ec2d1eb14edcbf5b09ba1bdf698750ae073b9a5d3e505149d',
    'docs/phase4/M5C_GROUPED_TRAINING_CORE_v1.json': 'eb9b334fe0252969aa15e21184520a5a4e64e483b71df4c677f424ad1b8d517a',
    'src/threadrom/rom_v1/dataset_boundary.py': 'e1af1097721532bbf208891ac276c2551fdb0cb713ee33d93b4eb815c6609d8d',
    'src/threadrom/rom_core/synthetic_training_sandbox.py': 'f92ddd5dff972a4abe2d5a9acf5024b2863dc85cf3acca46bfcbabd9ef3e8f1f',
    'src/threadrom/rom_core/grouped_regression_core.py': '48ed8957673b6fcdcb9ee255e65b5996c731323b63beb8c055e991ba969c50c3',
    'src/threadrom/rom_v1/member_shortening_training_gate.py': 'b4e32a6633c078d595471a63b978473bcc69d10f06bb9def1df53b786583228f',
}
ARTIFACT = 'docs/phase4/M5D_GROUPED_SYNTHETIC_FROZEN_MODEL_v1.json'
REPORT = 'docs/phase4/M5D_REAL_TRAINING_HANDOFF_LOCK_v1.json'

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def need(ok: bool, why: str) -> None:
    if not ok:
        raise RuntimeError('STOP: ' + why)

def read_pins(root: Path):
    for rel, expected in ANCHORS.items():
        path = (root/rel).resolve()
        need(path.is_relative_to(root) and path.is_file(), 'missing prerequisite: '+rel)
        need(sha(path.read_bytes())==expected,'anchor SHA256 drift: '+rel)
        side=Path(str(path)+'.sha256')
        if side.exists():
            need(side.is_file() and side.read_text(encoding='ascii').split()[0].lower()==expected,
                 'anchor sidecar SHA256 drift: '+rel)
        print('PASS: anchor SHA pinned:',rel)
    m5c=json.loads((root/'docs/phase4/M5C_GROUPED_TRAINING_CORE_v1.json').read_text(encoding='utf-8'))
    need(m5c.get('status')=='SYNTHETIC_NUMERIC_ENGINE_VERIFIED_REAL_TRAINING_BLOCKED'
         and m5c.get('real_fem_training_authorized') is False
         and m5c.get('admitted_real_fem_rows')==0
         and m5c.get('synthetic_train_count')==64
         and m5c.get('synthetic_validation_count')==16
         and m5c.get('synthetic_reserved_test_count_not_opened_for_selection')==16,
         'M5C status or dataset boundary inconsistent')
    return m5c

def expected_reports(m5c: dict):
    built = model.build_internal_synthetic_artifact()
    raw_model = model.canonical(built)
    replay = model.verify_replay_from_bytes(raw_model)
    need(built['selected_ridge']==m5c['selected_ridge']
         and abs(replay['validation_mae_mm']-m5c['validation_metrics']['mae_mm'])<1e-12,
         'M5C model-selection result drift')
    try:
        ingress.train_from_real_release({'approved':True,'holdout_allowed':True})
    except ingress.ReleaseNotAuthorized as exc:
        need(ingress.REQUIRED_ISSUER in str(exc),'unexpected release-blocking reason')
    else:
        need(False,'unapproved training ingress was unexpectedly open')
    report={
        'schema': 'threadrom.phase4.m5d.real_training_handoff_lock.v1',
        'status': 'FROZEN_SYNTHETIC_MODEL_VERIFIED_REAL_TRAINING_DENIED',
        'target': built['target_id'],
        'target_unit': built['target_unit'],
        'algorithm': built['algorithm'],
        'selected_ridge': replay['selected_ridge'],
        'synthetic_train_count': built['train_count'],
        'synthetic_validation_count': built['validation_count'],
        'synthetic_reserved_test_count_not_opened': built['reserved_synthetic_test_count_not_opened'],
        'exact_training_plus_validation_prediction_replays': replay['replayed_prediction_count'],
        'maximum_replay_delta_mm': replay['max_absolute_prediction_delta_mm'],
        'validation_mae_mm_synthetic_only': replay['validation_mae_mm'],
        'frozen_synthetic_model_sha256': sha(raw_model),
        'frozen_synthetic_model_path': ARTIFACT,
        'independent_release_issuer_present': False,
        'real_fem_training_authorized': False,
        'real_fem_training_samples': 0,
        'admitted_real_fem_samples': 0,
        'formal_da08_certificates_issued_by_m5d': 0,
        'protected_holdout_accessed': False,
        'model_deployable': False,
        'requested_real_release_with_forged_flags_rejected': True,
        'provenance_sha256': ANCHORS.copy(),
        'next_required_gate': 'INDEPENDENT_DA08_V2_METHOD_APPROVAL_AND_DA01_DA12_ADMITTED_RELEASE',
    }
    return raw_model, model.canonical(report), replay

def inspect_existing(path: Path, raw: bytes):
    side=Path(str(path)+'.sha256')
    need(path.is_file() and side.is_file(),'incomplete existing evidence pair: '+str(path))
    need(path.read_bytes()==raw,'conflicting existing evidence: '+str(path))
    need(side.read_text(encoding='ascii')==sha(raw)+'\n','evidence sidecar drift: '+str(side))

def commit_write_once(root: Path, outputs):
    # Preflight entire output set, fail before any writes if there is a conflict.
    todo=[]
    for rel, raw in outputs:
        path=(root/rel).resolve()
        need(path.is_relative_to(root),'unsafe output path')
        side=Path(str(path)+'.sha256')
        if path.exists() or side.exists():
            inspect_existing(path,raw)
            print('PASS: existing identical evidence retained:',rel)
        else:
            todo.append((path,raw))
    for path,raw in todo:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f: f.write(raw)
        with Path(str(path)+'.sha256').open('x',encoding='ascii',newline='\n') as f:
            f.write(sha(raw)+'\n')
        inspect_existing(path,raw)
        print('CREATED:',path.relative_to(root))
    return {rel:sha(raw) for rel,raw in outputs}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True)
    args=parser.parse_args()
    root=Path(args.root).resolve(strict=True)
    m5c=read_pins(root)
    raw_model,raw_report,replay=expected_reports(m5c)
    hashes=commit_write_once(root,[(ARTIFACT,raw_model),(REPORT,raw_report)])
    print('M5D: grouped synthetic model frozen; exact replay %d/%d; max delta %.1f' %
          (replay['replayed_prediction_count'],replay['replayed_prediction_count'],
           replay['max_absolute_prediction_delta_mm']))
    print('M5D: selected ridge:',replay['selected_ridge'])
    print('M5D: synthetic validation MAE (mm): %.12f' % replay['validation_mae_mm'])
    for rel,pin in hashes.items(): print('SHA256:',rel, pin)
    print('REAL FEM INGEST: BLOCKED. Independent DA08-v2 method approval and governed dataset release missing.')
    print('NO SOLVER / NO HOLDOUT OPENING / NO CERTIFICATE / NO ADMISSION / NO DEPLOYMENT')

if __name__=='__main__':
    main()
