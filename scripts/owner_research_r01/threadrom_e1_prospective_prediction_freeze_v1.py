"""Freeze one research prediction or abstention before a prospective FEM solve.
Never grants source clearance, execution authority, admission or training.
Run in a quiescent workspace; no solver or evidence writers may be active.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict, replace
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HEAD = 'e75e17c589ddedd4a0d83ff3e3201c22d7a49134'
CASE = '1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c'
RESOLUTION = 'ea59afc5f6c82172ced602146af6cc061a27a67eb669d2bdca8e173d025bee7f'
PROPOSAL = 'c5ed427c8580abc90d22a6555e785870eccaaa49cb61fb7560ad66a0a878299f'
ATLAS = '2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515'
SUCCESSOR = 'f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b'
POLICY = '43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1'
W06 = '6e0853af89199827c54e4d8dbea81c1d9c8705648a847eeafeb37fecfddac6ff'
FIT = '2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb'
PINS = {
 'src/threadrom/engineering_request.py':'0da081949361c1c9e60ed05e59933e60beb7750413d1fb480b7c23eedf4b48a0',
 'scripts/threadrom_phase4_m5o_research_query_interface_v1.py':'e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79',
 'scripts/threadrom_phase4_m5n_local_support_research_v1.py':'48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009',
 'docs/phase4/M5L_EXPLORATORY_GROUPED_ROM_v1.json':FIT,
 'docs/phase4/M5M_BOUNDED_RESEARCH_INFERENCE_v1.json':'fec9fad462eb9ce224d3f7ada2c52ad64f6951b5d01c8c38e386e746e67abe61',
 'docs/phase4/M5N_LOCAL_SUPPORT_RESEARCH_EXPERIMENT_v1.json':'f117c7c801c9753c556af83613523db5b27f7d4212796687380db720f15e7988',
 'docs/phase3_fem_atlas/atlas.json':ATLAS,
 'config/phase3_production_doe.toml':POLICY,
 f'docs/phase3_fem_atlas/versions/atlas_{SUCCESSOR}.json':SUCCESSOR,
}

def require(ok, message):
    if not ok: raise RuntimeError(message)

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def checkpoint(root):
    def git(*args): return subprocess.check_output(['git','-C',str(root),*args])
    require(git('rev-parse','HEAD').decode().strip()==HEAD,'Checkpoint mismatch')
    require(git('branch','--show-current').decode().strip()=='main','Branch mismatch')
    require(not git('status','--porcelain','--untracked-files=no').strip(),'Tracked changes detected')

def payload(r):
    require(r.case_hash==CASE and r.gateway is not None and r.gateway.resolution_hash==RESOLUTION and
            r.gateway.route=='NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED' and r.successor_sha256==SUCCESSOR,
            'Unexpected canonical evidence route')
    require(not any((r.solver_launch_authorized,r.preparation_authorized,r.training_authorized,
                     r.production_prediction_authorized,r.evidence_search_complete)) and r.warm_start is None,
            'Unexpected authority or preparation')
    p=r.research
    require(p is not None and p.production_use_authorized is False and p.prediction_interval is None,'Invalid research disposition')
    if p.status=='ABSTAIN':
        require(r.route=='FEM_REVIEW_REQUIRED_RECIPE_NOT_SUPPLIED' and p.member_shortening_mm is None and bool(p.reason),'Invalid abstention')
    else:
        require(r.route=='STRICT_RESEARCH_PREDICTION_NOT_DEPLOYABLE' and p.status=='RESEARCH_PREDICTION_NOT_DEPLOYABLE' and
                p.model_sha256==FIT and p.support in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') and
                p.compatible_anchor_count>0 and type(p.member_shortening_mm) in (float,int) and math.isfinite(p.member_shortening_mm) and p.member_shortening_mm>0,'Invalid prediction')
    return {'schema':'threadrom.engineering.prospective_prediction_freeze.v1',
            'status':'RESEARCH_DISPOSITION_FROZEN_EXECUTION_BLOCKED','checkpoint':HEAD,
            'case_hash':CASE,'resolution_hash':RESOLUTION,'proposal_sha256':PROPOSAL,'successor_sha256':SUCCESSOR,
            'model_fit_sha256':FIT,'authority_pins':PINS,'research':asdict(p),
            'evaluation':{'response':'member_shortening_v1','unit':'mm','role':'prospective research diagnostic only',
                'group_disjointness_verified':False,'independent_review_required':True,
                'rule':'If independently cleared and numerically qualified FEM response becomes available, retain the frozen prediction or abstention. For a prediction report absolute error in mm and absolute relative error against nonzero FEM response; for abstention report no prediction and no error. Do not tune on this outcome and then count it as independent validation.',
                'acceptance_threshold':None,'formal_accuracy_claim_authorized':False},
            'solver_launch_authorized':False,'candidate_source_inspection_authorized':False,
            'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False,
            'independent_execution_clearance_issued':False}

def publish(path,raw):
    from threadrom.engineering_observation_registry import _check_path
    _check_path(path,directory=False,missing_leaf=True)
    if path.exists():
        require(path.read_bytes()==raw,'Existing prospective freeze conflict; do not overwrite')
        return True
    fd,tmp=tempfile.mkstemp(prefix='.prediction_freeze_',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        try: os.link(tmp,path)
        except FileExistsError:
            require(path.read_bytes()==raw,'Concurrent freeze conflict')
            return True
        require(path.read_bytes()==raw,'Published freeze mismatch')
        return False
    finally: Path(tmp).unlink()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',required=True,type=Path)
    ap.add_argument('--registry-directory',required=True,type=Path)
    ap.add_argument('--owner-authorizes-research-query',required=True,action='store_true')
    ap.add_argument('--owner-authorizes-private-freeze-write',required=True,action='store_true')
    a=ap.parse_args();root=a.root.resolve(strict=True);checkpoint(root)
    for rel,h in PINS.items(): require(sha(root/rel)==h,'Pinned source or artifact drift: '+rel)
    sys.path[:0]=[str(root/'src'),str(root)]
    from threadrom.engineering_gateway import _file,_sha
    from threadrom.engineering_observation_registry import _check_path,_database_path
    from threadrom.engineering_observations import canonical,_object,_constant
    from threadrom.case.reference_cases import phase2_certification_case
    from threadrom.case.serialization import canonical_case_payload,case_sha256
    from threadrom.engineering_request import route_engineering_request
    d=a.registry_directory;db=_database_path(root,d)
    proposal=d/f'prospective_case_review_{PROPOSAL}.json';review=d/f'successor_review_{W06}.json'
    for p in (db,proposal,review): _check_path(p,directory=False)
    protected={db:sha(db),proposal:PROPOSAL,review:W06}
    for p,h in protected.items(): require(sha(p)==h,'Private artifact identity drift')
    raw=proposal.read_bytes();p=json.loads(raw,object_pairs_hook=_object,parse_constant=_constant)
    require(canonical(p)==raw and p['schema']=='threadrom.engineering.prospective_case_review.v1' and
            p['case_hash']==CASE and p['resolution_hash']==RESOLUTION and p['checkpoint']==HEAD and
            p['successor_sha256']==SUCCESSOR and p['w06_review_sha256']==W06 and p['applicability']=='PASS' and
            p['status']=='PROSPECTIVE_CASE_REVIEW_REQUIRED_EXECUTION_BLOCKED' and p['registered_metadata_match'] is False and
            p['solver_launch_authorized'] is False and p['review_approval'] is None,'Proposal contract mismatch')
    pins={**p['authority_pins'],**PINS}
    require(all(p['authority_pins'].get(k,v)==v for k,v in PINS.items()),'Conflicting authority pins')
    def verify():
        checkpoint(root)
        for rel,h in pins.items(): require(_sha(_file(root,rel))==h,'Authority drift: '+rel)
        for path,h in protected.items(): require(sha(path)==h,'Private artifact changed')
    verify()
    c=phase2_certification_case();c=replace(c,loading=replace(c.loading,target_preload_n=18000.0))
    require(case_sha256(c)==CASE and canonical_case_payload(c)==p['case'],'Canonical proposal mismatch')
    kwargs=dict(repo_root=root,case=c,expected_atlas_sha256=ATLAS,expected_policy_sha256=POLICY,
                expected_successor_sha256=SUCCESSOR,owner_authorizes_research_query=True)
    result=payload(route_engineering_request(**kwargs))
    verify()
    # Fixed name by proposal identity prevents silent replacement of a frozen outcome.
    raw=canonical(result);target=d/f'prospective_prediction_freeze_{PROPOSAL}.json'
    replay=publish(target,raw)
    verify()
    print('RECEIPT_JSON: '+json.dumps({'status':result['status'],'case_hash':CASE,'proposal_sha256':PROPOSAL,
        'freeze_sha256':hashlib.sha256(raw).hexdigest(),'already_published':replay,
        'research_status':result['research']['status'],'research_reason':result['research']['reason'],
        'compatible_anchor_count':result['research']['compatible_anchor_count'],
        'model_fit_sha256':FIT,'solver_launch_authorized':False,'training_authorized':False,
        'independent_execution_clearance_issued':False},sort_keys=True))
    print('PRIVATE FROZEN RESEARCH DISPOSITION ONLY / NO SOLVER / NO NEW RESPONSE INSPECTION / NO TRAINING')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr);sys.exit(1)
