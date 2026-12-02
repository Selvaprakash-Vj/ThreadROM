"""Explicit private historical response research fit; no admission or promotion."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

HEAD='eae0471a2a9ad4541c0678d1e963370890b4a878'
CATALOG='9e1e71834847f9a6b7434b8a0c57bf0f2c53ad6de20f57f5e8a00ab5d1873189'
SOURCE={
 'scripts/threadrom_e3_verify_population.py':'5bc9aeb7fa3a03a93824c3b893707c7887a75d5b34f5498c83bfd4c02640e604',
 'src/threadrom/engineering_response_population.py':'1b8f1014b8ead5a4a8734cef815a65e23e9c9980cc9f7c0a2e814c23b38aba6a',
 'src/threadrom/engineering_response_history_v1_1.py':'cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d',
 'src/threadrom/engineering_learning.py':'9fb506056c76639673df23b75f83be9a42dc60ee8a3ac0aa0cb729e0c5289f97',
 'src/threadrom/engineering/metric_thread.py':'f4f00abbb58dbac1f0922d7d8453a8ef856a7f28a78dbecaee5907c8ac06f7c9',
 'scripts/threadrom_phase4_m5n_local_support_research_v1.py':'48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009',
}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def safe(path):
    path=path.absolute()
    for p in (path,*path.parents):need(not p.is_symlink() and not getattr(p,'is_junction',lambda:False)(),'Linked path rejected: '+str(p))
    return path

def load(root,directory):
    root=safe(root);directory=safe(directory)
    need(root.is_dir() and directory.is_dir() and not directory.resolve().is_relative_to(root.resolve()) and not root.resolve().is_relative_to(directory.resolve()),'Private directory boundary')
    head=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip();need(head==HEAD,'Checkpoint drift')
    pins={}
    for rel,h in SOURCE.items():
        p=safe(root/rel);raw=p.read_bytes();need(sha(raw)==h or sha(raw.replace(b'\r\n',b'\n'))==h,'Source drift: '+rel);pins[rel]={'normalized_expected':h,'actual':sha(raw)}
    sys.path.insert(0,str(root/'src'))
    from threadrom import engineering_response_population as P, engineering_response_history_v1_1 as H, engineering_learning as L, engineering_response_screening as S
    from threadrom.engineering import metric_thread as M
    for module,rel in ((P,'src/threadrom/engineering_response_population.py'),(H,'src/threadrom/engineering_response_history_v1_1.py'),(L,'src/threadrom/engineering_learning.py'),(M,'src/threadrom/engineering/metric_thread.py'),(S,'src/threadrom/engineering_response_screening.py')):
        need(Path(module.__file__).resolve()==(root/rel).resolve(),'Module origin drift: '+rel)
    pins['src/threadrom/engineering_response_screening.py']={'actual':sha((root/'src/threadrom/engineering_response_screening.py').read_bytes())}
    p=root/'scripts/threadrom_phase4_m5n_local_support_research_v1.py';spec=importlib.util.spec_from_file_location('e3_screen_m5n',p);n=importlib.util.module_from_spec(spec);sys.modules[spec.name]=n;spec.loader.exec_module(n)
    _,_,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified};rows=[r for r in obs['rows'] if r['case_hash'] in ids];need(len(rows)==len(ids)==20,'Cohort drift')
    pop=P.load_population(directory,CATALOG,checkpoint='937b9cef93ee3b4c17e4a777187f037ed1c09d6b',extractor_sha256='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff',inventory_sha256='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686',core_sha256='cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d',cleared_rows=rows,verified_features=verified)
    need(len(pop.cases)==20 and len(pop.groups)==16,'Population drift')
    return S,pop,pins

def publish(directory,report):
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();h=sha(raw);p=safe(directory/f'ThreadROM_E3_response_screening_{h}.json')
    if p.exists():need(p.is_file() and p.read_bytes()==raw,'Existing report conflict');return p,h,True
    temp=safe(directory/f'.screening_{uuid.uuid4().hex}.pending')
    with temp.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    try:os.link(temp,p)
    except FileExistsError:need(p.is_file() and not p.is_symlink() and p.read_bytes()==raw,'Report publication conflict')
    need(p.read_bytes()==raw,'Report readback failed');temp.unlink();return p,h,False

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--report-directory',type=Path,required=True);ap.add_argument('--owner-authorizes-historical-response-exploratory-fit',action='store_true');ap.add_argument('--owner-authorizes-private-report',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_historical_response_exploratory_fit and a.owner_authorizes_private_report,'Explicit private exploratory fit and report authorization required')
    S,pop,pins=load(a.root,a.report_directory);report,example=S.review(pop);report['source_pins']=pins;report['numpy_version']=S.np.__version__;report['historical_checkpoint']=HEAD
    p,h,replay=publish(a.report_directory,report)
    selected=[r for r in report['per_response'] if r['quantity'] in ('von_mises_stress_mpa','displacement_magnitude_mm','EZZ_reported_total_strain') and r['statistic']=='p95']
    receipt={k:report[k] for k in ('rows','geometry_groups','response_count','local_covered','strict_geometric_support_count','axis_extrapolation_count','method_summary','formal_training_authorized','production_use_authorized','promotion_authorized','new_owner_case_used')}
    receipt.update(status='MULTI_RESPONSE_HISTORICAL_SCREENING_RESEARCH_ONLY',report_filename=p.name,report_sha256=h,report_replay=replay,selected_response_metrics=selected,timing=S.benchmark(example),solver_launch=False)
    print('RECEIPT_JSON: '+json.dumps(receipt,sort_keys=True,allow_nan=False));print('PRIVATE EXPLORATORY FIT / NO FORMAL ADMISSION / NO MODEL PROMOTION / NO SOLVER')
if __name__=='__main__':main()
