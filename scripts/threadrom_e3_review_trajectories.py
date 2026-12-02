"""Private path-history comparison on the existing cleared population."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid

PINS={
 'scripts/threadrom_e3_screen_responses.py':'3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1',
 'src/threadrom/engineering_response_screening.py':'60d04eb47b8fbd9f35cb53afc0c85569694bebc7cdde053d1dd93811f82d2ba5',
 'src/threadrom/engineering_response_selection.py':'a34c9aa4e05e45f21c133371446f7113e1d7fb4c0922771cbdaae12d4bb026d8',
}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def safe(p):
    p=p.absolute()
    for q in (p,*p.parents):need(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)(),'Linked path rejected: '+str(q))
    return p

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--report-directory',type=Path,required=True);ap.add_argument('--owner-authorizes-historical-response-exploratory-fit',action='store_true');ap.add_argument('--owner-authorizes-private-report',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_historical_response_exploratory_fit and a.owner_authorizes_private_report,'Explicit private exploratory authorization required')
    root=safe(a.root);directory=safe(a.report_directory);pins={}
    for rel,h in PINS.items():
        raw=safe(root/rel).read_bytes();need(sha(raw)==h or sha(raw.replace(b'\r\n',b'\n'))==h,'Source drift: '+rel);pins[rel]={'expected':h,'actual':sha(raw)}
    p=root/'scripts/threadrom_e3_screen_responses.py';spec=importlib.util.spec_from_file_location('e3_trajectory_screen_loader',p);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    S,pop,old=m.load(root,directory)
    from threadrom import engineering_response_trajectory as T, engineering_response_selection as N
    for module,rel in ((T,'src/threadrom/engineering_response_trajectory.py'),(N,'src/threadrom/engineering_response_selection.py')):
        need(Path(module.__file__).resolve()==(root/rel).resolve(),'Module origin drift: '+rel)
        pins.setdefault(rel,{'actual':sha(safe(root/rel).read_bytes())})
    report,example=T.evaluate(pop);report['source_pins']={**old,**pins};report['numpy_version']=S.np.__version__;report['historical_checkpoint']=m.HEAD
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();h=sha(raw);p=safe(directory/f'ThreadROM_E3_trajectory_review_{h}.json');replay=p.exists()
    if replay:need(p.is_file() and p.read_bytes()==raw,'Existing report conflict')
    else:
        temp=safe(directory/f'.trajectory_{uuid.uuid4().hex}.pending')
        with temp.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(temp,p)
        except FileExistsError:need(p.is_file() and not p.is_symlink() and p.read_bytes()==raw,'Publication conflict')
        need(p.read_bytes()==raw,'Readback mismatch');temp.unlink()
    receipt={k:report[k] for k in ('rows','geometry_groups','local_covered','strict_covered','axis_extrapolation_count','fallback_family_count','evaluated_interior_checkpoints','response_count','method_summary','formal_training_authorized','production_use_authorized','promotion_authorized','new_owner_case_used')}
    receipt.update(status='HISTORICAL_PATH_TRAJECTORY_REVIEW_RESEARCH_ONLY',report_filename=p.name,report_sha256=h,report_replay=replay,timing=T.benchmark(example),solver_launch=False)
    print('RECEIPT_JSON: '+json.dumps(receipt,sort_keys=True,allow_nan=False));print('PRIVATE EXPLORATORY FIT / NO FORMAL ADMISSION / NO MODEL PROMOTION / NO SOLVER')
if __name__=='__main__':main()
