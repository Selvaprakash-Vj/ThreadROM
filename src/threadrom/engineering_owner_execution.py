"""Bounded reusable owner-research single-case execution, never formal admission.

Plan is read-only. Execution requires explicit approval of its exact digest,
clean committed source, a pinned prepared candidate and a trusted prior catalog.
A completed campaign can be handed off again; incomplete campaigns never rerun
automatically. Caller must serialize all evidence, source and solver writers.
No protected labels, formal training or automatic model promotion.
"""
from __future__ import annotations
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.contract import AnalysisSelection
from threadrom.case.serialization import case_sha256, canonical_case_payload
from threadrom.case.resolver import resolve_case
from threadrom.engineering_request import CATALOG, _project
from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file
from threadrom.engineering_observations import canonical, digest, _checked_json, DOMAIN
from threadrom.engineering_observation_registry import _check_path, _database_path
from threadrom.engineering_atlas_versions import _load_parent
from threadrom.engineering_owner_handoff import load_owner_catalog, complete_owner_handoff
from threadrom.engineering_owner_registration import SOURCE_PATHS
from threadrom.engineering_single_case_runner import _read_candidate, ENGINE, RESULT_POLICY
from threadrom.factory.fem_case_preparation import derive_fem_case_preparation
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.factory.rom_dataset_applicability import evaluate_rom_case_applicability
from threadrom.factory.production_doe_launch_fence import count_running_ccx
from threadrom.solver.complete_joint_calculix_transfer import load_complete_joint_calculix_transfer_definition

ADAPTER = 'src/threadrom/engineering_owner_execution.py'
REQUIRED = {*SOURCE_PATHS, ATLAS, POLICY, DOMAIN, ADAPTER,
    'src/threadrom/engineering_single_case.py', 'src/threadrom/engineering_single_case_runner.py',
    'src/threadrom/engineering_owner_registration.py', 'src/threadrom/engineering_owner_handoff.py',
    'src/threadrom/engineering_request.py', 'src/threadrom/engineering_owner_evidence.py',
    'src/threadrom/factory/windows_process_adjudication.py',
    'src/threadrom/factory/diversified_parallel_admission.py',
    'src/threadrom/factory/production_doe_launch_fence.py',
    'src/threadrom/factory/governed_wave_runtime.py',
    'src/threadrom/factory/fem_factory_registry.py'}

def require(ok,message):
    if not ok: raise RuntimeError(message)

def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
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


def _prepare_execution(*,campaign_id,wave,root,case,receipt,files,resolved,bundle,trial,mesh_data,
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
    require(campaign_id==_campaign(receipt['case_hash']) and wave=='W01','Invalid deterministic campaign identity')
    require(receipt['case_hash']==case_sha256(case) and receipt['case']==canonical_case_payload(case),'Case binding mismatch')
    require(trial.run_id==receipt['trial_run_id'] and trial.trial_index==1,'Trial binding mismatch')
    template=build_governed_wave_execution_contract(campaign_id=campaign_id,wave_token=wave,expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    campaign=root/template.campaign_root;auth_path=root/template.owner_authorization_path
    require(not campaign.exists() and not auth_path.parent.exists(),'Existing research campaign or authorization; inspect, do not rerun')
    fresh_directory(campaign,root)
    run_dir=root/template.solver_root/receipt['case_run_id']/trial.run_id
    fresh_directory(run_dir,root)
    deck=run_dir/(trial.run_id+'.inp');mesh=run_dir.parent/'joint.msh';geom=run_dir.parent/'joint.step'
    for suffix,target in (('.inp',deck),('.msh',mesh),('.step',geom)):
        expected=receipt['assets'][files[suffix].relative_to(files['.inp'].parent).as_posix()]
        require(sha(files[suffix])==expected,'Source candidate asset changed')
        with files[suffix].open('rb') as src,target.open('xb') as dst:shutil.copyfileobj(src,dst,8*1024*1024)
        require(sha(target)==expected,'Research artifact copy drift')
    case_id='OWNER-R-'+receipt['case_hash'][:16]
    prep={'schema':'threadrom.engineering.owner_research_trial1_binding.v1','record_status':'FINAL','case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'candidate_receipt_sha256':candidate_pin,'research_protocol_sha256':protocol_pin,'case':receipt['case'],'trial_1':{'trial_index':1,'run_id':trial.run_id,'delta_temperature_c':trial.delta_temperature_c},'deck':{'relative_path':deck.relative_to(root).as_posix(),'sha256':sha(deck)},'mesh':{'relative_path':mesh.relative_to(root).as_posix(),'sha256':sha(mesh)},'geometry':{'relative_path':geom.relative_to(root).as_posix(),'sha256':sha(geom)}}
    prep_path=run_dir/'owner_research_trial1_binding.json';prep_sha=publish(prep_path,canonical(prep))
    index={'schema':'threadrom.engineering.owner_research_preparation_index.v1','campaign_id':campaign_id,'wave_id':template.wave_id,'prepared_trials':[{'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'deck_sha256':sha(deck),'preparation_sha256':prep_sha,'preparation_relative_path':prep_path.relative_to(root).as_posix()}]}
    index_path=root/template.preparation_index_path;index_sha=publish(index_path,canonical(index))
    auth={'schema':'threadrom.engineering.owner_research_execution_authorization.v1','campaign_id':campaign_id,'wave_id':template.wave_id,'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'bound_artifacts':{'candidate_receipt_sha256':candidate_pin,'research_protocol_sha256':protocol_pin,'trial1_preparation_sha256':index_sha,'trial1_binding_sha256':prep_sha,'solver_executable_sha256':executable_pin,'execution_adapter_sha256':sha(Path(__file__)), 'source_pins':source_pins},'scope':{'maximum_cases':1,'maximum_trial_index':6,'maximum_concurrent_solver_slots':1,'owner_authorizes_research_execution':True,'owner_accepts_incomplete_historical_search':True,'owner_confirms_exclusive_window':True,'research_only':True,'independent_clearance_issued':False,'historical_physical_equivalence_search_complete':False,'historical_source_inspection_authorized':False,'holdout_access_authorized':False,'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False},'historical_path_inventory':path_counts}
    fresh_directory(auth_path.parent,root);auth_sha=publish(auth_path,canonical(auth))
    contract=build_governed_wave_execution_contract(campaign_id=campaign_id,wave_token=wave,expected_owner_authorization_sha256=auth_sha,expected_preparation_index_sha256=index_sha,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    db=root/contract.factory_database_path;fresh_directory(db.parent,root)
    registry=FemFactoryRegistry(db);registry.initialize()
    registry.register_job(case_id=case_id,case_hash=receipt['case_hash'],trial_index=1,run_id=trial.run_id,priority=FemFactoryPriority.HIGH_INFORMATION_DOE)
    registry.transition_job(case_hash=receipt['case_hash'],trial_index=1,new_state=FemFactoryJobState.PREPARED,preparation_record=prep_path.relative_to(root).as_posix())
    context={'case_id':case_id,'case_hash':receipt['case_hash'],'case_run_id':receipt['case_run_id'],'prepared_row':{'deck_sha256':sha(deck)},'preparation':prep,'preparation_path':prep_path,'resolved':resolved,'mesh_path':mesh,'mesh_sha256':sha(mesh),'mesh_data':mesh_data,'bundle':bundle,'trial1':trial}
    runner=build_governed_wave_runner(repository_root=root,contract=contract)
    require(runner.call('preflight',[context])==0,'Original engine preflight failed')
    require(sha(auth_path)==auth_sha and sha(index_path)==index_sha and sha(prep_path)==prep_sha,'Research authorization changed')
    return runner,context,registry,contract,auth_path,index_path,prep_path


def _execute_prepared(*,root,runner,context,registry,contract,auth_path,index_path,prep_path,verify,process_count):
    from threadrom.engineering_observations import canonical
    from threadrom.factory.fem_factory_registry import FemFactoryJobState
    from threadrom.factory.diversified_fem_physics_certificate import recover_governed_physics_certificate,DEFAULT_SOURCE_PATHS,CERTIFICATE_FILENAME
    campaign=root/contract.campaign_root
    require(contract.campaign_id==_campaign(context['case_hash']) and contract.authorized_case_count==1 and contract.maximum_trial_index==6 and contract.maximum_concurrent_solver_slots==1,'Research execution contract drift')
    require(sha(auth_path)==contract.expected_owner_authorization_sha256 and sha(index_path)==contract.expected_preparation_index_sha256,'Research execution binding drift')
    auth=json.loads(auth_path.read_bytes());index=json.loads(index_path.read_bytes());prep=json.loads(prep_path.read_bytes())
    scope=auth['scope'];row=index['prepared_trials'][0]
    require(auth['bound_artifacts']['execution_adapter_sha256']==sha(Path(__file__)),'Execution adapter drift')
    require(sha(campaign/'owner_execution_plan.json')==auth['bound_artifacts']['research_protocol_sha256'],'Execution plan binding drift')
    require(auth['schema']=='threadrom.engineering.owner_research_execution_authorization.v1' and all(scope[k] is True for k in ('owner_authorizes_research_execution','owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window','research_only')) and all(scope[k] is False for k in ('independent_clearance_issued','historical_physical_equivalence_search_complete','historical_source_inspection_authorized','holdout_access_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized')),'Invalid research authority')
    require(len(index['prepared_trials'])==1 and all(auth[k]==row[k]==context[k]==prep[k] for k in ('case_id','case_hash','case_run_id')) and sha(prep_path)==row['preparation_sha256']==auth['bound_artifacts']['trial1_binding_sha256'],'Case or preparation binding drift')
    require(context['preparation']==prep and sha(root/prep['deck']['relative_path'])==prep['deck']['sha256'] and sha(context['mesh_path'])==prep['mesh']['sha256'] and sha(root/prep['geometry']['relative_path'])==prep['geometry']['sha256'],'Prepared input drift')
    jobs=registry.list_jobs();require(len(jobs)==1 and jobs[0].state is FemFactoryJobState.PREPARED and jobs[0].lease_owner is None,'Expected fresh single-case PREPARED registry')
    verify();require(process_count()==0,'Another CalculiX process is active')
    marker=campaign/'owner_research_execution_started.json'
    publish(marker,canonical({'schema':'threadrom.engineering.owner_research_execution_started.v1','authorization_sha256':contract.expected_owner_authorization_sha256,'case_hash':context['case_hash'],'automatic_restart_authorized':False}))
    # New owner-research authority checked above; the formal DOE entrypoint and
    # its independent authorization validator remain unchanged and are not used.
    print('=== ORIGINAL ADAPTIVE ENGINE: OWNER RESEARCH ONLY ===',flush=True)
    require(runner.call('execute',[context])==0,'Original engine returned failure')
    return _finalize_accepted(root=root,context=context,registry=registry,contract=contract,verify=verify)


def _finalize_accepted(*,root,context,registry,contract,verify):
    from threadrom.factory.fem_factory_registry import FemFactoryJobState
    from threadrom.factory.diversified_fem_physics_certificate import recover_governed_physics_certificate,DEFAULT_SOURCE_PATHS,CERTIFICATE_FILENAME
    campaign=root/contract.campaign_root
    jobs=registry.list_jobs();accepted=[j for j in jobs if j.state is FemFactoryJobState.ACCEPTED]
    require(len(accepted)==1 and 1<=len(jobs)<=6 and sorted(j.trial_index for j in jobs)==list(range(1,len(jobs)+1)) and accepted[0].trial_index==len(jobs) and all(j.case_hash==context['case_hash'] and j.case_id==context['case_id'] and j.lease_owner is None and j.state in (FemFactoryJobState.SOLVED,FemFactoryJobState.ACCEPTED) for j in jobs),'Unexpected final registry state')
    job=accepted[0];require(job.acceptance_record is not None,'Missing acceptance record')
    directory=root/contract.solver_root/context['case_run_id']/job.run_id
    cert=directory/CERTIFICATE_FILENAME
    require((root/job.acceptance_record).resolve()==cert.resolve(),'Certificate path mismatch')
    recovered=recover_governed_physics_certificate(repo_root=root,run_dir=directory,case_id=context['case_id'],case_hash=context['case_hash'],case_run_id=context['case_run_id'],run_id=job.run_id,trial_index=job.trial_index,source_paths=tuple(DEFAULT_SOURCE_PATHS)+('src/threadrom/factory/governed_wave_runner.py',))
    require(recovered is not None,'Original certificate recovery failed')
    verify()
    result={'schema':'threadrom.engineering.owner_research_completion.v1','status':'OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED','campaign_id':contract.campaign_id,'wave_id':contract.wave_id,'case_hash':context['case_hash'],'case_run_id':context['case_run_id'],'accepted_run_id':job.run_id,'accepted_trial_index':job.trial_index,'trial_count':len(jobs),'authorization_sha256':contract.expected_owner_authorization_sha256,'preparation_index_sha256':contract.expected_preparation_index_sha256,'certificate_relative_path':cert.relative_to(root).as_posix(),'certificate_sha256':sha(cert),'independent_clearance_issued':False,'formal_numerical_qualification':False,'historical_source_inspection_authorized':False,'holdout_access_authorized':False,'dataset_admission_authorized':False,'training_authorized':False,'production_promotion_authorized':False,'prospective_prediction_error_applicable':False}
    raw=canonical(result)
    from threadrom.engineering_owner_registration import publish_exact
    publish_exact(campaign/'owner_research_completion.json',raw)
    result_sha=digest(raw)
    return {**result,'completion_sha256':result_sha}



def _campaign(case_hash):
    require(_digest(case_hash), 'Invalid case identity')
    return 'TRM-OWNER-'+case_hash[:24]


def _checkpoint(root, expected):
    require(isinstance(expected,str) and re.fullmatch(r'[0-9a-f]{40}',expected), 'Explicit Git checkpoint required')
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args]).strip()
    require(git('rev-parse','HEAD').decode()==expected and not git('status','--porcelain','--untracked-files=no'), 'Committed clean source checkpoint required')
    # The execution adapter and required code must be tracked, not an unreviewed
    # script accidentally supplied by a different PYTHONPATH.
    for rel in REQUIRED:
        if rel.endswith('.py'):
            require(git('ls-files','--',rel)==rel.encode(), 'Untracked execution source: '+rel)


def _variants(case):
    hashes, runs = set(), set()
    for mode in CalculationMode:
        for fidelity in AnalysisFidelity:
            c=replace(case,analysis=AnalysisSelection(mode,fidelity))
            hashes.add(case_sha256(c))
            runs.add(derive_fem_case_preparation(resolve_case(c,material_catalog=CATALOG)).identity.run_id)
    return hashes, runs


def _inventory(simulations, runs):
    # No manifest contents, membership or historical response access.
    _check_path(simulations,directory=True)
    pattern=re.compile(r'(?<![A-Za-z0-9])(?:'+'|'.join(sorted(runs))+r')(?![A-Za-z0-9])',re.I)
    todo=[simulations]; seen=0; hits=set()
    while todo:
        directory=todo.pop();seen+=1
        with os.scandir(directory) as entries:
            for e in entries:
                s=e.stat(follow_symlinks=False)
                require(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400,'Incomplete path inventory: linked entry')
                match=pattern.search(e.name)
                if match: hits.add(match.group(0).lower())
                if stat.S_ISDIR(s.st_mode): todo.append(Path(e.path))
                else: require(stat.S_ISREG(s.st_mode),'Incomplete path inventory: special entry')
    return {'directories_visited':seen,'candidate_run_identity_count':len(runs),'matching_candidate_identity_count':len(hits),
            'scan_has_exclusions':False,'manifest_contents_read':0,'physical_equivalence_search_complete':False}


def _build_plan(*, repo_root, case, candidate_directory, expected_receipt_sha256,
                nut_mesh_policy_path, expected_checkpoint, source_pins,
                expected_successor_sha256, registry_directory, expected_catalog_sha256,
                owner_confirms_exclusive_window=False):
    require(owner_confirms_exclusive_window is True,'Explicit exclusive window required')
    root=Path(repo_root).absolute();_check_path(root,directory=True)
    root=root.resolve(strict=True);candidate=Path(candidate_directory).absolute()
    directory=Path(registry_directory).absolute();db=_database_path(root,directory)
    require(case.analysis.calculation_mode in (CalculationMode.AUTO,CalculationMode.FEM) and
            case.analysis.fidelity is not AnalysisFidelity.CERTIFICATION,'Only bounded owner research FEM requests')
    _checkpoint(root,expected_checkpoint)
    require(type(source_pins) is dict and REQUIRED <= source_pins.keys(),'Missing explicit execution source pins')
    pins=dict(source_pins)
    def verify_pins():
        _checkpoint(root,expected_checkpoint)
        for rel,h in pins.items(): require(_digest(h) and sha(_file(root,rel))==h,'Execution source drift: '+rel)
    verify_pins()
    require(Path(__file__).resolve()==_file(root,ADAPTER),'Unexpected execution adapter origin')
    atlas,_,lineage=_load_parent(root,expected_successor_sha256,pins[ATLAS],pins[POLICY])
    for rel,h in lineage:
        require(rel not in pins or pins[rel]==h,'Conflicting atlas lineage pin');pins[rel]=h
    previous=load_owner_catalog(root=root,registry_directory=directory,
        expected_catalog_sha256=expected_catalog_sha256,owner_authorizes_research_query=True)
    hashes,runs=_variants(case)
    require(not any(r['case_hash'] in hashes or r['case_run_id'] in runs for r in atlas['cases']) and
        not any(p.case_hash in hashes for p in previous),'Existing registered identity; reuse or review, do not solve')
    require(_project(case) is not None and evaluate_rom_case_applicability(engineering_inputs=_project(case),
        supported_domain=_checked_json(root,DOMAIN,pins[DOMAIN])).passed,'Outside bounded current research domain')
    r,files,resolved,bundle,trial,mesh_data=_read_candidate(root,candidate,case,expected_receipt_sha256,
        nut_mesh_policy_path,pins[RESULT_POLICY])
    for rel,h in r['source_pins'].items():
        require(rel not in pins or pins[rel]==h,'Conflicting candidate pin');pins[rel]=h
    transfer=load_complete_joint_calculix_transfer_definition(_file(root,'config/complete_joint_calculix_transfer.toml'))
    exe=transfer.executable_relative_path.as_posix()
    require(exe in pins and Path(exe).name.lower()=='ccx.exe' and _file(root,exe).stat().st_size>0,'Missing trusted solver executable pin')
    candidate_pin=expected_receipt_sha256
    protected={candidate/'preparation_receipt.json':candidate_pin,
               **{p:r['assets'][p.relative_to(candidate).as_posix()] for p in files.values()},
               directory/('owner_evidence_catalog_'+expected_catalog_sha256+'.json'):expected_catalog_sha256}
    # Hash only the private observation database; never open its labels.
    if db.exists(): protected[db]=sha(db)
    def verify():
        verify_pins()
        for p,h in protected.items():
            _check_path(p,directory=False);require(sha(p)==h,'Protected input drift: '+str(p))
        require(db.exists()==(db in protected),'Observation database existence changed')
    verify()
    counts=_inventory(root/'simulations',runs)
    require(counts['matching_candidate_identity_count']==0,'Candidate named path already exists; no rerun')
    require(count_running_ccx()==0,'Another CalculiX process is active')
    require(shutil.disk_usage(root).free>=100*1024**3,'Less than 100 GiB free; research run blocked')
    campaign=_campaign(r['case_hash']);wave='W01'
    template=build_governed_wave_execution_contract(campaign_id=campaign,wave_token=wave,
        expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,
        authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    require(not (root/template.campaign_root).exists() and not (root/template.owner_authorization_path).parent.exists(),'Existing campaign; inspect, do not restart')
    plan={'schema':'threadrom.engineering.owner_execution_plan.v1','checkpoint':expected_checkpoint,
        'case':r['case'],'case_hash':r['case_hash'],'case_run_id':r['case_run_id'],
        'campaign_id':campaign,'wave':wave,'candidate_directory':str(candidate),'candidate_receipt_sha256':candidate_pin,
        'catalog_sha256':expected_catalog_sha256,'registry_directory':str(directory),
        'successor_sha256':expected_successor_sha256,'source_pins':dict(sorted(pins.items())),
        'solver_executable_sha256':pins[exe],'observation_database_sha256':protected.get(db),'inventory':counts,'maximum_trials':6,'maximum_concurrent_solvers':1,
        'research_only':True,'historical_equivalence_search_complete':False,
        'solver_launch_authorized':False,'training_authorized':False,'formal_admission_authorized':False}
    verify()
    return plan, (root, directory, r, files, resolved, bundle, trial, mesh_data, verify)


def plan_owner_execution(**request):
    """Return a deterministic read-only plan; no launch authority."""
    plan,_=_build_plan(**request)
    return {'plan':plan,'plan_sha256':digest(canonical(plan))}


def run_owner_case(*,expected_plan_sha256,owner_authorizes_research_execution=False,
                   owner_accepts_incomplete_historical_search=False,
                   owner_authorizes_private_write=False,**request):
    """Explicitly approved one-shot adaptive execution followed by evidence handoff.

    No retry of a partial or existing campaign. If completion exists but the
    handoff fails, use complete_owner_handoff with its exact completion pin.
    """
    require(owner_authorizes_research_execution is True and owner_accepts_incomplete_historical_search is True
        and owner_authorizes_private_write is True,'Explicit execution, residual duplicate risk and private write authorization required')
    plan,data=_build_plan(**request)
    require(_digest(expected_plan_sha256) and digest(canonical(plan))==expected_plan_sha256,'Execution plan SHA drift')
    root,directory,r,files,resolved,bundle,trial,mesh_data,verify=data
    verify()
    runner,context,registry,contract,auth,index,prep=_prepare_execution(
        campaign_id=plan['campaign_id'],wave=plan['wave'],root=root,case=request['case'],receipt=r,files=files,
        resolved=resolved,bundle=bundle,trial=trial,mesh_data=mesh_data,candidate_pin=plan['candidate_receipt_sha256'],
        protocol_pin=expected_plan_sha256,source_pins=plan['source_pins'],executable_pin=plan['solver_executable_sha256'],
        path_counts=plan['inventory'],owner_authorizes_execution=True,owner_accepts_incomplete_historical_search=True,
        owner_confirms_exclusive_window=True)
    publish(root/contract.campaign_root/'owner_execution_plan.json',canonical(plan))
    print('OWNER_EXECUTION_PLAN_SHA256: '+expected_plan_sha256,flush=True)
    print('OWNER_EXECUTION_AUTHORIZATION_SHA256: '+contract.expected_owner_authorization_sha256,flush=True)
    print('OWNER_EXECUTION_PREPARATION_INDEX_SHA256: '+contract.expected_preparation_index_sha256,flush=True)
    try:
        result=_execute_prepared(root=root,runner=runner,context=context,registry=registry,contract=contract,
            auth_path=auth,index_path=index,prep_path=prep,verify=verify,process_count=count_running_ccx)
        # Completion is durable before registration; failed handoff never reruns.
        handoff=complete_owner_handoff(root=root,registry_directory=directory,campaign=plan['campaign_id'],wave=plan['wave'],
            completion_sha=result['completion_sha256'],previous_catalog_sha256=plan['catalog_sha256'],
            owner_authorizes_private_write=True,owner_confirms_exclusive_window=True)
        return {'completion':result,'handoff':asdict(handoff),'training_authorized':False,'production_use_authorized':False}
    finally:
        verify()


def recover_accepted_owner_case(*,repo_root,case_hash,expected_plan_sha256,
                                expected_authorization_sha256,expected_preparation_index_sha256,
                                owner_authorizes_private_write=False,owner_confirms_exclusive_window=False):
    """Recover an already ACCEPTED campaign only. Never invoke or resume a solver.

    This is not a recovery of running, failed, partially solved or unaccepted
    jobs. Those remain blocked for separate investigation. Trusted pins must
    come from the approved original plan and launch receipt.
    """
    from threadrom.engineering_owner_registration import read, checked
    from threadrom.factory.fem_factory_registry import FemFactoryRegistry
    require(owner_authorizes_private_write is True and owner_confirms_exclusive_window is True,'Explicit recovery authority required')
    root=Path(repo_root).absolute();_check_path(root,directory=True);root=root.resolve(strict=True)
    contract=build_governed_wave_execution_contract(campaign_id=_campaign(case_hash),wave_token='W01',
        expected_owner_authorization_sha256=expected_authorization_sha256,
        expected_preparation_index_sha256=expected_preparation_index_sha256,
        authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    base=contract.campaign_root
    p=read(root,base/'owner_execution_plan.json',expected_plan_sha256)
    require(p['schema']=='threadrom.engineering.owner_execution_plan.v1' and p['case_hash']==case_hash and
            p['campaign_id']==contract.campaign_id and p['wave']=='W01' and p['research_only'] is True and
            p['formal_admission_authorized'] is False and p['training_authorized'] is False and p['solver_launch_authorized'] is False,'Invalid recovery plan')
    auth=read(root,contract.owner_authorization_path,expected_authorization_sha256)
    idx=read(root,contract.preparation_index_path,expected_preparation_index_sha256)
    bound=auth['bound_artifacts'];scope=auth['scope']
    require(auth['schema']=='threadrom.engineering.owner_research_execution_authorization.v1' and auth['campaign_id']==contract.campaign_id and auth['wave_id']==contract.wave_id and
        all(scope[k] is True for k in ('owner_authorizes_research_execution','owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window','research_only')) and
        all(scope[k] is False for k in ('independent_clearance_issued','historical_physical_equivalence_search_complete','historical_source_inspection_authorized','holdout_access_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized')) and
        (scope['maximum_cases'],scope['maximum_trial_index'],scope['maximum_concurrent_solver_slots'])==(1,6,1) and
        bound['source_pins']==p['source_pins'] and bound['research_protocol_sha256']==expected_plan_sha256 and
        bound['trial1_preparation_sha256']==expected_preparation_index_sha256 and bound['execution_adapter_sha256']==sha(Path(__file__)), 'Recovery authority mismatch')
    require(idx['schema']=='threadrom.engineering.owner_research_preparation_index.v1' and idx['campaign_id']==contract.campaign_id and idx['wave_id']==contract.wave_id and len(idx['prepared_trials'])==1,'Recovery index mismatch')
    row=idx['prepared_trials'][0];context={'case_id':'OWNER-R-'+case_hash[:16],'case_hash':case_hash,'case_run_id':p['case_run_id']}
    require(re.fullmatch(r'trm_fem_[0-9a-f]{12}',context['case_run_id']) is not None,'Invalid recovery run identity')
    require(all(auth[k]==row[k]==v for k,v in context.items()),'Recovery case identity mismatch')
    prep_rel=contract.solver_root/context['case_run_id']/(context['case_run_id']+'_cal_01')/'owner_research_trial1_binding.json'
    require(row['preparation_relative_path']==prep_rel.as_posix() and row['preparation_sha256']==bound['trial1_binding_sha256'],'Recovery preparation mismatch')
    prep=read(root,prep_rel,row['preparation_sha256'])
    require(all(prep[k]==v for k,v in context.items()) and prep['case']==p['case'] and prep['research_protocol_sha256']==expected_plan_sha256,'Recovery canonical binding drift')
    marker_raw=canonical({'schema':'threadrom.engineering.owner_research_execution_started.v1','authorization_sha256':expected_authorization_sha256,'case_hash':case_hash,'automatic_restart_authorized':False})
    checked(root,base/'owner_research_execution_started.json',digest(marker_raw))
    db_path=checked(root,contract.factory_database_path);db_sha=sha(db_path)
    directory=Path(p['registry_directory']);private_db=_database_path(root,directory)
    catalog=directory/('owner_evidence_catalog_'+p['catalog_sha256']+'.json')
    _check_path(catalog,directory=False)
    def verify():
        _checkpoint(root,p['checkpoint'])
        for rel,h in p['source_pins'].items():require(sha(_file(root,rel))==h,'Recovery source drift: '+rel)
        for k in ('deck','mesh','geometry'):checked(root,prep[k]['relative_path'],prep[k]['sha256'])
        for rel,h in ((base/'owner_execution_plan.json',expected_plan_sha256),(contract.owner_authorization_path,expected_authorization_sha256),(contract.preparation_index_path,expected_preparation_index_sha256),(prep_rel,row['preparation_sha256'])):checked(root,rel,h)
        require(sha(db_path)==db_sha and sha(catalog)==p['catalog_sha256'],'Recovery registry or catalog drift')
        require((_sha_private(private_db))==p['observation_database_sha256'],'Private observation registry drift')
    def _sha_private(path):return sha(path) if path.exists() else None
    for suffix in ('-journal','-wal','-shm'):
        require(not Path(str(db_path)+suffix).exists(),'Unresolved registry journal; recovery blocked')
    verify();require(count_running_ccx()==0,'Another CalculiX process is active')
    result=_finalize_accepted(root=root,context=context,registry=FemFactoryRegistry(db_path),contract=contract,verify=verify)
    handoff=complete_owner_handoff(root=root,registry_directory=directory,campaign=contract.campaign_id,wave='W01',
        completion_sha=result['completion_sha256'],previous_catalog_sha256=p['catalog_sha256'],owner_authorizes_private_write=True,owner_confirms_exclusive_window=True)
    verify()
    return {'completion':result,'handoff':asdict(handoff),'solver_launch_authorized':False,'training_authorized':False,'production_use_authorized':False}
