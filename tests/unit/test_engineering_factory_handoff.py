from contextlib import closing
from dataclasses import replace
from pathlib import Path
import json
import subprocess
import sys
import os
import sqlite3
import pytest

from threadrom import engineering_factory_handoff as handoff
from threadrom import engineering_observation_registry as reg
from threadrom import engineering_dataset as ds
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.factory.governed_wave_closure import GovernedWaveExpectedCase, recover_governed_wave_acceptance_evidence
from test_engineering_observations import authority, write
from test_governed_wave_owner_authorization import _canonical_payload


@pytest.fixture
def producer(authority, tmp_path_factory, monkeypatch):
    root,row,entry,cert,atlas,collect,_ = authority
    directory = tmp_path_factory.mktemp('handoff-private')
    identity = {k:row[k] for k in ('case_id','case_hash','case_run_id')}
    common = dict(campaign_id='TRM-DDOE-001',wave_token='W03', authorized_case_count=1,
                  maximum_concurrent_solver_slots=4,maximum_trial_index=6)
    contract = build_governed_wave_execution_contract(**common, expected_owner_authorization_sha256='a'*64,
                                                       expected_preparation_index_sha256='b'*64)
    prep = write(root, contract.preparation_index_path.as_posix(), {'prepared_trials':[identity]})
    auth = _canonical_payload()
    auth['bound_artifacts']['trial1_preparation_sha256'] = prep
    auth['scope']['authorized_case_count'] = 1
    auth_sha = write(root, contract.owner_authorization_path.as_posix(), auth)
    contract = build_governed_wave_execution_contract(**common, expected_owner_authorization_sha256=auth_sha,
                                                       expected_preparation_index_sha256=prep)
    run_dir = contract.solver_root / row['case_run_id'] / entry['accepted_run_id']
    relative = (run_dir / handoff.CERTIFICATE_FILENAME).as_posix()
    manifest_bytes = (root/'simulations/staging/fixture/fem_run_manifest.json').read_bytes()
    write(root, (run_dir/'fem_run_manifest.json').as_posix(), manifest_bytes)
    cert.update({k:False for k in ('additional_fem_authorized','artifact_retirement_authorized',
        'solver_launch_authorized','independent_human_review','independent_human_review_claimed')})
    cert['source_sha256']={'fixture.py':'c'*64}
    cert['assessment'].update(calibration_disposition='accept',next_trial_run_id=None,equilibrium_status='pass',
                              failed_governed_checks=[],rotational_moment_equilibrium_status='not_assessed')
    entry.update(path=relative,sha256=write(root,relative,cert));row['primary_evidence_path']=relative
    db = root / contract.factory_database_path
    db.parent.mkdir(parents=True)
    with closing(sqlite3.connect(db)) as con, con:
        con.execute('CREATE TABLE fem_jobs(case_id TEXT, case_hash TEXT, trial_index INTEGER, run_id TEXT, state TEXT, acceptance_record TEXT, lease_owner TEXT)')
        con.execute('INSERT INTO fem_jobs VALUES (?,?,?,?,?,?,?)',(row['case_id'],row['case_hash'],1,entry['accepted_run_id'],'accepted',entry['path'],None))
    # Use the actual factory recovery and closure producer on synthetic data.
    # Only the raw-artifact certificate recoverer is substituted in this fixture.
    evidence = recover_governed_wave_acceptance_evidence(repo_root=root,wave_id=contract.wave_id,
        factory_database_path=db,expected_cases=(GovernedWaveExpectedCase(**identity),),
        certificate_recoverer=lambda **kw:json.loads((Path(kw['run_dir'])/handoff.CERTIFICATE_FILENAME).read_text()))
    closure = root / handoff._relative(contract.wave_id)
    closure.parent.mkdir(parents=True)
    monkeypatch.setattr(reg, 'collect_registered_observations', lambda **kw: collect(kw['case_scope']))
    monkeypatch.setattr(ds, 'collect_registered_observations', lambda **kw: collect())
    def run(**overrides):
        atlas['distinct_case_count'] = len(atlas['cases'])
        a = write(root,eo.ATLAS,atlas)
        args = dict(repo_root=root,registry_directory=directory,contract=contract,
                    expected_contract_sha256=contract.contract_sha256,producer_verified_evidence=evidence,
                    expected_atlas_sha256=a,expected_policy_sha256=eo._sha(root/eo.POLICY),
                    owner_authorizes_factory_closure_write=True,owner_authorizes_private_quarantine_write=True,
                    owner_authorizes_private_manifest_write=True)
        args.update(overrides)
        return handoff.finalize_factory_handoff(**args)
    def resume(sha):
        atlas['distinct_case_count']=len(atlas['cases']); a=write(root,eo.ATLAS,atlas)
        return handoff.resume_factory_handoff(repo_root=root,registry_directory=directory,wave_id=contract.wave_id,
            expected_closure_sha256=sha,expected_atlas_sha256=a,expected_policy_sha256=eo._sha(root/eo.POLICY),
            owner_authorizes_private_quarantine_write=True,owner_authorizes_private_manifest_write=True)
    return root,row,atlas,db,evidence,closure,directory,run,resume


def test_original_closure_publication_to_registry_and_replay(producer):
    *_,closure,directory,run,resume=producer
    a=run(); raw=closure.read_bytes(); b=run()
    assert a.closure_created and not b.closure_created
    assert a.workflow.registry.new_observations==1 and b.workflow.registry.replay
    assert a.workflow.population_sha256==b.workflow.population_sha256
    assert raw==closure.read_bytes() and a.closure_sha256==b.closure_sha256
    assert not b.training_authorized and not b.atlas_admission_authorized
    assert resume(a.closure_sha256).closure_created is None


def test_pending_then_resume_without_factory_database(producer):
    root,row,atlas,db,_,closure,directory,run,resume=producer
    atlas['cases'].clear(); a=run()
    assert closure.is_file() and a.workflow.pending_atlas_case_count==1 and a.workflow.registry is None
    assert not list(directory.iterdir())
    db.unlink(); atlas['cases'].append(row)
    b=resume(a.closure_sha256)
    assert b.workflow.registry.new_observations==1 and b.workflow.population_observation_count==1
    assert a.closure_sha256==b.closure_sha256


def test_downstream_failure_preserves_retry_input(producer,monkeypatch):
    *_,closure,directory,run,resume=producer
    with monkeypatch.context() as m:
        m.setattr(handoff,'run_candidate_workflow',lambda **kw: (_ for _ in ()).throw(OSError('fixture interruption')))
        with pytest.raises(OSError): run()
    assert closure.is_file() and not list(directory.iterdir())
    assert resume(eo._sha(closure)).workflow.registry.new_observations==1


@pytest.mark.parametrize('changes',[
    {'owner_authorizes_factory_closure_write':False},
    {'owner_authorizes_private_quarantine_write':False},
    {'owner_authorizes_private_manifest_write':False},
    {'expected_contract_sha256':'0'*64},
    {'expected_policy_sha256':'0'*64},
])
def test_authority_failure_before_publication(producer,changes):
    *_,closure,directory,run,resume=producer
    with pytest.raises(GatewayIntegrityError):run(**changes)
    assert not closure.exists() and not list(directory.iterdir())


@pytest.mark.parametrize('state,lease',[('running',None),('prepared',None),('accepted','worker')])
def test_nonquiescent_factory_rejected(producer,state,lease):
    _,_,_,db,_,closure,directory,run,_=producer
    with closing(sqlite3.connect(db)) as con, con:con.execute('UPDATE fem_jobs SET state=?, lease_owner=?',(state,lease))
    with pytest.raises(GatewayIntegrityError,match='executable or leased'):run()
    assert not closure.exists() and not list(directory.iterdir())


def test_mutated_certificate_rejected_before_publication(producer):
    root,_,_,_,evidence,closure,directory,run,_=producer
    (root/evidence.cases[0].acceptance_record).write_bytes(b'changed')
    with pytest.raises(GatewayIntegrityError,match='certificate byte drift'):run()
    assert not closure.exists() and not list(directory.iterdir())


def test_incomplete_gate_count_rejected_before_publication(producer):
    _,_,_,_,evidence,closure,directory,run,_=producer
    altered=replace(evidence,cases=(replace(evidence.cases[0],hard_gate_count=12),))
    with pytest.raises(GatewayIntegrityError):run(producer_verified_evidence=altered)
    assert not closure.exists() and not list(directory.iterdir())


def test_existing_closure_conflict_is_never_overwritten(producer):
    *_,closure,directory,run,resume=producer
    closure.write_bytes(b'conflicting closure')
    with pytest.raises(GatewayIntegrityError,match='closure conflict'):run()
    assert closure.read_bytes()==b'conflicting closure' and not list(directory.iterdir())


def test_terminal_cli_pending_and_failure(producer):
    root,row,atlas,db,evidence,closure,directory,run,resume=producer
    atlas['cases'].clear(); a=run()
    db.unlink()
    script=Path(__file__).resolve().parents[2]/'scripts/run_phase3_governed_wave_post_fem_rom_hook_v2.py'
    env=dict(os.environ, PYTHONPATH=str(script.parents[1]/'src'))
    args=[sys.executable,'-B',str(script),'--root',str(root),'--registry-directory',str(directory),
          '--wave-id',evidence.wave_id,'--expected-closure-sha256',a.closure_sha256,
          '--expected-atlas-sha256',eo._sha(root/eo.ATLAS),'--expected-policy-sha256',eo._sha(root/eo.POLICY),
          '--owner-authorizes-private-quarantine-write','--owner-authorizes-private-manifest-write']
    result=subprocess.run(args,capture_output=True,text=True,env=env,cwd=script.parents[1])
    assert result.returncode==3, result.stderr
    obj=json.loads(result.stdout.splitlines()[0]); assert obj['workflow']['registry'] is None
    assert obj['workflow']['pending_atlas_case_count']==1 and obj['closure_created'] is None
    args[args.index('--expected-closure-sha256')+1]='0'*64
    failure=subprocess.run(args,capture_output=True,text=True,env=env,cwd=script.parents[1])
    assert failure.returncode==1 and not failure.stdout
    assert not list(directory.iterdir())
