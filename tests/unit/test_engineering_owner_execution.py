"""Generalized orchestration: original resolver/preparation/registry, fixture solve.
Never launches a solver. The historical tests cover the original live adapter.
"""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import json
import shutil
import pytest
from threadrom import engineering_owner_execution as x
from threadrom import engineering_single_case_runner as sr
from threadrom.engineering_observations import canonical, digest
from threadrom.factory.fem_factory_registry import FemFactoryJobState
from tests.unit.test_engineering_single_case_runner import candidate, prepare, setup, authority


def test_variants_and_inventory(tmp_path):
    from threadrom.case.reference_cases import phase2_certification_case
    c=phase2_certification_case();hs,runs=x._variants(c)
    assert len(hs)==len(runs)==12
    assert x._campaign(x.case_sha256(c))!=x._campaign(x.case_sha256(replace(c,loading=replace(c.loading,target_preload_n=18000.))))
    p=tmp_path/'simulations';p.mkdir();(p/'ordinary').mkdir()
    assert x._inventory(p,runs)['matching_candidate_identity_count']==0
    (p/'ordinary'/ (sorted(runs)[0]+'_cal_01')).mkdir()
    assert x._inventory(p,runs)['matching_candidate_identity_count']==1


@pytest.fixture
def plan_args(candidate,monkeypatch):
    root=candidate['repo_root'];out=candidate['candidate_directory'];directory=out.parent/'registry';directory.mkdir()
    # The fixture substitutes policies and mesh I/O, not canonical case/identity or registry.
    raw=json.loads((out/'preparation_receipt.json').read_bytes())
    pins=dict(raw['source_pins']);pins[sr.RESULT_POLICY]=candidate['expected_result_policy_sha256']
    for rel in x.REQUIRED:
        p=root/rel
        if not p.exists():
            p.parent.mkdir(parents=True,exist_ok=True)
            if rel==x.ADAPTER: shutil.copyfile(Path(x.__file__),p)
            else: p.write_bytes(b'fixture source')
        pins[rel]=x.sha(p)
    exe=root/'tools/ccx.exe';exe.parent.mkdir();exe.write_bytes(b'not executable fixture');pins['tools/ccx.exe']=x.sha(exe)
    # Avoid real OS process queries, and fixture Git/DA10 authorities.
    monkeypatch.setattr(x,'_checkpoint',lambda *a:None)
    monkeypatch.setattr(x,'__file__',str(root/x.ADAPTER))
    monkeypatch.setattr(x,'_load_parent',lambda *a:({'cases':[]},'fixture',[]))
    monkeypatch.setattr(x,'_checked_json',lambda *a:{})
    monkeypatch.setattr(x,'evaluate_rom_case_applicability',lambda **k:SimpleNamespace(passed=True))
    monkeypatch.setattr(x,'load_complete_joint_calculix_transfer_definition',lambda p:SimpleNamespace(executable_relative_path=Path('tools/ccx.exe')))
    monkeypatch.setattr(x,'count_running_ccx',lambda:0)
    monkeypatch.setattr(x.shutil,'disk_usage',lambda p:SimpleNamespace(free=200*1024**3))
    prior=canonical({'schema':'threadrom.engineering.owner_evidence_catalog.v1','parent_sha256':None,
        'entries':[{'case_hash':'0'*64,'sha256':'a'*64}],**dict.fromkeys(__import__('threadrom.engineering_owner_handoff',fromlist=['DENIED']).DENIED,False)})
    cat=digest(prior);(directory/('owner_evidence_catalog_'+cat+'.json')).write_bytes(prior)
    return {k:v for k,v in candidate.items() if k not in ('expected_result_policy_sha256','qa_directory','owner_authorizes_isolated_qa_write')} | dict(expected_checkpoint='1'*40,source_pins=pins,expected_successor_sha256=pins[x.ATLAS],registry_directory=directory,expected_catalog_sha256=cat,owner_confirms_exclusive_window=True)


def test_plan_replay(plan_args):
    a=x.plan_owner_execution(**plan_args);b=x.plan_owner_execution(**plan_args)
    assert a==b and a['plan']['case_hash']==x.case_sha256(plan_args['case']) and not a['plan']['solver_launch_authorized']
    assert not list(plan_args['repo_root'].rglob('owner_research_execution_started.json'))


@pytest.mark.parametrize('bad',['source','catalog','known','path','disk','active','consent','domain'])
def test_plan_block(plan_args,monkeypatch,bad):
    a=plan_args;root=a['repo_root']
    if bad=='source': (root/x.ADAPTER).write_bytes(b'drift')
    if bad=='catalog': a['expected_catalog_sha256']='f'*64
    if bad=='known': monkeypatch.setattr(x,'_load_parent',lambda *a:({'cases':[{'case_hash':x.case_sha256(plan_args['case']),'case_run_id':'unused'}]},'fixture',[]))
    if bad=='path': (root/'simulations'/sorted(x._variants(a['case'])[1])[0]).mkdir()
    if bad=='disk': monkeypatch.setattr(x.shutil,'disk_usage',lambda p:SimpleNamespace(free=0))
    if bad=='active': monkeypatch.setattr(x,'count_running_ccx',lambda:1)
    if bad=='consent': a['owner_confirms_exclusive_window']=False
    if bad=='domain': monkeypatch.setattr(x,'evaluate_rom_case_applicability',lambda **k:SimpleNamespace(passed=False))
    with pytest.raises(RuntimeError):x.plan_owner_execution(**a)
    assert not list(root.rglob('owner_research_execution_started.json'))


def execute_args(a):
    return {**a,'expected_plan_sha256':x.plan_owner_execution(**a)['plan_sha256'],
        'owner_authorizes_research_execution':True,'owner_accepts_incomplete_historical_search':True,'owner_authorizes_private_write':True}


@pytest.mark.parametrize('flag',['owner_authorizes_research_execution','owner_accepts_incomplete_historical_search','owner_authorizes_private_write'])
def test_execution_consent(plan_args,flag):
    a=execute_args(plan_args);a[flag]=False
    with pytest.raises(RuntimeError,match='Explicit execution'):x.run_owner_case(**a)


def test_plan_digest(plan_args):
    a=execute_args(plan_args);a['expected_plan_sha256']='f'*64
    with pytest.raises(RuntimeError,match='plan SHA drift'):x.run_owner_case(**a)
    assert not list(a['repo_root'].rglob('owner_research_execution_started.json'))


@pytest.mark.parametrize('failure',[False,True])
def test_execution_handoff(plan_args,monkeypatch,failure):
    from threadrom.factory import governed_wave_runner as engine
    from threadrom.factory import diversified_fem_physics_certificate as certmod
    a=execute_args(plan_args);root=a['repo_root'];calls=[]
    original=engine.build_governed_wave_runner
    def runner(**kwargs):
        real=original(**kwargs);contract=kwargs['contract']
        class Wrapped:
            def call(self,name,contexts):
                calls.append(name)
                if name!='execute':return real.call(name,contexts)
                from threadrom.factory.fem_factory_registry import FemFactoryRegistry
                registry=FemFactoryRegistry(root/contract.factory_database_path)
                c=contexts[0];run=c['trial1'].run_id
                d=root/contract.solver_root/c['case_run_id']/run
                registry.transition_job(case_hash=c['case_hash'],trial_index=1,new_state=FemFactoryJobState.RUNNING)
                manifest=d/'fem_run_manifest.json';manifest.write_bytes(b'fixture manifest')
                registry.transition_job(case_hash=c['case_hash'],trial_index=1,new_state=FemFactoryJobState.SOLVED,manifest_path=manifest.relative_to(root).as_posix())
                # Produce an actual valid certificate using synthetic solver bytes and
                # assessment values. Original certificate recovery and handoff remain real.
                for artifact in certmod._artifact_paths(d,run).values():
                    if not artifact.exists():artifact.write_bytes(b'fixture solver artifact')
                ident={k:c[k] for k in ('case_id','case_hash','case_run_id')}
                force=a['case'].loading.target_preload_n
                assessment={**ident,'run_id':run,'trial_index':1,'record_status':'FINAL',
                    'calibration_disposition':'accept','next_trial_run_id':None,'equilibrium_status':'pass',
                    'maximum_translational_resultant_n':0.00001,'translational_force_tolerance_n':.001,
                    'rotational_moment_equilibrium_status':'not_assessed','failed_governed_checks':[],
                    **dict.fromkeys(('calibration_accepted','full_physics_accepted','full_physics_passed','all_hard_gates_passed'),True),
                    'physics_checks':[{'kind':'hard_gate','name':f'gate{i}','passed':True} for i in range(13)],
                    'hard_gate_count':13,'hard_gates_passed':13,'accepted_increment_count':20,
                    'calibration_target_force_n':force,'calibration_mean_force_n':force-10,'thread_normal_force_n':12000.,
                    'physics_result_evidence':{'accepted_increments':list(range(20)),
                    'extraction_policy_id':'complete_joint_semantic_results_v1','return_code':0,'final_time':1.0,
                    'deformation_state':{'head_bearing_mean_uz_mm':.005,'nut_bearing_mean_uz_mm':.001,
                    'member_shortening_mm':.004,'bolt_mechanical_extension_mm':.03}}}
                cert=d/certmod.CERTIFICATE_FILENAME
                record=certmod.build_governed_physics_certificate(repo_root=root,run_dir=d,**ident,
                    run_id=run,trial_index=1,assessment=assessment,source_paths=x.SOURCE_PATHS)
                cert.write_bytes(certmod._canonical(record))
                registry.transition_job(case_hash=c['case_hash'],trial_index=1,new_state=FemFactoryJobState.ACCEPTED,acceptance_record=cert.relative_to(root).as_posix())
                return 0
        return Wrapped()
    monkeypatch.setattr(engine,'build_governed_wave_runner',runner)
    actual_handoff=x.complete_owner_handoff
    def handoff(**kw):
        calls.append('handoff')
        p=next(root.rglob('owner_research_completion.json'))
        assert x.sha(p)==kw['completion_sha'] and kw['previous_catalog_sha256']==a['expected_catalog_sha256']
        if failure:raise RuntimeError('fixture handoff failure')
        return actual_handoff(**kw)
    monkeypatch.setattr(x,'complete_owner_handoff',handoff)
    if failure:
        with pytest.raises(RuntimeError,match='handoff failure'):x.run_owner_case(**a)
    else:
        r=x.run_owner_case(**a);assert r['handoff']['catalog_count']==2 and not r['training_authorized']
    assert calls==['preflight','execute','handoff']
    assert len(list(root.rglob('owner_research_completion.json')))==1
    with pytest.raises(RuntimeError,match='Candidate named path already exists'):x.run_owner_case(**a)
    assert calls==['preflight','execute','handoff']

    # Recover the exact acceptance after an interrupted receipt publication.
    receipt=next(root.rglob('owner_research_completion.json'));r=json.loads(receipt.read_bytes())
    pending=receipt.with_name(receipt.name+'.pending');receipt.rename(pending)
    monkeypatch.setattr(x,'complete_owner_handoff',actual_handoff)
    recovered=x.recover_accepted_owner_case(repo_root=root,case_hash=r['case_hash'],
        expected_plan_sha256=a['expected_plan_sha256'],expected_authorization_sha256=r['authorization_sha256'],
        expected_preparation_index_sha256=r['preparation_index_sha256'],owner_authorizes_private_write=True,owner_confirms_exclusive_window=True)
    assert recovered['handoff']['catalog_count']==2 and not recovered['solver_launch_authorized']
    assert receipt.exists() and not pending.exists() and calls==['preflight','execute','handoff']
