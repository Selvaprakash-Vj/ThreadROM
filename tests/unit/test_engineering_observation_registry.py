from copy import deepcopy
import sqlite3
import pytest
from threadrom import engineering_observation_registry as reg
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from test_engineering_observations import authority, write


@pytest.fixture
def setup_registry(authority, monkeypatch, tmp_path_factory):
    root,row,entry,cert,atlas,collect,update=authority
    directory=tmp_path_factory.mktemp('private-registry')
    def run(scope=None, **changes):
        fresh=collect(scope)
        monkeypatch.setattr(reg,'collect_registered_observations', lambda **kw: fresh)
        args=dict(repo_root=root,registry_directory=directory,
                  expected_atlas_sha256=eo._sha(root/eo.ATLAS),expected_policy_sha256=eo._sha(root/eo.POLICY),
                  owner_authorizes_private_quarantine_write=True,case_scope=scope)
        args.update(changes)
        return reg.register_current_observations(**args)
    return root,row,entry,cert,atlas,update,directory,run


def test_first_and_replay(setup_registry):
    *_,directory,run=setup_registry
    first=run(); again=run()
    assert (first.new_observations,first.unique_observations,first.batch_count,first.replay)==(1,1,1,False)
    assert (again.new_observations,again.reused_observations,again.unique_observations,again.batch_count,again.replay)==(0,1,1,1,True)
    assert again.batch_sha256==first.batch_sha256 and not again.training_authorized and not again.dataset_admission_authorized
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        raw=c.execute('SELECT payload FROM batches').fetchone()[0]
        assert eo.digest(raw)==first.batch_sha256


def add_case(root,row,entry,cert,atlas):
    other=deepcopy(row); other.update(case_id='new-case',case_hash='b'*64,case_run_id='trm_fem_bbbbbbbbbbbb')
    othercert=deepcopy(cert)
    for value in (othercert,othercert['assessment']):
        value.update({k:other[k] for k in ('case_id','case_hash','case_run_id')},run_id=other['case_run_id']+'_cal_01')
    othercert['artifact_sha256']={'manifest':write(root,'simulations/staging/new/fem_run_manifest.json',{'run_id':othercert['run_id'],'case_hash':other['case_hash'],'disposition':'succeeded','return_code':0,'job_finished':True})}
    path='simulations/staging/new/accepted.json'
    other['primary_evidence_path']=path
    other['evidence']=[{**entry,'path':path,'sha256':write(root,path,othercert),'accepted_run_id':othercert['run_id']}]
    atlas['cases'].append(other)
    return other


def test_population_growth_and_scoped_ingestion(setup_registry):
    root,row,entry,cert,atlas,_,_,run=setup_registry
    first=run()
    other=add_case(root,row,entry,cert,atlas)
    scoped=run(((other['case_id'],other['case_hash']),))
    assert (scoped.new_observations,scoped.unique_observations,scoped.batch_count)==(1,2,2)
    whole=run()
    assert (whole.new_observations,whole.reused_observations,whole.unique_observations,whole.batch_count)==(0,2,2,3)
    assert whole.batch_sha256!=first.batch_sha256


def test_conflicting_response_atomic(setup_registry):
    root,row,entry,cert,atlas,update,directory,run=setup_registry
    first=run()
    add_case(root,row,entry,cert,atlas)
    cert['assessment']['physics_result_evidence']['deformation_state'].update(member_shortening_mm=.003,head_bearing_mean_uz_mm=.004)
    update()
    with pytest.raises(GatewayIntegrityError,match='Conflicting observation'):
        run()
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        assert c.execute('SELECT count(*) FROM batches').fetchone()[0]==1
        assert c.execute('SELECT count(*) FROM observations').fetchone()[0]==1
        assert c.execute('SELECT sha FROM batches').fetchone()[0]==first.batch_sha256


def test_denied_write(setup_registry):
    *_,directory,run=setup_registry
    with pytest.raises(GatewayIntegrityError,match='not authorized'):
        run(owner_authorizes_private_quarantine_write=False)
    assert not list(directory.iterdir())


def test_repo_boundary(setup_registry):
    root,*_,run=setup_registry
    with pytest.raises(GatewayIntegrityError,match='outside repository'):
        run(registry_directory=root)


def test_foreign_db_not_overwritten(setup_registry):
    *_,directory,run=setup_registry
    db=directory/'observations_v1.sqlite3'
    with sqlite3.connect(db) as c:
        c.execute('CREATE TABLE other (x INTEGER)')
    before=db.read_bytes()
    with pytest.raises(GatewayIntegrityError,match='version mismatch'):
        run()
    assert before==db.read_bytes()


def test_corrupted_replay_fails(setup_registry):
    *_,directory,run=setup_registry
    run()
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        c.execute('UPDATE batches SET payload=?',(b'{}',))
    with pytest.raises(GatewayIntegrityError,match='Stored batch byte mismatch'):
        run()


def test_denied_evidence_never_stored(setup_registry):
    root,row,entry,_,_,_,_,run=setup_registry
    row['case_id']='sealed-fixture-0'
    (root/entry['path']).unlink()
    result=run()
    assert result.batch_observations==0 and result.unique_observations==0


def test_linked_directory(setup_registry,tmp_path_factory):
    *_,directory,run=setup_registry
    alias=tmp_path_factory.mktemp('alias-parent')/'alias'
    try:
        alias.symlink_to(directory,target_is_directory=True)
    except OSError:
        pytest.skip('host symlink privileges unavailable')
    with pytest.raises(GatewayIntegrityError,match='Linked registry path'):
        run(registry_directory=alias)


def test_authority_drift_no_write(setup_registry,monkeypatch):
    root,*_,directory,run=setup_registry
    original=reg._fresh_rows
    def drift(batch):
        output=original(batch)
        (root/eo.ATLAS).write_bytes(b'{}')
        return output
    monkeypatch.setattr(reg,'_fresh_rows',drift)
    with pytest.raises(GatewayIntegrityError,match='Authority drift'):
        run()
    assert not list(directory.iterdir())
