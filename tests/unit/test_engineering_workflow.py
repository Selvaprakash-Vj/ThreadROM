from pathlib import Path
import pytest
from threadrom import engineering_workflow as wf
from threadrom import engineering_dataset as ds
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
def flow(authority, monkeypatch, tmp_path_factory):
    root,row,entry,cert,atlas,collect,_ = authority
    directory = tmp_path_factory.mktemp('workflow-private')
    monkeypatch.setattr(reg, 'collect_registered_observations', lambda **kw: collect(kw['case_scope']))
    monkeypatch.setattr(ds, 'collect_registered_observations', lambda **kw: collect())
    def run(rows=None, **changes):
        atlas['distinct_case_count'] = len(atlas['cases'])
        atlas_sha = write(root, eo.ATLAS, atlas)
        args = dict(repo_root=root, registry_directory=directory,
                    expected_atlas_sha256=atlas_sha, expected_policy_sha256=eo._sha(root/eo.POLICY),
                    mode='reconcile', owner_authorizes_private_quarantine_write=True,
                    owner_authorizes_private_manifest_write=True)
        if rows is not None:
            # The fixture producer uses the existing closure writer.
            wave = 'fixture-W' + str(len(rows)) + rows[0]['case_hash'][:3]
            evidence = []
            for r in rows:
                e = r['evidence'][0]
                evidence.append(GovernedCaseAcceptanceEvidence(case_id=r['case_id'],case_hash=r['case_hash'],
                    case_run_id=r['case_run_id'],run_id=e['accepted_run_id'],trial_index=1,
                    acceptance_record=e['path'],certificate_sha256=e['sha256'],hard_gate_count=13,
                    accepted_increment_count=20,rotational_moment_equilibrium_status='not_assessed'))
            closure = build_governed_wave_closure_record(evidence=GovernedWaveAcceptanceEvidence(wave_id=wave,
                authorized_case_count=len(rows),cases=tuple(evidence)),execution_contract_sha256='1'*64,
                owner_authorization_sha256='2'*64,preparation_index_sha256='3'*64)
            rel = f'docs/phase3_governed_wave_closure/{wave}.wave_closure.json'
            args.update(mode='completion', wave_id=wave, closure_relative_path=rel,
                        expected_closure_sha256=write(root,rel,closure))
        args.update(changes)
        return wf.run_candidate_workflow(**args)
    return root,row,entry,cert,atlas,directory,run


def test_reconcile_and_exact_replay(flow):
    *_,directory,run=flow
    a=run(); before=(directory/'observations_v1.sqlite3').read_bytes(); b=run()
    assert a.registry.new_observations==1 and b.registry.replay
    assert a.population_sha256==b.population_sha256 and b.population_already_published
    assert b.population_observation_count==1 and b.geometry_group_count==1
    assert (directory/'observations_v1.sqlite3').read_bytes()==before
    assert not b.training_authorized and not b.production_promotion_authorized


def test_completion_growth_and_replay(flow):
    root,row,entry,cert,atlas,directory,run=flow
    first=run([row]); other=add_case(root,row,entry,cert,atlas)
    second=run([other]); third=run([other])
    assert second.registry.new_observations==1 and second.registry.batch_observations==1
    assert second.population_observation_count==2 and second.population_sha256!=first.population_sha256
    assert third.registry.replay and third.population_already_published
    assert third.population_sha256==second.population_sha256
    assert len(list(directory.glob('candidate_population_*.json')))==2


def test_pending_no_registry_or_manifest_access(flow,monkeypatch):
    root,row,entry,cert,atlas,directory,run=flow
    atlas['cases'].clear()
    def forbidden(**kw): pytest.fail('Pending workflow must not access intake/publication')
    monkeypatch.setattr(wf,'publish_candidate_population',forbidden)
    monkeypatch.setattr(reg,'collect_registered_observations',forbidden)
    a=run([row]); assert a.pending_atlas_case_count==1 and a.registry is None
    assert a.population_sha256 is None and not list(directory.iterdir())


def test_pending_then_resume(flow):
    root,row,entry,cert,atlas,directory,run=flow
    atlas['cases'].clear(); a=run([row]); atlas['cases'].append(row)
    b=run([row]); assert a.closure_sha256==b.closure_sha256
    assert b.registry.new_observations==1 and b.population_observation_count==1


def test_publication_interruption_and_replay(flow,monkeypatch):
    *_,directory,run=flow
    with monkeypatch.context() as m:
        def fail(**kw): raise OSError('fixture publication interruption')
        m.setattr(wf,'publish_candidate_population',fail)
        with pytest.raises(OSError):run()
    assert (directory/'observations_v1.sqlite3').is_file()
    assert not list(directory.glob('candidate_population_*.json'))
    a=run(); assert a.registry.replay and a.registry.new_observations==0
    assert a.population_observation_count==1


def test_other_unregistered_case_requires_explicit_reconciliation(flow):
    root,row,entry,cert,atlas,directory,run=flow
    add_case(root,row,entry,cert,atlas)
    with pytest.raises(GatewayIntegrityError,match='not registered'):run([row])
    assert not list(directory.glob('candidate_population_*.json'))
    result=run(); assert result.registry.new_observations==1 and result.population_observation_count==2


@pytest.mark.parametrize('changes',[
    {'owner_authorizes_private_manifest_write':False},
    {'owner_authorizes_private_quarantine_write':False},
    {'mode':'unknown'}, {'mode':'completion'}, {'wave_id':'unexpected'},
    {'expected_policy_sha256':'0'*64}, {'expected_atlas_sha256':'0'*64},
])
def test_invalid_request_no_write(flow,changes):
    *_,directory,run=flow
    with pytest.raises(GatewayIntegrityError):run(**changes)
    assert not list(directory.iterdir())
