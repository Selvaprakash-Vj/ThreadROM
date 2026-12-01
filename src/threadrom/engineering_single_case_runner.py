"""Bind a verified canonical CAL_01 candidate to the original adaptive engine.

The only public entrypoint is an isolated, non-executable engine preflight.
No production factory database, owner authorization, executable, source labels,
or solver invocation is created. A QA PREPARED row is not launch authority.
"""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import shutil

from threadrom import engineering_single_case as sc
from threadrom.case.contract import ThreadROMCase
from threadrom.case.serialization import canonical_case_payload, case_sha256
from threadrom.case.resolver import resolve_case
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.engineering_gateway import _require, _digest, _sha, _file
from threadrom.engineering_observations import canonical, digest, _object, _constant
from threadrom.engineering_observation_registry import _check_path
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.factory.governed_wave_runner import build_governed_wave_runner
from threadrom.factory.fem_factory_registry import FemFactoryRegistry, FemFactoryPriority, FemFactoryJobState
from threadrom.factory.preload_calibration_campaign import derive_initial_preload_calibration_trial

ENGINE='src/threadrom/factory/governed_wave_runner.py'
ENGINE_SHA='b944340afe9c94d1b2f0e503913745c11d79d285883147520bed99479bf13128'
RESULT_POLICY='config/fem_result_extraction.toml'
RUNNER_POLICIES=('config/complete_joint_calculix_transfer.toml','config/complete_joint_contact.toml',
                 'config/complete_joint_boundary_regions.toml','config/complete_joint_preload.toml',RESULT_POLICY)
STATUS='SINGLE_CASE_ORIGINAL_ENGINE_PREFLIGHT_PASS_EXECUTION_BLOCKED'


def _read_candidate(root, candidate, case, expected_receipt_sha256, nut_path, result_pin):
    _require(isinstance(case,ThreadROMCase) and _digest(expected_receipt_sha256) and _digest(result_pin), 'Explicit case and authority pins required')
    candidate=Path(candidate)
    _check_path(candidate,directory=True)
    _require(candidate.is_absolute() and not candidate.is_relative_to(root) and not root.is_relative_to(candidate), 'Candidate must be isolated from repository')
    raw=_file(candidate,'preparation_receipt.json').read_bytes()
    _require(len(raw)<=1000000 and digest(raw)==expected_receipt_sha256, 'Candidate receipt SHA drift')
    r=json.loads(raw,object_pairs_hook=_object,parse_constant=_constant)
    _require(canonical(r)==raw and r['schema']=='threadrom.engineering.single_case_preparation.v1' and r['status']==sc.STATUS,
             'Invalid candidate receipt')
    _require(all(r[k] is False for k in ('evidence_search_complete','mesh_convergence_certified','physics_acceptance_certified',
        'solver_launch_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized')), 'Candidate authority changed')
    _require(r['case']==canonical_case_payload(case) and r['case_hash']==case_sha256(case),'Canonical case mismatch')
    resolved=resolve_case(case,material_catalog=sc.CATALOG)
    prep=sc.derive_fem_case_preparation(resolved)
    _require(r['resolution_hash']==resolution_sha256(resolved) and r['case_run_id']==prep.identity.run_id and
             r['trial_run_id']==prep.identity.run_id+'_cal_01' and r['checkpoint_count']==20,'Resolved candidate identity drift')
    pins=r['source_pins'];_require(isinstance(pins,dict) and set(sc.LOADERS)<=set(pins),'Missing preparation source pins')
    sc._verify(root,pins)
    _require(_sha(_file(root,ENGINE))==ENGINE_SHA and _sha(_file(root,RESULT_POLICY))==result_pin,'Original engine or result policy drift')
    mesh_template=sc.LOADERS['config/complete_joint_mesh.toml'](_file(root,'config/complete_joint_mesh.toml'))
    recipe_pins={k:pins[k] for k in set(sc.LOADERS)|{'config/'+mesh_template.bolt_mesh_level_policy,nut_path}}
    _,policies=sc._load(root,recipe_pins,nut_path)
    assets=r['assets'];_require(isinstance(assets,dict) and len(assets)==3,'Unexpected candidate assets')
    files={}
    for suffix in ('.step','.msh','.inp'):
        matched=[k for k in assets if k.endswith(suffix)]
        _require(len(matched)==1,'Missing or ambiguous candidate asset: '+suffix)
        rel=matched[0];path=_file(candidate,rel)
        _require(_digest(assets[rel]) and _sha(path)==assets[rel] and path.stat().st_size>0,'Candidate asset drift: '+suffix)
        files[suffix]=path
    _require(files['.inp'].name==r['trial_run_id']+'.candidate.inp','Candidate deck name drift')
    ident=r['geometry_mesh_identity']
    bundle=sc.build_generic_fem_definition_bundle(resolved,mesh_id=ident['mesh_id'],geometry_id=ident['geometry_id'],
        classification_id=ident['classification_id'],source_mesh_name=files['.msh'].name,
        transfer_template=policies[RUNNER_POLICIES[0]],contact_template=policies[RUNNER_POLICIES[1]],
        boundary_template=policies[RUNNER_POLICIES[2]],material_catalog=sc.CATALOG)
    trial=derive_initial_preload_calibration_trial(seed=bundle.calibration_seed,case_run_id=prep.identity.run_id)
    _require(bundle.preparation==prep and trial.run_id==r['trial_run_id'] and trial.delta_temperature_c==r['delta_temperature_c'], 'Trial-1 derivation drift')
    quality=sc.analyze_tetrahedral_mesh_quality(files['.msh'],policies['config/complete_joint_mesh_quality.toml'])
    _require(canonical(asdict(quality))==canonical(r['mesh_quality']),'Numerical mesh-quality replay drift')
    mesh_data=sc.read_grouped_complete_joint_mesh(files['.msh'],bundle.transfer)
    return r, files, resolved, bundle, trial, mesh_data


def verify_single_case_engine_preflight(*,repo_root:Path,candidate_directory:Path,case:ThreadROMCase,
        expected_receipt_sha256:str,nut_mesh_policy_path:str,expected_result_policy_sha256:str,
        qa_directory:Path,owner_authorizes_isolated_qa_write:bool=False):
    """Use the unchanged engine's real recovery, registry and CAL_01 preflight.

    This is deliberately not the production runner entrypoint. The isolated QA
    root has no owner authorization or executable; caller must serialize asset
    writers. The original preparation and repository remain read-only.
    """
    _require(owner_authorizes_isolated_qa_write is True,'Explicit isolated QA write authority required')
    root=Path(repo_root).resolve(strict=True);candidate=Path(candidate_directory)
    qa=sc._fresh_output(root,qa_directory)
    _require(not qa.is_relative_to(candidate) and not candidate.is_relative_to(qa),'QA must be separate from candidate')
    r,files,resolved,bundle,trial,mesh_data=_read_candidate(root,candidate,case,expected_receipt_sha256,nut_mesh_policy_path,expected_result_policy_sha256)
    # These are deliberately unusable authorization/preparation-index pins:
    # neither file is created. Only the engine's read-only preflight seam is called.
    contract=build_governed_wave_execution_contract(campaign_id='TRM-SC-QA',wave_token='W01',
        expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,
        authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    qa.mkdir(exist_ok=False)
    for rel in RUNNER_POLICIES:
        p=qa/rel;p.parent.mkdir(parents=True,exist_ok=True)
        expected=expected_result_policy_sha256 if rel==RESULT_POLICY else r['source_pins'][rel]
        shutil.copyfile(_file(root,rel),p)
        _require(_sha(p)==expected,'QA policy copy drift')
    run_dir=qa/contract.solver_root/r['case_run_id']/trial.run_id
    run_dir.mkdir(parents=True,exist_ok=False)
    deck=run_dir/(trial.run_id+'.inp')
    shutil.copyfile(files['.inp'],deck)
    deck_sha=r['assets'][files['.inp'].relative_to(candidate).as_posix()]
    _require(_sha(deck)==deck_sha,'CAL_01 QA copy drift')
    mesh_copy=run_dir.parent/files['.msh'].name
    shutil.copyfile(files['.msh'],mesh_copy)
    mesh_sha=r['assets'][files['.msh'].relative_to(candidate).as_posix()]
    _require(_sha(mesh_copy)==mesh_sha,'QA mesh copy drift')
    case_id='SC-QA-'+r['case_hash'][:16]
    prep_path=run_dir/'qa_preparation_binding.json'
    prep={'schema':'threadrom.engineering.single_case_qa_binding.v1','status':'QA_ONLY_EXECUTION_BLOCKED',
          'case_id':case_id,'case_hash':r['case_hash'],'case_run_id':r['case_run_id'],
          'candidate_receipt_sha256':expected_receipt_sha256,'deck':{'relative_path':deck.relative_to(qa).as_posix(),'sha256':deck_sha},
          'mesh':{'relative_path':mesh_copy.relative_to(qa).as_posix(),'sha256':mesh_sha},
          'trial_1':{'trial_index':1,'run_id':trial.run_id,'delta_temperature_c':trial.delta_temperature_c,'source':trial.source.value},
          'solver_launch_authorized':False}
    prep_path.write_bytes(canonical(prep))
    db=qa/contract.factory_database_path;db.parent.mkdir(parents=True,exist_ok=True)
    registry=FemFactoryRegistry(db);registry.initialize()
    registry.register_job(case_id=case_id,case_hash=r['case_hash'],trial_index=1,run_id=trial.run_id,priority=FemFactoryPriority.HIGH_INFORMATION_DOE)
    registry.transition_job(case_hash=r['case_hash'],trial_index=1,new_state=FemFactoryJobState.PREPARED,
        preparation_record=prep_path.relative_to(qa).as_posix())
    context={'case_id':case_id,'case_hash':r['case_hash'],'case_run_id':r['case_run_id'],'prepared_row':{'deck_sha256':deck_sha},
        'preparation':prep,'preparation_path':prep_path,'resolved':resolved,'mesh_path':mesh_copy,
        'mesh_sha256':mesh_sha,
        'mesh_data':mesh_data,'bundle':bundle,'trial1':trial}
    runner=build_governed_wave_runner(repository_root=qa,contract=contract)
    state=runner.call('recover_calibration_state',context)
    _require(state['status']=='NEEDS_SOLVE' and state['current_trial']==trial and not state['history'],'Unexpected QA recovery state')
    # Legacy console labels are fixed at four slots; record the actual QA
    # contract separately instead of presenting the banner as launch authority.
    from contextlib import redirect_stdout
    from io import StringIO
    log=StringIO()
    with redirect_stdout(log):
        preflight_status=runner.call('preflight',[context])
    (qa/'original_engine_preflight.log').write_text(log.getvalue(),encoding='utf-8')
    _require(preflight_status==0,'Original engine preflight failed')
    # Build the actual execution spec, but never execute it. The isolated root
    # deliberately has no solver binary and no owner authorization artifact.
    spec=runner.call('build_execution_spec',context,trial,deck)
    executable=spec.definition.executable_relative_path
    _require(spec.project_root==qa and spec.input_path==deck and spec.definition.job_name==trial.run_id and
             not executable.is_absolute() and not executable.drive and '..' not in executable.parts and
             not (qa/executable).exists(),'Invalid or executable QA spec')
    job=registry.get_job(case_hash=r['case_hash'],trial_index=1)
    _require(len(registry.list_jobs())==1 and job.state is FemFactoryJobState.PREPARED and job.lease_owner is None and job.manifest_path is None and
             job.acceptance_record is None and not (qa/contract.owner_authorization_path).exists() and
             not (qa/contract.preparation_index_path).exists(),'QA state escaped preparation boundary')
    sc._verify(root,r['source_pins'])
    _require(_sha(_file(root,ENGINE))==ENGINE_SHA and _sha(_file(root,RESULT_POLICY))==expected_result_policy_sha256 and
             _sha(candidate/'preparation_receipt.json')==expected_receipt_sha256 and _sha(deck)==deck_sha,'Post-preflight source drift')
    for path in files.values():_require(_sha(path)==r['assets'][path.relative_to(candidate).as_posix()],'Post-preflight candidate drift')
    for rel in RUNNER_POLICIES:
        expected=expected_result_policy_sha256 if rel==RESULT_POLICY else r['source_pins'][rel]
        _require(_sha(qa/rel)==expected,'Post-preflight QA policy drift')
    _require(_sha(mesh_copy)==mesh_sha and prep_path.read_bytes()==canonical(prep),'Post-preflight QA binding drift')
    receipt={'status':STATUS,'case_hash':r['case_hash'],'case_run_id':r['case_run_id'],'trial_run_id':trial.run_id,
        'candidate_receipt_sha256':expected_receipt_sha256,'deck_sha256':deck_sha,'original_engine_sha256':ENGINE_SHA,
        'original_engine_preflight_passed':True,'qa_registry_state':job.state.value,'qa_directory':str(qa),
        'delta_temperature_c':trial.delta_temperature_c,'maximum_trial_index':contract.maximum_trial_index,
        'maximum_concurrent_solver_slots':contract.maximum_concurrent_solver_slots,'evidence_search_complete':False,'solver_launch_authorized':False,
        'source_inspection_authorized':False,'training_authorized':False,'production_promotion_authorized':False}
    import os
    pending=qa/'qa_preflight_receipt.pending'
    with pending.open('xb') as f:
        f.write(canonical(receipt));f.flush();os.fsync(f.fileno())
    os.link(pending,qa/'qa_preflight_receipt.json');pending.unlink()
    return receipt
