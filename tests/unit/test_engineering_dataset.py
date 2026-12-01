import json
import sqlite3
import pytest
from threadrom import engineering_dataset as ds
from threadrom import engineering_observation_registry as reg
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.rom_v1.independent_release_ingress_v1 import train_from_real_release, ReleaseNotAuthorized
from test_engineering_observations import authority, write
from test_engineering_observation_registry import setup_registry, add_case


@pytest.fixture
def population(setup_registry, authority, monkeypatch):
    root,row,entry,cert,atlas,update,directory,run = setup_registry
    collect = authority[5]
    monkeypatch.setattr(ds, 'collect_registered_observations', lambda **kw: collect())
    def args():
        return dict(repo_root=root, registry_directory=directory, expected_atlas_sha256=eo._sha(root/eo.ATLAS),
                    expected_policy_sha256=eo._sha(root/eo.POLICY))
    def build(): return ds.build_candidate_population(**args())
    def publish(): return ds.publish_candidate_population(**args(), owner_authorizes_private_manifest_write=True)
    run()
    return root,row,entry,cert,atlas,collect,directory,run,build,publish,args


def test_publish_and_replay(population):
    *_,directory,run,build,publish,args = population
    db = directory/'observations_v1.sqlite3'; before = db.read_bytes()
    first, replay = publish(); again, replay2 = publish()
    assert first == again and not replay and replay2 and first.observation_count == first.geometry_group_count == 1
    assert db.read_bytes() == before
    raw = json.loads(first.payload)
    assert set(raw['observations'][0]) == {'observation_id','semantic_sha256','geometry_group_id'}
    assert not raw['training_authorized'] and not raw['partitions_assigned']
    assert (directory/f'candidate_population_{first.sha256}.json').read_bytes() == first.payload
    with pytest.raises(ReleaseNotAuthorized): train_from_real_release(first)


def test_growth(population):
    root,row,entry,cert,atlas,collect,directory,run,build,publish,args = population
    first,_=publish(); other=add_case(root,row,entry,cert,atlas)
    run(((other['case_id'],other['case_hash']),))
    second,_=publish()
    assert second.observation_count==2 and second.geometry_group_count==1 and first.sha256!=second.sha256
    assert (directory/f'candidate_population_{first.sha256}.json').read_bytes()==first.payload


def test_unregistered_new_case(population):
    root,row,entry,cert,atlas,collect,*_,build,publish,args = population
    add_case(root,row,entry,cert,atlas); collect()
    with pytest.raises(GatewayIntegrityError,match='not registered'): build()


def test_stale_registry_not_read(population):
    root,row,entry,cert,atlas,collect,directory,run,build,publish,args = population
    row['dataset_partition']='fixture'; (root/entry['path']).unlink(); collect()
    # Deliberately corrupt old payload: current population does not use it.
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        c.execute('UPDATE batches SET payload=?',(b'not used',))
    result=build()
    assert result.observation_count==0 and result.registry_not_in_current_population==1


def test_conflicting_registry(population):
    *_,directory,run,build,publish,args=population
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        c.execute('UPDATE observations SET semantic_sha=?',('f'*64,))
    with pytest.raises(GatewayIntegrityError,match='semantic conflict'): build()


def test_manifest_no_overwrite(population):
    *_,directory,run,build,publish,args=population
    first,_=publish(); path=directory/f'candidate_population_{first.sha256}.json'; path.write_bytes(b'wrong')
    with pytest.raises(GatewayIntegrityError,match='byte mismatch'): publish()
    assert path.read_bytes()==b'wrong'


def test_authorization(population):
    *_,args=population
    with pytest.raises(GatewayIntegrityError,match='not authorized'): ds.publish_candidate_population(**args())


def test_geometry_group():
    x={'thread_designation':'M12x1.75', **dict.fromkeys(ds.GEOMETRY_FIELDS, 10.0)}
    g=ds.geometry_group(x)
    assert g==ds.geometry_group({**x,'target_preload_n':123,'bolt_material_id':'other'})
    assert g!=ds.geometry_group({**x,'head_member_thickness_mm':11.0})
    assert g==ds.geometry_group({**x,'head_member_thickness_mm':10.00000000001})


def test_first_batch_membership(population):
    *_,directory,run,build,publish,args=population
    with sqlite3.connect(directory/'observations_v1.sqlite3') as c:
        c.execute('DELETE FROM batch_members')
    with pytest.raises(GatewayIntegrityError,match='membership missing'): build()


def test_original_m5l_group_identity():
    # Golden identity generated using the exact frozen M5L features() function.
    inputs={'thread_designation':'M12x1.75','head_member_thickness_mm':10.0,
            'nut_member_thickness_mm':10.0,'member_outer_diameter_mm':30.0,
            'member_clearance_hole_diameter_mm':13.2}
    assert ds.geometry_group(inputs) == '0374a012e402492d246e364c13e38e447f168f2e71f2c3bae92c9e4a26d14950'


def test_no_historical_payload_sql_read(population, monkeypatch):
    *_,directory,run,build,publish,args=population
    original=sqlite3.connect
    def connect(*a,**kw):
        con=original(*a,**kw)
        def guard(action, table, column, database, trigger):
            if action==sqlite3.SQLITE_READ and table=='batches' and column=='payload':
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        con.set_authorizer(guard)
        return con
    monkeypatch.setattr(ds.sqlite3,'connect',connect)
    assert build().observation_count==1
