"""Replay closure-to-review pipeline. Deliberately no solver execution CLI."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from threadrom.engineering_wave_dispatch import process_closed_wave
from threadrom.engineering_gateway import _require


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path);p.add_argument('--registry-directory',required=True,type=Path)
    for k in ('wave-id','expected-closure-sha256','expected-frozen-atlas-sha256','expected-parent-sha256','expected-policy-sha256'):
        p.add_argument('--'+k,required=True)
    for k in ('private-quarantine','private-manifest','metadata-version','private-review'):
        p.add_argument('--owner-authorizes-'+k+'-write',action='store_true',required=True)
    args=vars(p.parse_args());root=args.pop('root').resolve(strict=True)
    _require(Path(__file__).resolve().parent==root/'scripts','CLI origin mismatch')
    result=process_closed_wave(repo_root=root,**args)
    out=asdict(result);out['applicability_counts']=dict(result.applicability_counts)
    print(json.dumps(out,sort_keys=True,allow_nan=False))
    return 3 if result.status=='REVIEW_REQUIRED_SOURCE_INSPECTION_BLOCKED' else 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('STOP:',type(exc).__name__,file=sys.stderr)
        tb=exc.__traceback__;root=Path(__file__).resolve().parent.parent
        while tb:
            path=Path(tb.tb_frame.f_code.co_filename).resolve()
            if path.is_relative_to(root):print(f'  {path.relative_to(root).as_posix()}:{tb.tb_lineno}',file=sys.stderr)
            tb=tb.tb_next
        sys.exit(1)
