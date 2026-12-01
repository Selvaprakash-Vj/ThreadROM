"""Run the completion-to-quarantine workflow; aggregate receipt only."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from threadrom.engineering_workflow import run_candidate_workflow


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--registry-directory', type=Path, required=True)
    p.add_argument('--mode', choices=('completion', 'reconcile'), required=True)
    for name in ('expected-atlas-sha256', 'expected-policy-sha256'):
        p.add_argument('--' + name, required=True)
    for name in ('wave-id', 'closure-relative-path', 'expected-closure-sha256'):
        p.add_argument('--' + name)
    for name in ('owner-authorizes-private-quarantine-write', 'owner-authorizes-private-manifest-write'):
        p.add_argument('--' + name, action='store_true', required=True)
    args = vars(p.parse_args()); args['repo_root'] = args.pop('root')
    receipt = run_candidate_workflow(**args)
    print(json.dumps(asdict(receipt), sort_keys=True))
    return 3 if receipt.pending_atlas_case_count else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('STOP:', type(exc).__name__, file=sys.stderr)
        tb = exc.__traceback__; root = Path(__file__).resolve().parent.parent
        while tb is not None:
            code = tb.tb_frame.f_code; path = Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}', file=sys.stderr)
            tb = tb.tb_next
        sys.exit(1)
