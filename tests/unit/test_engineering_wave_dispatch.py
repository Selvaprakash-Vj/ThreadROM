"""Actual closed-wave pipeline and canonical batch binding; solver is never run."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
import subprocess
import pytest
from threadrom import engineering_wave_dispatch as wd
from threadrom import engineering_successor_review as sr
from threadrom import engineering_atlas_versions as av
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import case_sha256
from test_engineering_successor_review import scenario,write
from test_engineering_factory_handoff import producer
from test_engineering_observations import authority
from test_governed_wave_owner_authorization import _canonical_payload

FLAGS=dict(owner_authorizes_private_quarantine_write=True,owner_authorizes_private_manifest_write=True,
           owner_authorizes_metadata_version_write=True,owner_authorizes_private_review_write=True)
EXEC=dict(**FLAGS,owner_authorizes_execution=True,owner_confirms_exclusive_window_and_cross_campaign_review=True,
          owner_authorizes_factory_closure_write=True)
WAVE='TRM-DDOE-001-W06'

@pytest.fixture
def closed(scenario,tmp_path_factory,monkeypatch):
    root,_,_,_,_,build,_,_=scenario
    x=build();directory=tmp_path_factory.mktemp('pipeline-private')
    # Actual review builder, with synthetic rather than production policy pins.
    monkeypatch.setattr(sr,'build_successor_review',lambda **kw:sr._build(**dict(x,successor_sha=kw['expected_successor_sha256'])))
    closure=f'docs/phase3_governed_wave_closure/{WAVE}.wave_closure.json'
    kw=dict(repo_root=root,registry_directory=directory,wave_id=WAVE,expected_closure_sha256=eo._sha(root/closure),
            expected_frozen_atlas_sha256=x['frozen_sha'],expected_parent_sha256=x['frozen_sha'],expected_policy_sha256=x['policy_sha'],**FLAGS)
    (root/av._version_path(x['successor_sha'])).unlink()
    monkeypatch.setattr(wd,'_launch',lambda *a:pytest.fail('Solver launched on closure replay'))
    monkeypatch.setattr(wd,'recover_governed_wave_acceptance_evidence',lambda **kw:pytest.fail('Certificate parsed on closure replay'))
    return kw,x


def test_real_closure_pipeline_and_replay(closed):
    kw,x=closed
    r=wd.process_closed_wave(**kw); b=wd.process_closed_wave(**kw)
    assert r.status==sr.STATUS and r.completed_case_count==r.pending_atlas_case_count==2
    assert r.successor_sha256==b.successor_sha256==x['successor_sha']
    assert r.review_sha256==b.review_sha256 and dict(r.applicability_counts)=={'PASS':2}
    assert not r.successor_already_published and not r.review_already_published
    assert b.successor_already_published and b.review_already_published
    assert not r.solver_invoked and not r.source_inspection_authorized and not r.training_authorized
    assert not (kw['registry_directory']/'observations_v1.sqlite3').exists()
    assert eo._sha(kw['repo_root']/av.ATLAS)==kw['expected_frozen_atlas_sha256']


def test_resume_after_review_interruption(closed,monkeypatch):
    kw,x=closed
    with monkeypatch.context() as m:
        m.setattr(wd,'publish_successor_review',lambda **kw:(_ for _ in ()).throw(OSError('interrupted')))
        with pytest.raises(OSError):wd.process_closed_wave(**kw)
    assert (kw['repo_root']/av._version_path(x['successor_sha'])).exists()
    r=wd.process_closed_wave(**kw)
    assert r.successor_already_published and not r.review_already_published


@pytest.mark.parametrize('flag',FLAGS)
def test_no_partial_publication_without_authority(closed,flag):
    kw,x=closed
    with pytest.raises(GatewayIntegrityError):wd.process_closed_wave(**dict(kw,**{flag:False}))
    assert not (kw['repo_root']/av._version_path(x['successor_sha'])).exists()
    assert not list(kw['registry_directory'].iterdir())


def test_wrong_parent_replay_is_not_unrelated_review(closed):
    kw,x=closed; wd.process_closed_wave(**kw)
    with pytest.raises(GatewayIntegrityError,match='original pre-wave parent'):
        wd.process_closed_wave(**dict(kw,expected_parent_sha256=x['successor_sha']))


def test_wrong_closure_fails_before_publication(closed):
    kw,x=closed
    with pytest.raises(GatewayIntegrityError):wd.process_closed_wave(**dict(kw,expected_closure_sha256='0'*64))
    assert not (kw['repo_root']/av._version_path(x['successor_sha'])).exists()


@pytest.fixture
def prepared(tmp_path,tmp_path_factory,monkeypatch):
    root=tmp_path;directory=tmp_path_factory.mktemp('dispatch-private');wave='TRM-DDOE-001-W03'
    policy=write(root,av.POLICY,b'opaque synthetic policy')
    frozen=write(root,av.ATLAS,{'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence',
        'governing_c01_policy_sha256':policy,'distinct_case_count':0,'acceptance_source_count':0,'cases':[]})
    (root/'docs/phase3_governed_wave_closure').mkdir(parents=True)
    base=phase2_certification_case()
    cases=tuple(replace(base,loading=replace(base.loading,target_preload_n=12000.+i*1000)) for i in range(4))
    rows=[dict(case_id=f'case-{i}',case_hash=case_sha256(c),case_run_id='trm_fem_'+case_sha256(c)[:12]) for i,c in enumerate(cases)]
    design_sha=write(root,eo.DESIGN_POLICY,b'fixture design policy')
    q=dict(wave_id=wave,policy_sha256=design_sha,holdout_configurations_generated=False,record_status='FINAL',selection_status='FROZEN_SELECTION',wave_size=4,initial_trial_index=1,
           selected_cases=[dict(proposal_id=r['case_id'],case_hash=r['case_hash']) for r in rows])
    pre=f'docs/phase3_diversified_doe/waves/{wave}'
    wave_sha=write(root,pre+'/wave_plan.json',q)
    contract=build_governed_wave_execution_contract(campaign_id='TRM-DDOE-001',wave_token='W03',
        expected_owner_authorization_sha256='a'*64,expected_preparation_index_sha256='b'*64,authorized_case_count=4,
        maximum_concurrent_solver_slots=4,maximum_trial_index=6)
    prep=dict(schema='threadrom.phase3_diversified_doe_wave_preparation.v1',record_status='FINAL',campaign_id='TRM-DDOE-001',wave_id=wave,
        wave_plan_sha256=wave_sha,factory_ready=True,solver_launched=False,holdouts_accessed=False,prepared_trial_count=4,prepared_trials=rows)
    prep_sha=write(root,contract.preparation_index_path.as_posix(),prep)
    auth=_canonical_payload();auth['bound_artifacts'].update(trial1_preparation_sha256=prep_sha,wave_plan_sha256=wave_sha)
    auth_sha=write(root,contract.owner_authorization_path.as_posix(),auth)
    preflight_sha=write(root,pre+'/governed_execution_preflight.json',{'fixture':'original launcher validates semantic preflight'})
    db=root/contract.factory_database_path;db.parent.mkdir(parents=True)
    with closing(sqlite3.connect(db)) as con,con:
        con.execute('CREATE TABLE fem_jobs(case_id TEXT,case_hash TEXT,trial_index INTEGER,run_id TEXT,state TEXT,lease_owner TEXT)')
        con.executemany('INSERT INTO fem_jobs VALUES (?,?,?,?,?,?)',[(r['case_id'],r['case_hash'],1,r['case_run_id']+'_cal_01','prepared',None) for r in rows])
    # Pin the actual exported launcher sources, not stand-ins.
    actual=Path(__file__).resolve().parents[2]
    for rel,sha in wd.ENGINE_PINS.items():assert write(root,rel,(actual/rel).read_bytes())==sha
    authority=wd.PreparedWaveAuthority(wave,wave_sha,prep_sha,auth_sha,preflight_sha,eo._sha(db))
    kw=dict(repo_root=root,registry_directory=directory,authority=authority,cases=cases,expected_frozen_atlas_sha256=frozen,
            expected_parent_sha256=frozen,expected_policy_sha256=policy,**EXEC)
    return kw,db,rows


def test_real_prepared_binding(prepared):
    kw,db,rows=prepared
    c,expected,pins=wd._bind(kw['repo_root'],kw['authority'],kw['cases'],kw['expected_frozen_atlas_sha256'],kw['expected_parent_sha256'],kw['expected_policy_sha256'])
    assert c.authorized_case_count==4 and {r.case_hash for r in expected}=={r['case_hash'] for r in rows}
    assert eo._sha(db)==kw['authority'].registry_sha256


@pytest.mark.parametrize('kind',['wrong_case','subset','closed','pin','registry'])
def test_never_launch_invalid_cohort(prepared,kind,monkeypatch):
    kw,db,rows=prepared; root=kw['repo_root'];a=kw['authority']
    if kind=='wrong_case':kw['cases']=(*kw['cases'][:3],phase2_certification_case())
    elif kind=='subset':kw['cases']=kw['cases'][:3]
    elif kind=='closed':write(root,f'docs/phase3_governed_wave_closure/{a.wave_id}.wave_closure.json',b'closure exists')
    elif kind=='pin':kw['authority']=replace(a,preflight_sha256='0'*64)
    else:
        with closing(sqlite3.connect(db)) as con,con:con.execute("UPDATE fem_jobs SET state='accepted'")
        kw['authority']=replace(a,registry_sha256=eo._sha(db))
    monkeypatch.setattr(wd,'_launch',lambda *a:pytest.fail('Invalid launch'))
    with pytest.raises(GatewayIntegrityError):wd.dispatch_prepared_wave(**kw)


@pytest.mark.parametrize('flag',['owner_authorizes_execution','owner_confirms_exclusive_window_and_cross_campaign_review','owner_authorizes_factory_closure_write'])
def test_explicit_launch_permissions(prepared,flag,monkeypatch):
    kw,*_=prepared;monkeypatch.setattr(wd,'_launch',lambda *a:pytest.fail('Unauthorized launch'))
    with pytest.raises(GatewayIntegrityError):wd.dispatch_prepared_wave(**dict(kw,**{flag:False}))


def test_launch_failure_never_recovers_or_retries(prepared,monkeypatch):
    kw,*_=prepared;calls=[]
    monkeypatch.setattr(wd,'_quiescent',lambda:calls.append('quiescent'))
    def fail(*a):calls.append('launch');raise subprocess.CalledProcessError(1,'fixture')
    monkeypatch.setattr(wd,'_launch',fail)
    monkeypatch.setattr(wd,'recover_governed_wave_acceptance_evidence',lambda **kw:pytest.fail('Recovery after failed launch'))
    with pytest.raises(subprocess.CalledProcessError):wd.dispatch_prepared_wave(**kw)
    assert calls==['quiescent','launch']


def test_successful_launch_sequence(prepared,monkeypatch):
    kw,*_=prepared;calls=[];evidence=object();handoff=object();receipt=object()
    monkeypatch.setattr(wd,'_quiescent',lambda:calls.append('quiescent'))
    monkeypatch.setattr(wd,'_launch',lambda *a:calls.append('launch'))
    def recover(**kwargs):
        calls.append('recover');assert len(kwargs['expected_cases'])==4;return evidence
    def finalize(**kwargs):
        calls.append('finalize');assert kwargs['producer_verified_evidence'] is evidence;return handoff
    def finish(*args,**kwargs):
        calls.append('finish');assert args[3] is handoff and kwargs['solver_invoked'];return receipt
    monkeypatch.setattr(wd,'recover_governed_wave_acceptance_evidence',recover)
    monkeypatch.setattr(wd,'finalize_factory_handoff',finalize)
    monkeypatch.setattr(wd,'_finish',finish)
    assert wd.dispatch_prepared_wave(**kw) is receipt
    assert calls==['quiescent','launch','quiescent','recover','finalize','finish']


def test_registered_closure_reuses_population(producer,monkeypatch):
    root,row,atlas,db,evidence,closure,directory,run,resume=producer
    a=run()
    monkeypatch.setattr(wd,'publish_successor_atlas',lambda **kw:pytest.fail('Unnecessary successor'))
    monkeypatch.setattr(wd,'publish_successor_review',lambda **kw:pytest.fail('Unnecessary review'))
    r=wd.process_closed_wave(repo_root=root,registry_directory=directory,wave_id=evidence.wave_id,
        expected_closure_sha256=a.closure_sha256,expected_frozen_atlas_sha256=eo._sha(root/av.ATLAS),
        expected_parent_sha256=eo._sha(root/av.ATLAS),expected_policy_sha256=eo._sha(root/av.POLICY),**FLAGS)
    assert r.status=='CANDIDATE_POPULATION_READY_TRAINING_BLOCKED'
    assert r.population_sha256==a.workflow.population_sha256 and r.successor_sha256 is None
    assert not r.solver_invoked and not r.training_authorized

def test_catalog_overlap_vetoes_before_oracle(prepared,monkeypatch):
    kw,db,rows=prepared;root=kw['repo_root'];r=rows[0]
    atlas=json.loads((root/av.ATLAS).read_bytes());atlas['cases']=[{**r,'evidence':[{'path':'simulations/staging/fixture/cert.json','sha256':'a'*64,'kind':'legacy','accepted_run_id':'fixture'}], 'dataset_partition':'protected'}]
    atlas['distinct_case_count']=1;atlas['acceptance_source_count']=1
    pin=write(root,av.ATLAS,atlas);kw.update(expected_frozen_atlas_sha256=pin,expected_parent_sha256=pin)
    monkeypatch.setattr(wd,'route_engineering_request',lambda **kw:pytest.fail('Existing case routed'))
    monkeypatch.setattr(wd,'_launch',lambda *a:pytest.fail('Duplicate launch'))
    with pytest.raises(GatewayIntegrityError,match='overlaps registered evidence'):wd.dispatch_prepared_wave(**kw)


def test_post_execution_pin_drift_stops_before_recovery(prepared,monkeypatch):
    kw,*_=prepared;root=kw['repo_root'];monkeypatch.setattr(wd,'_quiescent',lambda:None)
    monkeypatch.setattr(wd,'_launch',lambda *a:(root/av.ATLAS).write_bytes(b'changed'))
    monkeypatch.setattr(wd,'recover_governed_wave_acceptance_evidence',lambda **kw:pytest.fail('Recovery on drifted authority'))
    with pytest.raises(GatewayIntegrityError,match='Post-execution authority drift'):wd.dispatch_prepared_wave(**kw)

def test_closed_cli_returns_review_pending(closed,monkeypatch,capsys):
    import importlib.util
    import sys
    kw,x=closed;root=kw['repo_root']
    rel='scripts/threadrom_e1_closed_wave_pipeline.py'
    write(root,rel,(Path(__file__).resolve().parents[2]/rel).read_bytes())
    spec=importlib.util.spec_from_file_location('pipeline_cli_fixture',root/rel)
    cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
    args=['pipeline', '--root',str(root),'--registry-directory',str(kw['registry_directory'])]
    for key in ('wave_id','expected_closure_sha256','expected_frozen_atlas_sha256','expected_parent_sha256','expected_policy_sha256'):
        args+=['--'+key.replace('_','-'),kw[key]]
    args+=['--'+key.replace('_','-') for key in FLAGS]
    monkeypatch.setattr(sys,'argv',args)
    assert cli.main()==3
    result=json.loads(capsys.readouterr().out)
    assert result['status']==sr.STATUS and result['applicability_counts']=={'PASS':2}
    assert result['solver_invoked'] is False
