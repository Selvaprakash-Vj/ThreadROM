"""M5B read-only synthetic model replay + write-once synthetic artifact creation."""
from __future__ import annotations

import argparse
from pathlib import Path
from threadrom.rom_core.synthetic_model_artifact import (
    MODEL_FILENAME, build_artifact, canonical, digest, verify_exact_replay,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    ns = parser.parse_args()
    root = Path(ns.root).resolve(strict=True)
    target = root / 'docs/phase4' / MODEL_FILENAME
    sidecar = target.with_suffix('.json.sha256')
    raw = canonical(build_artifact(root))
    sha = digest(raw)
    if target.exists() or sidecar.exists():
        if not (target.is_file() and sidecar.is_file() and target.read_bytes() == raw and
                sidecar.read_text(encoding='ascii').strip() == f'{sha}  {target.name}'):
            raise RuntimeError('STOP: write-once synthetic model artifact conflict')
        print('PASS: existing identical model artifact verified')
    else:
        if not target.parent.is_dir():
            raise RuntimeError('STOP: Phase4 evidence directory missing')
        # Idempotent under ordinary repeated invocation, with exclusive writes.
        with target.open('xb') as stream:
            stream.write(raw)
        with sidecar.open('xb') as stream:
            stream.write(f'{sha}  {target.name}\n'.encode('ascii'))
        print('PASS: write-once synthetic model artifact created')
    check = verify_exact_replay(root, target.read_bytes())
    print('=' * 80)
    print('THREADROM PHASE4 M5B / SYNTHETIC MODEL FREEZE + EXACT INFERENCE REPLAY')
    print('NO REAL FEM TRAINING - NO HOLDOUT ACCESS - NO CERTIFICATES - NO RELEASE')
    print('=' * 80)
    print('Artifact:', target.relative_to(root))
    print('SHA256:', sha)
    print('Fixture-only predictions verified:', check['fixture_predictions_verified'])
    print('Maximum serialized-versus-original prediction delta (mm):',
          check['max_replay_delta_mm'])
    print('Real FEM rows:', check['governed_fem_rows_used'])
    print('Model deployable:', check['deployment_authorized'])
    print('M5B SYNTHETIC ARTIFACT REPLAY VERIFIED')


if __name__ == '__main__':
    main()
