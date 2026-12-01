from copy import deepcopy
import sqlite3
import pytest
from threadrom import engineering_completion as ec
from threadrom import engineering_observation_registry as reg
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.factory.governed_wave_closure import (
    GovernedCaseAcceptanceEvidence, GovernedWaveAcceptanceEvidence,
    build_governed_wave_closure_record,
)
from test_engineering_observations import authority, write
from test_engineering_observation_registry import add_case


@pytest.fixture
def completion(authority, monkeypatch, tmp_path_factory):
    root,row,entry,cert,atlas,collect,_ = authority
    directory = tmp_path_factory.mktemp('completion-private')
    wave='campaign-new-W123'
    def record(rows, producer_wave=wave):
        evidence=[]
        for r in rows:
            e=r['evidence'][0]
            evidence.append(GovernedCaseAcceptanceEvidence(case_id=r['case_id'],case_hash=r['case_hash'],
                case_run_id=r['case_run_id'],run_id=e['accepted_run_id'],trial_index=1,
                acceptance_record=e['path'],certificate_sha256=e['sha256'],hard_gate_count=13,
                accepted_increment_count=20,rotational_moment_equilibrium_status='not_assessed'))
        return build_governed_wave_closure_record(evidence=GovernedWaveAcceptanceEvidence(wave_id=producer_wave,
            authorized_case_count=len(rows),cases=tuple(evidence)),execution_contract_sha256='1'*64,
            owner_authorization_sha256='2'*64,preparation_index_sha256='3'*64)
    closure=record([row])
    def run(producer_wave=wave, *, routed=False, **override):
        active_relative=f'docs/phase3_governed_wave_closure/{producer_wave}.wave_closure.json'
        atlas['distinct_case_count']=len(atlas['cases'])
        a=write(root,eo.ATLAS,atlas)
        c=write(root,active_relative,closure)
        def actual_intake(**kw):
            assert kw['expected_atlas_sha256']==a
            return collect(kw['case_scope'])
        monkeypatch.setattr(reg,'collect_registered_observations',actual_intake)
        args=dict(repo_root=root,registry_directory=directory,wave_id=producer_wave,closure_relative_path=active_relative,
            expected_closure_sha256=c,expected_atlas_sha256=a,expected_policy_sha256=eo._sha(root/eo.POLICY),
            owner_authorizes_private_quarantine_write=True)
        args.update(override)
        return (ec.route_completed_wave if routed else ec.register_completed_wave)(**args)
    return root,row,entry,cert,atlas,directory,closure,record,run


def test_original_closure_to_registry_and_replay(completion):
    *_,run=completion
    a=run(); b=run()
    assert a.completed_case_count==1 and a.registry.new_observations==1
    assert b.closure_sha256==a.closure_sha256 and b.registry.replay and b.registry.reused_observations==1
    assert not b.registry.training_authorized and not b.registry.dataset_admission_authorized


def test_incremental_completion_only(completion):
    root,row,entry,cert,atlas,_,closure,record,run=completion
    run()
    other=add_case(root,row,entry,cert,atlas)
    # The next producer completion contains only the new case. No old labels are reread.
    closure.clear(); closure.update(record([other],producer_wave='campaign-next-W124'))
    (root/entry['path']).unlink()
    next_=run(producer_wave='campaign-next-W124')
    assert next_.completed_case_count==1 and next_.registry.unique_observations==2
    assert next_.registry.new_observations==1 and next_.registry.batch_observations==1


def test_multiple_cases_dynamic(completion):
    root,row,entry,cert,atlas,_,closure,record,run=completion
    other=add_case(root,row,entry,cert,atlas)
    closure.clear(); closure.update(record([row,other]))
    result=run()
    assert result.completed_case_count==2 and result.registry.new_observations==2


@pytest.mark.parametrize('mutate',[
    lambda c:c.update(record_status='DRAFT'),
    lambda c:c.update(unexpected_field='unexpected'),
    lambda c:c.update(accepted_case_count=0),
    lambda c:c['governance'].update(dataset_admission_authorized=True),
    lambda c:c['cases'][0].update(case_hash='f'*64),
    lambda c:c['cases'][0].update(certificate_sha256='f'*64),
    lambda c:c['cases'][0].update(run_id='invalid'),
    lambda c:c['cases'][0].update(hard_gate_count=12),
    lambda c:c['cases'][0].update(response=1.0),
    lambda c:c['cases'][0].update(rotational_moment_equilibrium_status='certified'),
    lambda c:(c['cases'].append(deepcopy(c['cases'][0])),c.update(authorized_case_count=2,accepted_case_count=2)),
])
def test_invalid_closure_no_database(completion,mutate):
    *_,directory,closure,record,run=completion
    mutate(closure)
    with pytest.raises(GatewayIntegrityError):run()
    assert not list(directory.iterdir())


@pytest.mark.parametrize('override',[
    {'owner_authorizes_private_quarantine_write':False},
    {'expected_closure_sha256':'0'*64},
    {'expected_atlas_sha256':'0'*64},
    {'expected_policy_sha256':'0'*64},
    {'wave_id':'other-wave'},
    {'closure_relative_path':'../outside.json'},
])
def test_authority_boundaries(completion,override):
    *_,directory,closure,record,run=completion
    with pytest.raises(GatewayIntegrityError):run(**override)
    assert not list(directory.iterdir())


def test_protected_scope_no_certificate_read(completion):
    root,row,entry,cert,atlas,_,closure,record,run=completion
    row['case_id']='sealed-fixture-0'
    closure.clear(); closure.update(record([row]))
    (root/entry['path']).unlink()
    result=run()
    assert result.completed_case_count==1 and result.registry.unique_observations==0
    assert not result.registry.training_authorized


def test_atlas_ambiguous_primary(completion):
    root,row,entry,cert,atlas,directory,closure,record,run=completion
    row['evidence'].append(deepcopy(entry))
    with pytest.raises(GatewayIntegrityError):run()
    assert not list(directory.iterdir())


def test_pending_then_resume(completion, monkeypatch):
    root,row,entry,cert,atlas,directory,closure,record,run=completion
    atlas['cases'].clear()
    with monkeypatch.context() as m:
        def forbidden(*args, **kwargs):
            pytest.fail('pending branch must not invoke oracle or registry')
        m.setattr(ec,'register_completed_wave',forbidden)
        m.setattr(ec,'evaluate_member_shortening_holdout_protection',forbidden)
        result=run(routed=True)
        assert result.status=='PENDING_GOVERNED_ATLAS_ADMISSION'
        assert result.pending_atlas_case_count==1 and result.registered_case_count==0
        assert result.registry is None and not list(directory.iterdir())
        assert run(routed=True)==result
    atlas['cases'].append(row)
    admitted=run(routed=True)
    assert admitted.closure_sha256==result.closure_sha256
    assert admitted.atlas_sha256!=result.atlas_sha256
    assert admitted.status=='QUARANTINE_INTAKE_PROCESSED'
    assert admitted.registry.new_observations==1
    assert run(routed=True).registry.replay


def test_mixed_scope_waits_without_partial_registration(completion):
    root,row,entry,cert,atlas,directory,closure,record,run=completion
    other=add_case(root,row,entry,cert,atlas)
    closure.clear(); closure.update(record([row,other]))
    atlas['cases'].remove(other)
    result=run(routed=True)
    assert result.registered_case_count==1 and result.pending_atlas_case_count==1
    assert result.registry is None and not list(directory.iterdir())


@pytest.mark.parametrize('field,value',[('case_id','different'),('case_hash','f'*64)])
def test_conflicts_not_pending(completion,field,value):
    *_,directory,closure,record,run=completion
    closure['cases'][0][field]=value
    with pytest.raises(GatewayIntegrityError):run(routed=True)
    assert not list(directory.iterdir())


def test_routed_invalid_pin(completion):
    *_,directory,closure,record,run=completion
    with pytest.raises(GatewayIntegrityError):run(routed=True,expected_atlas_sha256='0'*64)
    assert not list(directory.iterdir())


def test_routed_no_write_authority(completion):
    *_,directory,closure,record,run=completion
    with pytest.raises(GatewayIntegrityError):run(routed=True,owner_authorizes_private_quarantine_write=False)
    assert not list(directory.iterdir())


def test_routed_registered_bad_certificate_binding(completion):
    *_,directory,closure,record,run=completion
    closure['cases'][0]['certificate_sha256']='f'*64
    with pytest.raises(GatewayIntegrityError):run(routed=True)
    assert not list(directory.iterdir())


def test_cli_pending_exit_code(completion, monkeypatch, capsys):
    import importlib.util
    import sys
    from pathlib import Path
    root,row,entry,cert,atlas,directory,closure,record,run=completion
    atlas['cases'].clear()
    result=run(routed=True)
    script=Path(__file__).resolve().parents[2] / 'scripts/threadrom_e2_post_fem_completion.py'
    spec=importlib.util.spec_from_file_location('completion_cli_fixture',script)
    cli=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(cli,'route_completed_wave',lambda **kw:result)
    monkeypatch.setattr(sys,'argv',[str(script),'--root',str(root),'--registry-directory',str(directory),
        '--wave-id','fixture','--closure-relative-path','unused','--expected-closure-sha256','unused',
        '--expected-atlas-sha256','unused','--expected-policy-sha256','unused',
        '--owner-authorizes-private-quarantine-write','--route-completion'])
    assert cli.main()==3
    assert 'PENDING_GOVERNED_ATLAS_ADMISSION' in capsys.readouterr().out
