"""One-shot, owner-governed prospective 18 kN execution (not formal DOE authority).
Uses original calibration, registry, solver and physics engine. No historical
response inspection, holdout queries, formal admission or training. Stop on
failure; never retry a partially created campaign. Exclusive writer required.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

RECEIPT='4a2e94fef419fdd9cc4e4dc71b1ee4317bd6141feb699c0adf0ca2bca2c04c97'
PROTOCOL='3c59375ccf5b06e2066b3b709648e634ef49104ab3ffb48edb876611be111fe5'
DECK='85359870bb99a532d78dae0d2ad8034cac99c2579a4e835aeda58f0f638ca367'
CAMPAIGN='TRM-OWNER-R01'
WAVE='W01'
HELPERS={
 'threadrom_e1_owner_research_preparation_v1.py':'064a03b02ca6c7505953aa347c951aaaa8de67787b96f76e156a63637f9a4e74',
 'threadrom_e1_prospective_path_inventory_v1.py':'9481367a299bfe1ee37fa966ac3af972618e951a42a11bfca002dc14912039c3',
}

def require(ok,message):
    if not ok: raise RuntimeError(message)

def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def load_helper(name):
    p=Path(__file__).resolve().parent/name
    require(sha(p)==HELPERS[name], 'Helper identity mismatch: '+name)
    spec=importlib.util.spec_from_file_location(p.stem,p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def publish(path,raw):
    # Exclusive publication, never overwrites an existing receipt.
    pending=path.with_name(path.name+'.pending')
    require(not path.exists() and not pending.exists(),'Existing publication: '+str(path))
    with pending.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(pending,path);pending.unlink()
    require(path.read_bytes()==raw,'Publication verification failed')
    return sha(path)

def fresh_directory(path,root):
    from threadrom.engineering_observation_registry import _check_path
    require(path.is_relative_to(root),'Campaign path escapes repository')
    require(not path.exists(),'Campaign already exists; no automatic restart: '+str(path))
    # Check every existing ancestor before any directory creation.
    p=path.parent
    while not p.exists(): p=p.parent
    _check_path(p,directory=True)
    path.mkdir(parents=True,exist_ok=False)
    _check_path(path,directory=True)


def prepare_execution(*,root,case,receipt,files,resolved,bundle,trial,mesh_data,
                      candidate_pin,protocol_pin,source_pins,executable_pin,path_counts,
                      owner_authorizes_execution=False,owner_accepts_incomplete_historical_search=False,
                      owner_confirms_exclusive_window=False):
    """Prepare the original engine's context under a new research authorization.
    The caller verifies the exact candidate and protocol and checks process state.
    This function never launches a solver. A fresh deterministic campaign is required.
    """
    from threadrom.engineering_observations import canonical,digest
    from threadrom.case.serialization import case_sha256,canonical_case_payload
    from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
    from threadrom.factory.fem_factory_registry import FemFactoryRegistry,FemFactoryPriority,FemFactoryJobState
    from threadrom.factory.governed_wave_runner import build_governed_wave_runner
    require(owner_authorizes_execution is True and owner_accepts_incomplete_historical_search is True and owner_confirms_exclusive_window is True,'Explicit owner authorization, residual duplicate-risk acknowledgement and exclusive window required')
    require(path_counts['matching_candidate_identity_count']==0 and not path_counts['scan_has_exclusions'],'Candidate inventory not clear in named scope')
    require(receipt['case_hash']==case_sha256(case) and receipt['case']==canonical_case_payload(case),'Case binding mismatch')
    require(trial.run_id==receipt['trial_run_id'] and trial.trial_index==1,'Trial binding mismatch')
    template=build_governed_wave_execution_contract(campaign_id=CAMPAIGN,wave_token=WAVE,expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    campaign=root/template.campaign_root;auth_path=root/template.owner_authorization_path
    require(not campaign.exists() and not auth_path.parent.exists(),'Existing research campaign or authorization; inspect, do not rerun')
    fresh_directory(campaign,root)
    run_dir=root/template.solver_root/receipt['case_run_id']/trial.run_id
    fresh_directory(run_dir,root)
    deck=run_dir/(trial.run_id+'.inp');mesh=run_dir.parent/'joint.msh';geom=run_dir.parent/'joint.step'
    for suffix,target in (('.inp',deck),('.msh',mesh),('.step',geom)):
        expected=receipt['assets'][files[suffix].name]
        require(sha(files[suffix])==expected,'Source candidate asset changed')
        with files[suffix].open('rb') as src,target.open('xb') as dst:shutil.copyfileobj(src,dst,8*1024*1024)
        require(sha(target)==expected,'Research artifact copy drift')
    case_id='OWNER-R-'+receipt['case_hash'][:16]
    prep={'schema':'threadrom.engineering.owner_research_trial1_binding.v1','record_status':'FINAL','case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'candidate_receipt_sha256':candidate_pin,'research_protocol_sha256':protocol_pin,'case':receipt['case'],'trial_1':{'trial_index':1,'run_id':trial.run_id,'delta_temperature_c':trial.delta_temperature_c},'deck':{'relative_path':deck.relative_to(root).as_posix(),'sha256':sha(deck)},'mesh':{'relative_path':mesh.relative_to(root).as_posix(),'sha256':sha(mesh)},'geometry':{'relative_path':geom.relative_to(root).as_posix(),'sha256':sha(geom)}}
    prep_path=run_dir/'owner_research_trial1_binding.json';prep_sha=publish(prep_path,canonical(prep))
    index={'schema':'threadrom.engineering.owner_research_preparation_index.v1','campaign_id':CAMPAIGN,'wave_id':template.wave_id,'prepared_trials':[{'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'deck_sha256':sha(deck),'preparation_sha256':prep_sha,'preparation_relative_path':prep_path.relative_to(root).as_posix()}]}
    index_path=root/template.preparation_index_path;index_sha=publish(index_path,canonical(index))
    auth={'schema':'threadrom.engineering.owner_research_execution_authorization.v1','campaign_id':CAMPAIGN,'wave_id':template.wave_id,'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'bound_artifacts':{'candidate_receipt_sha256':candidate_pin,'research_protocol_sha256':protocol_pin,'trial1_preparation_sha256':index_sha,'trial1_binding_sha256':prep_sha,'solver_executable_sha256':executable_pin,'execution_adapter_sha256':sha(Path(__file__)), 'source_pins':source_pins},'scope':{'maximum_cases':1,'maximum_trial_index':6,'maximum_concurrent_solver_slots':1,'owner_authorizes_research_execution':True,'owner_accepts_incomplete_historical_search':True,'owner_confirms_exclusive_window':True,'research_only':True,'independent_clearance_issued':False,'historical_physical_equivalence_search_complete':False,'historical_source_inspection_authorized':False,'holdout_access_authorized':False,'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False},'historical_path_inventory':path_counts}
    fresh_directory(auth_path.parent,root);auth_sha=publish(auth_path,canonical(auth))
    contract=build_governed_wave_execution_contract(campaign_id=CAMPAIGN,wave_token=WAVE,expected_owner_authorization_sha256=auth_sha,expected_preparation_index_sha256=index_sha,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    db=root/contract.factory_database_path;fresh_directory(db.parent,root)
    registry=FemFactoryRegistry(db);registry.initialize()
    registry.register_job(case_id=case_id,case_hash=receipt['case_hash'],trial_index=1,run_id=trial.run_id,priority=FemFactoryPriority.HIGH_INFORMATION_DOE)
    registry.transition_job(case_hash=receipt['case_hash'],trial_index=1,new_state=FemFactoryJobState.PREPARED,preparation_record=prep_path.relative_to(root).as_posix())
    context={'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'prepared_row':{'deck_sha256':sha(deck)},'preparation':prep,'preparation_path':prep_path,'resolved':resolved,'mesh_path':mesh,'mesh_sha256':sha(mesh),'mesh_data':mesh_data,'bundle':bundle,'trial1':trial}
    runner=build_governed_wave_runner(repository_root=root,contract=contract)
    require(runner.call('preflight',[context])==0,'Original engine preflight failed')
    require(sha(auth_path)==auth_sha and sha(index_path)==index_sha and sha(prep_path)==prep_sha,'Research authorization changed')
    return runner,context,registry,contract,auth_path,index_path,prep_path


def execute_prepared(*,root,runner,context,registry,contract,auth_path,index_path,prep_path,verify,process_count):
    from threadrom.engineering_observations import canonical
    from threadrom.factory.fem_factory_registry import FemFactoryJobState
    from threadrom.factory.diversified_fem_physics_certificate import recover_governed_physics_certificate,DEFAULT_SOURCE_PATHS,CERTIFICATE_FILENAME
    campaign=root/contract.campaign_root
    require(contract.campaign_id==CAMPAIGN and contract.authorized_case_count==1 and contract.maximum_trial_index==6 and contract.maximum_concurrent_solver_slots==1,'Research execution contract drift')
    require(sha(auth_path)==contract.expected_owner_authorization_sha256 and sha(index_path)==contract.expected_preparation_index_sha256,'Research execution binding drift')
    auth=json.loads(auth_path.read_bytes());index=json.loads(index_path.read_bytes());prep=json.loads(prep_path.read_bytes())
    scope=auth['scope'];row=index['prepared_trials'][0]
    require(auth['bound_artifacts']['execution_adapter_sha256']==sha(Path(__file__)),'Execution adapter drift')
    require(auth['schema']=='threadrom.engineering.owner_research_execution_authorization.v1' and all(scope[k] is True for k in ('owner_authorizes_research_execution','owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window','research_only')) and all(scope[k] is False for k in ('independent_clearance_issued','historical_physical_equivalence_search_complete','historical_source_inspection_authorized','holdout_access_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized')),'Invalid research authority')
    require(len(index['prepared_trials'])==1 and all(auth[k]==row[k]==context[k]==prep[k] for k in ('case_id','case_hash','case_run_id')) and sha(prep_path)==row['preparation_sha256']==auth['bound_artifacts']['trial1_binding_sha256'],'Case or preparation binding drift')
    require(context['preparation']==prep and sha(root/prep['deck']['relative_path'])==prep['deck']['sha256'] and sha(context['mesh_path'])==prep['mesh']['sha256'],'Prepared input drift')
    jobs=registry.list_jobs();require(len(jobs)==1 and jobs[0].state is FemFactoryJobState.PREPARED and jobs[0].lease_owner is None,'Expected fresh single-case PREPARED registry')
    verify();require(process_count()==0,'Another CalculiX process is active')
    marker=campaign/'owner_research_execution_started.json'
    publish(marker,canonical({'schema':'threadrom.engineering.owner_research_execution_started.v1','authorization_sha256':contract.expected_owner_authorization_sha256,'case_hash':context['case_hash'],'automatic_restart_authorized':False}))
    # New owner-research authority checked above; the formal DOE entrypoint and
    # its independent authorization validator remain unchanged and are not used.
    print('=== ORIGINAL ADAPTIVE ENGINE: OWNER RESEARCH ONLY ===',flush=True)
    require(runner.call('execute',[context])==0,'Original engine returned failure')
    jobs=registry.list_jobs();accepted=[j for j in jobs if j.state is FemFactoryJobState.ACCEPTED]
    require(len(accepted)==1 and 1<=len(jobs)<=6 and all(j.case_hash==context['case_hash'] and j.case_id==context['case_id'] and j.lease_owner is None and j.state in (FemFactoryJobState.SOLVED,FemFactoryJobState.ACCEPTED) for j in jobs),'Unexpected final registry state')
    job=accepted[0];require(job.acceptance_record is not None,'Missing acceptance record')
    directory=root/contract.solver_root/context['case_run_id']/job.run_id
    cert=directory/CERTIFICATE_FILENAME
    require((root/job.acceptance_record).resolve()==cert.resolve(),'Certificate path mismatch')
    recovered=recover_governed_physics_certificate(repo_root=root,run_dir=directory,case_id=context['case_id'],case_hash=context['case_hash'],case_run_id=context['case_run_id'],run_id=job.run_id,trial_index=job.trial_index,source_paths=tuple(DEFAULT_SOURCE_PATHS)+('src/threadrom/factory/governed_wave_runner.py',))
    require(recovered is not None,'Original certificate recovery failed')
    verify()
    result={'schema':'threadrom.engineering.owner_research_completion.v1','status':'OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED','campaign_id':contract.campaign_id,'wave_id':contract.wave_id,'case_hash':context['case_hash'],'case_run_id':context['case_run_id'],'accepted_run_id':job.run_id,'accepted_trial_index':job.trial_index,'trial_count':len(jobs),'authorization_sha256':contract.expected_owner_authorization_sha256,'preparation_index_sha256':contract.expected_preparation_index_sha256,'certificate_relative_path':cert.relative_to(root).as_posix(),'certificate_sha256':sha(cert),'independent_clearance_issued':False,'formal_numerical_qualification':False,'historical_source_inspection_authorized':False,'holdout_access_authorized':False,'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False,'prospective_prediction_error_applicable':False}
    result_sha=publish(campaign/'owner_research_completion.json',canonical(result))
    return {**result,'completion_sha256':result_sha}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--root',required=True,type=Path);a.add_argument('--registry-directory',required=True,type=Path)
    for flag in ('owner-authorizes-research-execution','owner-accepts-incomplete-historical-search','owner-confirms-exclusive-window'):
        a.add_argument('--'+flag,required=True,action='store_true')
    args=a.parse_args();root=args.root.resolve(strict=True)
    require(os.name=='nt' and root==Path(r'D:\ThreadROM').resolve(),'Windows repository scope mismatch')
    p=load_helper('threadrom_e1_owner_research_preparation_v1.py');inv=load_helper('threadrom_e1_prospective_path_inventory_v1.py')
    p.checkpoint(root);sys.path[:0]=[str(root/'src'),str(root)]
    from threadrom.engineering_gateway import _file
    from threadrom.engineering_observation_registry import _check_path,_database_path
    from threadrom.engineering_observations import canonical,_object,_constant
    from threadrom.engineering_single_case_runner import _read_candidate,ENGINE,RESULT_POLICY
    from threadrom.factory.diversified_fem_physics_certificate import DEFAULT_SOURCE_PATHS
    from threadrom.solver.complete_joint_calculix_transfer import load_complete_joint_calculix_transfer_definition
    from threadrom.factory.governed_wave_runtime import configure_process_stdio
    from threadrom.factory.production_doe_launch_fence import count_running_ccx
    configure_process_stdio()
    d=args.registry_directory;db=_database_path(root,d)
    candidate=Path(r'D:\TRM_RPREP_35d65211')
    proposal=d/f'prospective_case_review_{p.PROPOSAL}.json';freeze=d/f'prospective_prediction_freeze_{p.PROPOSAL}.json'
    protected={proposal:p.PROPOSAL,freeze:p.FREEZE,d/f'successor_review_{p.W06}.json':p.W06,db:None,candidate/'preparation_receipt.json':RECEIPT,candidate/'owner_research_preparation.json':PROTOCOL,root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json':None}
    for path,h in list(protected.items()):
        _check_path(path,directory=False);actual=sha(path);require(h is None or h==actual,'Protected artifact mismatch: '+str(path));protected[path]=actual
    def read(path):
        raw=path.read_bytes();v=json.loads(raw,object_pairs_hook=_object,parse_constant=_constant);require(canonical(v)==raw,'Noncanonical receipt');return v
    case=p.candidate();p.check_proposal(read(proposal),read(freeze),case)
    protocol=read(candidate/'owner_research_preparation.json')
    require(protocol==p.protocol({'receipt_sha256':RECEIPT,'deck_sha256':DECK}),'Preparation protocol mismatch')
    pins=dict(p.PINS)
    for rel in (*DEFAULT_SOURCE_PATHS,ENGINE):
        actual=sha(_file(root,rel));require(rel not in pins or pins[rel]==actual,'Certificate source drift: '+rel);pins[rel]=actual
    # Pin all imported repo source files by committed worktree state, with exact
    # byte fingerprints for the relevant engine/certificate inputs above.
    transfer=load_complete_joint_calculix_transfer_definition(_file(root,'config/complete_joint_calculix_transfer.toml'))
    executable=transfer.executable_relative_path;require(not executable.is_absolute() and not executable.drive and '..' not in executable.parts,'Unsafe solver path')
    exe=_file(root,executable.as_posix());require(exe.name.lower()=='ccx.exe' and exe.stat().st_size>0,'Expected installed CalculiX executable')
    executable_pin=sha(exe);pins[executable.as_posix()]=executable_pin
    def verify():
        p.checkpoint(root)
        for rel,h in pins.items():require(sha(_file(root,rel))==h,'Pinned source drift: '+rel)
        for path,h in protected.items():require(sha(path)==h,'Protected artifact changed: '+str(path))
    verify();require(count_running_ccx()==0,'Existing CalculiX process active')
    require(shutil.disk_usage(root).free>=100*1024**3,'Less than 100 GiB free; research run blocked')
    counts=inv.inventory(root/'simulations');require(not counts['scan_has_exclusions'] and counts['matching_candidate_identity_count']==0,'Candidate path match or incomplete filesystem scan')
    print('PASS: Existing named-identity search repeated; legacy equivalence remains unverified.',flush=True)
    r,files,resolved,bundle,trial,mesh_data=_read_candidate(root,candidate,case,RECEIPT,p.NUT,p.PINS[RESULT_POLICY])
    require(sha(files['.inp'])==DECK and r['case_run_id']==p.RUN,'Actual prospective deck mismatch')
    for asset in files.values():protected[asset]=sha(asset)
    verify()
    try:
        runner,context,registry,contract,auth,index,prep=prepare_execution(root=root,case=case,receipt=r,files=files,resolved=resolved,bundle=bundle,trial=trial,mesh_data=mesh_data,candidate_pin=RECEIPT,protocol_pin=PROTOCOL,source_pins=pins,executable_pin=executable_pin,path_counts=counts,owner_authorizes_execution=args.owner_authorizes_research_execution,owner_accepts_incomplete_historical_search=args.owner_accepts_incomplete_historical_search,owner_confirms_exclusive_window=args.owner_confirms_exclusive_window)
        print('RESEARCH_AUTHORIZATION_SHA256: '+contract.expected_owner_authorization_sha256,flush=True)
        print('RESEARCH_CAMPAIGN: '+str(root/contract.campaign_root),flush=True)
        result=execute_prepared(root=root,runner=runner,context=context,registry=registry,contract=contract,auth_path=auth,index_path=index,prep_path=prep,verify=verify,process_count=count_running_ccx)
        print('RECEIPT_JSON: '+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    finally:
        verify()
    print('PASS: Protected engineering artifacts unchanged. NO FORMAL ADMISSION / NO TRAINING')

if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr);print('Preserve the research campaign; do not delete, retry or restart automatically.',file=sys.stderr);sys.exit(1)
