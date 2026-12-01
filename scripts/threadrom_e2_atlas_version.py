"""Publish closure-backed FEM metadata version; aggregate receipt only."""
from __future__ import annotations
import argparse
from dataclasses import fields
import json
from pathlib import Path
import sys
from threadrom.engineering_atlas_versions import publish_successor_atlas


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    for name in ('expected-frozen-atlas-sha256','expected-parent-sha256','expected-policy-sha256','wave-id','expected-closure-sha256'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--owner-authorizes-metadata-version-write',action='store_true',required=True)
    args=vars(p.parse_args()); args['repo_root']=args.pop('root')
    snapshot, existed=publish_successor_atlas(**args)
    print(json.dumps({**{f.name:getattr(snapshot,f.name) for f in fields(snapshot) if f.name!='payload'},
                      'already_published':existed},sort_keys=True))
    print('METADATA VERSION ONLY / NO CERTIFICATE PARSE / NO POLICY PARSE / NO SOURCE CLEARANCE / NO TRAINING')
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
