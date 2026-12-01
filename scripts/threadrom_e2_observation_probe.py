"""Read-only E2 diagnostic. Never prints candidate identities or target values."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

from threadrom.engineering_gateway import _file, _sha, GatewayIntegrityError
from threadrom.engineering_observations import collect_registered_observations


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--expected-atlas-sha256', required=True)
    p.add_argument('--expected-policy-sha256', required=True)
    p.add_argument('--owner-authorizes-read-only-probe', action='store_true', required=True)
    args = p.parse_args()
    root = args.root.resolve(strict=True)
    # Slice-2 closure is metadata only (not the label-bearing validation report).
    rel = 'docs/phase3_calibration_knowledge/slice2_closure.json'
    closure_path = _file(root, rel)
    closure = json.loads(closure_path.read_text('utf-8-sig'))
    if closure.get('schema') != 'threadrom.pre_w03_calibration_knowledge_slice2_closure.v1' or closure.get('record_status') != 'FINAL':
        raise GatewayIntegrityError('Unexpected Slice-2 metadata schema')
    store = closure['knowledge_store']
    if store.get('path') != 'docs/phase3_calibration_knowledge/observations_v1.json':
        raise GatewayIntegrityError('Unexpected Slice-2 store path')
    print('Slice-2 closure SHA256 (observed, not authority):', _sha(closure_path))
    print('Slice-2 closure recorded observation count:', int(store['observation_count']))
    print('Current store matches historical closure:', _sha(_file(root, store['path'])) == store['sha256'])
    print('Historical warm-start source scope: NOT ISSUED')
    print('Starting registered observation review (aggregate output only).')
    args_for_call = dict(repo_root=root, expected_atlas_sha256=args.expected_atlas_sha256,
                         expected_policy_sha256=args.expected_policy_sha256)
    batch = collect_registered_observations(**args_for_call)
    replay = collect_registered_observations(**args_for_call)
    if replay != batch:
        raise GatewayIntegrityError('Observation replay mismatch')
    print('Intake dispositions:', json.dumps(dict(batch.counts), sort_keys=True))
    print('Quarantined observation count:', batch.observation_count)
    print('Canonical batch SHA256:', batch.sha256)
    print('Deterministic replay:', True)
    print('Formal dataset admission authorized:', batch.dataset_admission_authorized)
    print('Training authorized:', batch.training_authorized)
    print('NO FEM / NO RAW HISTORY REPLAY / NO LABEL OUTPUT / NO WRITE / NO TRAINING')


if __name__ == '__main__':
    try:
        main()
    except GatewayIntegrityError as exc:
        # Gateway errors in this adapter have fixed messages, not case-specific data.
        print('STOP: E2 probe integrity check:', str(exc), file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print('STOP: E2 probe could not finish:', type(exc).__name__, file=sys.stderr)
        # Never serialize exception arguments, source lines or frame locals.
        # Fixed source filenames/functions and line numbers aid diagnosis.
        tb = exc.__traceback__
        root = Path(__file__).resolve().parent.parent
        while tb is not None:
            code = tb.tb_frame.f_code
            path = Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}', file=sys.stderr)
            tb = tb.tb_next
        sys.exit(1)
