"""Versioned terminal post-wave stage; resume only from an already pinned closure."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from threadrom.engineering_factory_handoff import resume_factory_handoff


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--registry-directory', type=Path, required=True)
    for key in ('wave-id', 'expected-closure-sha256', 'expected-atlas-sha256', 'expected-policy-sha256'):
        p.add_argument('--' + key, required=True)
    for key in ('owner-authorizes-private-quarantine-write', 'owner-authorizes-private-manifest-write'):
        p.add_argument('--' + key, action='store_true', required=True)
    args = vars(p.parse_args()); args['repo_root'] = args.pop('root')
    receipt = resume_factory_handoff(**args)
    print(json.dumps(asdict(receipt), sort_keys=True), flush=True)
    if receipt.workflow.status == 'PENDING_GOVERNED_ATLAS_ADMISSION':
        print('PENDING ATLAS ADMISSION / NO REGISTRY ACCESS / NO SOLVER / NO TRAINING')
        return 3
    print('QUARANTINE CANDIDATE ONLY / NO SOLVER / NO TRAINING / NO PROMOTION')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('STOP: ' + type(exc).__name__, file=sys.stderr)
        tb = exc.__traceback__
        root = Path.cwd().resolve()
        while tb is not None:
            code = tb.tb_frame.f_code
            path = Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}', file=sys.stderr)
            tb = tb.tb_next
        sys.exit(1)
