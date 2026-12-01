"""CLI terminal post-FEM hook; no solver, aggregate receipt only."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from threadrom.engineering_completion import register_completed_wave, route_completed_wave


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--registry-directory',type=Path,required=True)
    for name in ('wave-id','closure-relative-path','expected-closure-sha256','expected-atlas-sha256','expected-policy-sha256'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--owner-authorizes-private-quarantine-write',action='store_true',required=True)
    p.add_argument('--route-completion',action='store_true',help='Report pending atlas admission or process registered completion')
    args=vars(p.parse_args()); args['repo_root']=args.pop('root')
    routed=args.pop('route_completion')
    receipt=(route_completed_wave if routed else register_completed_wave)(**args)
    print(json.dumps(asdict(receipt),sort_keys=True))
    if routed and receipt.pending_atlas_case_count:
        print('PENDING ATLAS ADMISSION / NO REGISTRY ACCESS / NO SOLVER / NO TRAINING')
        return 3  # Dependency outstanding: do not advance a downstream transaction.
    else:
        print('POST-FEM QUARANTINE HOOK COMPLETE / NO SOLVER / NO TRAINING')
        return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('STOP:',type(exc).__name__,file=sys.stderr)
        tb=exc.__traceback__; root=Path(__file__).resolve().parent.parent
        while tb is not None:
            code=tb.tb_frame.f_code; path=Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}',file=sys.stderr)
            tb=tb.tb_next
        sys.exit(1)
