"""Owner-authorized local quarantine registration; aggregate output only."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from threadrom.engineering_observation_registry import register_current_observations


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--registry-directory', type=Path, required=True)
    p.add_argument('--expected-atlas-sha256', required=True)
    p.add_argument('--expected-policy-sha256', required=True)
    p.add_argument('--owner-authorizes-private-quarantine-write', action='store_true', required=True)
    args = p.parse_args()
    kwargs = dict(repo_root=args.root, registry_directory=args.registry_directory,
                  expected_atlas_sha256=args.expected_atlas_sha256, expected_policy_sha256=args.expected_policy_sha256,
                  owner_authorizes_private_quarantine_write=args.owner_authorizes_private_quarantine_write)
    first = register_current_observations(**kwargs)
    print('Registration:', json.dumps(asdict(first), sort_keys=True))
    second = register_current_observations(**kwargs)
    if not (second.replay and second.new_observations == 0 and second.batch_sha256 == first.batch_sha256
            and second.unique_observations == first.unique_observations and second.batch_count == first.batch_count):
        raise RuntimeError('Idempotence failed')
    print('Replay:', json.dumps(asdict(second), sort_keys=True))
    print('PASS: Exact replay, no duplicate observations')
    print('PRIVATE QUARANTINE ONLY / NO TRAINING / NO FORMAL ADMISSION / NO FEM')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('STOP:', type(exc).__name__, file=sys.stderr)
        tb = exc.__traceback__
        root = Path(__file__).resolve().parent.parent
        while tb is not None:
            code = tb.tb_frame.f_code
            path = Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}', file=sys.stderr)
            tb = tb.tb_next
        sys.exit(1)
