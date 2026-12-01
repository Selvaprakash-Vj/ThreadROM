"""Construct a private, label-free successor scope review request; aggregate output only."""
from __future__ import annotations
import argparse
from dataclasses import fields
import json
from pathlib import Path
import sys
from threadrom.engineering_successor_review import publish_successor_review


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--registry-directory',type=Path,required=True)
    for name in ('expected-frozen-atlas-sha256','expected-successor-sha256','expected-policy-sha256'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--owner-authorizes-private-review-write',action='store_true',required=True)
    args=vars(p.parse_args()); args['repo_root']=args.pop('root')
    result,existed=publish_successor_review(**args)
    out={f.name:getattr(result,f.name) for f in fields(result) if f.name!='payload'}
    out['applicability_counts']=dict(result.applicability_counts); out['already_published']=existed
    print(json.dumps(out,sort_keys=True))
    print('PRIVATE REVIEW REQUEST ONLY / NO CERTIFICATE PARSE / NO HOLDOUT MEMBERSHIP QUERY / NO TRAINING')
    return 0


if __name__=='__main__':
    try: sys.exit(main())
    except Exception as exc:
        print('STOP:',type(exc).__name__,file=sys.stderr)
        tb=exc.__traceback__; root=Path(__file__).resolve().parent.parent
        while tb is not None:
            code=tb.tb_frame.f_code; path=Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}',file=sys.stderr)
            tb=tb.tb_next
        sys.exit(1)
