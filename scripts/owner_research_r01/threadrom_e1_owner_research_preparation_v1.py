"""Prepare the prospective 18 kN case for bounded owner-governed research.
No solver dispatch, historical response access, training or formal approval.
Run exclusively, with all solver and evidence writers stopped.
"""
from __future__ import annotations
import argparse
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

HEAD='e75e17c589ddedd4a0d83ff3e3201c22d7a49134'
CASE='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c'
RESOLUTION='ea59afc5f6c82172ced602146af6cc061a27a67eb669d2bdca8e173d025bee7f'
RUN='trm_fem_ea59afc5f6c8'
PROPOSAL='c5ed427c8580abc90d22a6555e785870eccaaa49cb61fb7560ad66a0a878299f'
FREEZE='afae7c64555635eb5a6fbcd2b499a0445ee4c8ed785eec73fdcd63bb0af71ce7'
ATLAS='2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515'
SUCCESSOR='f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b'
POLICY='43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1'
MESH='282b78266063d91c3621f6311e1139a9d29aca3ee8276c9bcf371d2ff9d9bc55'
W06='6e0853af89199827c54e4d8dbea81c1d9c8705648a847eeafeb37fecfddac6ff'
REFERENCE='d8d3ab0cdfa3e06194d4cda12e5d5b06960aa44633183f4a3e026a06fdab84a9'
NUT='simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W02/w02_targeted_nut_mesh_levels.toml'
RECIPE={
 'config/complete_joint_mesh.toml':'837d232423e4a1fcd4374a906b0fe80cc1cbdea9fc5a07cc1a5ae3a9b2924250',
 'config/complete_joint_surface_classification.toml':'55eb38b112eca09e58314e9c4b035088779b04a734b6bb125029884f823301cf',
 'config/surface_classification.toml':'340a02c4918e39a76835902053541f09ec7d5dc23fb9945567ba424c795295ec',
 'config/nut_surface_classification.toml':'018090d496f70d7050f6c6b9b4f9e11ba9612d1d0043fa6b81efcce0482568d1',
 'config/mesh_levels.toml':'047cad284e5ef8a4a5eae7f1947ada7b51ae8045236e6c4a3c60008812dbf65c',
 NUT:'d62a3753af24db2f92b9d4f130329292be315c6ac30c0f79afb0bbd535e2b6df',
 'config/assembly_geometry_validation.toml':'bdab16c18130685d437e168b22e713b3104fd99e98473a1974f8a9f65949cc7f',
 'config/complete_joint_mesh_quality.toml':'da6a0f47e4887ddcff76855672e3ce5d11688454ac9bbf7c614a13b2eda90e20',
 'config/complete_joint_calculix_transfer.toml':'121af0418b5ed9b7970c4b22ebb7f518f09b730444712955f277059622ba3283',
 'config/complete_joint_contact.toml':'20166d76272dce2d2afaecccd1ebae022621c8710d53cc7d33604c0f8a3fd0ac',
 'config/complete_joint_boundary_regions.toml':'f14e0b3b23208ab10c2ea42104cc4e1ad099dc7fa7e34bccb48190d70cad19ff',
 'config/complete_joint_preload.toml':'2e5af364e52552ee3b683414842d8ee2a50d5bdb111a9e7dea2cc00037115da9',
}
PINS={
 **RECIPE,
 'src/threadrom/engineering_single_case.py':'118cbff0c1736e3b679ead2a02850186481485eeef1e1d69f3f8fcd77cfc8c52',
 'src/threadrom/engineering_single_case_runner.py':'53755d8c75ec6a2c351fcd80beb2d9ec268dcad76a55edff2de183a1135809ca',
 'src/threadrom/engineering_request.py':'0da081949361c1c9e60ed05e59933e60beb7750413d1fb480b7c23eedf4b48a0',
 'src/threadrom/factory/governed_wave_runner.py':'b944340afe9c94d1b2f0e503913745c11d79d285883147520bed99479bf13128',
 'config/fem_result_extraction.toml':'0cafea92a4f3d4e1daf14dfb9b14993ece9664e7cfb13ec33e14d9706ad1f428',
 'docs/phase3_fem_atlas/atlas.json':ATLAS,
 f'docs/phase3_fem_atlas/versions/atlas_{SUCCESSOR}.json':SUCCESSOR,
 'docs/phase3_geometry_mesh_atlas/atlas.json':MESH,
 'config/phase3_production_doe.toml':POLICY,
 'docs/phase3_rom_dataset_admission/member_shortening_v1.numerical_certification_authority.json':'ff80aa0a8c030c3c258d91c96a8fa5315be078b14b74203cfc9456d5b1de722d',
 'docs/phase4/M5L_EXPLORATORY_GROUPED_ROM_v1.json':'2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb',
 'docs/phase4/M5M_BOUNDED_RESEARCH_INFERENCE_v1.json':'fec9fad462eb9ce224d3f7ada2c52ad64f6951b5d01c8c38e386e746e67abe61',
 'docs/phase4/M5N_LOCAL_SUPPORT_RESEARCH_EXPERIMENT_v1.json':'f117c7c801c9753c556af83613523db5b27f7d4212796687380db720f15e7988',
}

def require(ok,message):
    if not ok: raise RuntimeError(message)

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def checkpoint(root):
    def git(*args): return subprocess.check_output(['git','-C',str(root),*args])
    require(git('rev-parse','HEAD').decode().strip()==HEAD,'Checkpoint mismatch')
    require(git('branch','--show-current').decode().strip()=='main','Branch mismatch')
    require(not git('status','--porcelain','--untracked-files=no').strip(),'Tracked changes detected')

def candidate():
    from threadrom.case.reference_cases import phase2_certification_case
    c=phase2_certification_case()
    return replace(c,loading=replace(c.loading,target_preload_n=18000.0))

def check_proposal(p,f,c):
    from threadrom.case.serialization import canonical_case_payload,case_sha256
    require(case_sha256(c)==CASE and p['case']==canonical_case_payload(c),'Candidate mismatch')
    require(p['schema']=='threadrom.engineering.prospective_case_review.v1' and p['checkpoint']==HEAD and p['case_hash']==CASE and p['resolution_hash']==RESOLUTION and p['case_run_id']==RUN and p['successor_sha256']==SUCCESSOR and p['applicability']=='PASS' and p['registered_metadata_match'] is False,'Proposal mismatch')
    require(f['schema']=='threadrom.engineering.prospective_prediction_freeze.v1' and f['checkpoint']==HEAD and f['case_hash']==CASE and f['resolution_hash']==RESOLUTION and f['proposal_sha256']==PROPOSAL and f['successor_sha256']==SUCCESSOR and f['research']['status']=='ABSTAIN' and f['research']['reason']=='OUTSIDE_OBSERVED_SEGMENTS' and f['research']['member_shortening_mm'] is None,'Frozen disposition mismatch')
    for x in (p,f):
        require(all(x[k] is False for k in ('solver_launch_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized')),'Unexpected authority in input')

def check_prepared(r,payload,reference):
    require(r['status']=='SINGLE_CASE_CAL01_CANDIDATE_PREPARED_EXECUTION_BLOCKED' and r['case_hash']==CASE and r['resolution_hash']==RESOLUTION and r['case_run_id']==RUN and r['trial_run_id']==RUN+'_cal_01','Candidate receipt identity mismatch')
    require(r['reuse_disposition']=='REUSE_GEOMETRY_AND_MESH' and r['mesh_quality_verified'] is True and r['checkpoint_count']==20 and r['deck_size_bytes']>0 and r['delta_temperature_c']<0,'Unexpected physical preparation')
    require(all(r[k] is False for k in ('solver_launch_authorized','training_authorized','evidence_search_complete')),'Unexpected preparation authority')
    require(set(payload['assets'])=={'joint.step','joint.msh',RUN+'_cal_01.candidate.inp'},'Unexpected asset set')
    for rel in ('joint.step','joint.msh'):
        require(payload['assets'][rel]==reference['assets'][rel],'Prospective geometry or mesh differs from verified reference')
    require(payload['assets'][RUN+'_cal_01.candidate.inp']==r['deck_sha256'],'Deck receipt mismatch')

def protocol(r):
    return {'schema':'threadrom.engineering.owner_research_preparation.v1','status':'OWNER_RESEARCH_CANDIDATE_READY_EXECUTION_BLOCKED',
      'checkpoint':HEAD,'case_hash':CASE,'resolution_hash':RESOLUTION,'case_run_id':RUN,
      'proposal_sha256':PROPOSAL,'freeze_sha256':FREEZE,'candidate_receipt_sha256':r['receipt_sha256'],'deck_sha256':r['deck_sha256'],
      'source_pins':PINS,'scope':{'maximum_cases':1,'maximum_adaptive_trials':6,'maximum_concurrent_solver_slots':1,'existing_engine_physics_gates_required':True,
      'historical_physical_equivalence_search_complete':False,'independent_clearance_issued':False,'research_only':True,
      'prospective_disposition':'ABSTAIN','prediction_error_applicable':False,'formal_numerical_qualification':False,
      'research_response_admission_requires_separate_protocol':True},
      'solver_launch_authorized':False,'historical_source_inspection_authorized':False,'holdout_access_authorized':False,
      'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False}

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--root',required=True,type=Path);a.add_argument('--registry-directory',required=True,type=Path)
    a.add_argument('--owner-authorizes-research-preparation',required=True,action='store_true')
    args=a.parse_args(); root=args.root.resolve(strict=True)
    require(os.name=='nt' and root==Path(r'D:\ThreadROM').resolve(),'Windows repository scope mismatch')
    checkpoint(root)
    sys.path[:0]=[str(root/'src'),str(root)]
    from threadrom.engineering_gateway import _file
    from threadrom.engineering_observation_registry import _check_path,_database_path
    from threadrom.engineering_observations import canonical,_object,_constant
    from threadrom.engineering_single_case import prepare_single_case
    d=args.registry_directory; db=_database_path(root,d)
    proposal=d/f'prospective_case_review_{PROPOSAL}.json';freeze=d/f'prospective_prediction_freeze_{PROPOSAL}.json'
    reference=Path(r'D:\TRM_PREP_7cbaebd1\preparation_receipt.json')
    protected={proposal:PROPOSAL,freeze:FREEZE,reference:REFERENCE,d/f'successor_review_{W06}.json':W06,db:None,
       root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json':None}
    for path,h in list(protected.items()):
        _check_path(path,directory=False); actual=sha(path); require(h is None or actual==h,'Protected artifact mismatch: '+str(path));protected[path]=actual
    def verify():
        checkpoint(root)
        for rel,h in PINS.items():require(sha(_file(root,rel))==h,'Pinned source or artifact drift: '+rel)
        for path,h in protected.items():require(sha(path)==h,'Protected artifact changed: '+str(path))
    def read(path):
        raw=path.read_bytes();v=json.loads(raw,object_pairs_hook=_object,parse_constant=_constant)
        require(canonical(v)==raw,'Noncanonical receipt: '+str(path));return v
    verify();c=candidate();check_proposal(read(proposal),read(freeze),c);ref=read(reference)
    require(ref['case_hash']=='ee7b1a1ae89d99794ab20b390cdc1d352645ae2e6dcf529ab69a14636ba20ca2','Reference identity mismatch')
    output=Path('D:/TRM_RPREP_'+uuid.uuid4().hex[:8]);print('=== PREPARE ACTUAL 18 KN RESEARCH CASE ===',flush=True)
    r=prepare_single_case(repo_root=root,case=c,expected_case_hash=CASE,expected_atlas_sha256=ATLAS,expected_policy_sha256=POLICY,expected_successor_sha256=SUCCESSOR,expected_mesh_atlas_sha256=MESH,recipe_source_pins=RECIPE,nut_mesh_policy_path=NUT,output_directory=output,owner_authorizes_preparation_write=True,owner_authorizes_missing_asset_generation=False)
    receipt=output/'preparation_receipt.json';require(sha(receipt)==r['receipt_sha256'],'Preparation receipt hash mismatch')
    p=read(receipt);check_prepared(r,p,ref)
    for rel,h in p['assets'].items():require(sha(_file(output,rel))==h,'Prepared artifact drift: '+rel)
    verify();raw=canonical(protocol(r));target=output/'owner_research_preparation.json';pending=output/'owner_research_preparation.pending'
    with pending.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(pending,target);pending.unlink();require(target.read_bytes()==raw,'Research protocol publication drift');verify()
    print('RECEIPT_JSON: '+json.dumps({**r,'research_protocol_sha256':sha(target),'research_status':'OWNER_RESEARCH_CANDIDATE_READY_EXECUTION_BLOCKED','independent_clearance_issued':False},sort_keys=True,allow_nan=False))
    print('PASS: Original mesh reused; new 18 kN deck prepared; protected artifacts unchanged.')
    print('OWNER RESEARCH PREPARATION ONLY / NO SOLVER / NO HISTORICAL LABEL ACCESS / NO TRAINING')
if __name__=='__main__':
    try:main()
    except Exception as exc:print('STOP: '+str(exc),file=sys.stderr);sys.exit(1)
