from copy import deepcopy
import json
from pathlib import Path
import pytest
from threadrom import engineering_atlas_versions as av
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.factory.governed_wave_closure import (GovernedCaseAcceptanceEvidence, GovernedWaveAcceptanceEvidence, build_governed_wave_closure_record)


def write(root, relative, raw):
    p=root/relative; p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(raw if isinstance(raw,bytes) else av.canonical(raw))
    return av._sha(p)


@pytest.fixture
def scenario(tmp_path):
    root=tmp_path
    policy=write(root,av.POLICY,b'opaque synthetic policy, deliberately not TOML')
    base_row={'case_id':'base','case_hash':'a'*64,'case_run_id':'trm_fem_aaaaaaaaaaaa','evidence':[{'path':'simulations/staging/old/cert.json','sha256':'b'*64,'kind':'legacy'}], 'dataset_partition':None,'engineering_inputs':{'fixture':'preserve'}}
    atlas={'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':policy,'distinct_case_count':1,'acceptance_source_count':1,'cases':[base_row]}
    frozen=write(root,av.ATLAS,atlas)
    def closure(wave='TRM-DDOE-001-W06', identifiers=(('next','c'),), mutate=None):
        campaign, token=wave.rsplit('-',1); cases=[]
        for name,char in identifiers:
            cr='trm_fem_'+char*12; run=cr+'_cal_01'
            path=(Path('simulations/staging/phase3_diversified_doe')/campaign/token/'solver_preparation'/cr/run/av.CERTIFICATE_FILENAME).as_posix()
            sha=write(root,path,b'opaque synthetic certificate; deliberately not JSON')
            cases.append(GovernedCaseAcceptanceEvidence(case_id=name,case_hash=char*64,case_run_id=cr,run_id=run,trial_index=1,acceptance_record=path,certificate_sha256=sha,hard_gate_count=13,accepted_increment_count=20,rotational_moment_equilibrium_status='not_assessed'))
        record=build_governed_wave_closure_record(evidence=GovernedWaveAcceptanceEvidence(wave_id=wave,authorized_case_count=len(cases),cases=tuple(cases)),execution_contract_sha256='1'*64,owner_authorization_sha256='2'*64,preparation_index_sha256='3'*64)
        if mutate: mutate(record)
        rel=f'docs/phase3_governed_wave_closure/{wave}.wave_closure.json'
        sha=write(root,rel,record)
        return dict(repo_root=root,expected_frozen_atlas_sha256=frozen,expected_parent_sha256=frozen,expected_policy_sha256=policy,wave_id=wave,expected_closure_sha256=sha), record
    return root,atlas,closure


def publish(args):
    return av.publish_successor_atlas(**args,owner_authorizes_metadata_version_write=True)


def test_publish_and_replay(scenario):
    root,atlas,closure=scenario
    args,_=closure(identifiers=(('next','c'),('next2','d')))
    plan=av.plan_successor_atlas(**args)
    assert not (root/av.VERSION_DIR).exists()
    snapshot, existed=publish(args)
    assert snapshot==plan and not existed and snapshot.new_case_count==2 and snapshot.distinct_case_count==3
    assert not snapshot.source_inspection_authorized and not snapshot.training_authorized
    assert publish(args)==(snapshot,True)
    obj=json.loads(snapshot.payload)
    assert obj['atlas']['cases'][0]==atlas['cases'][0]
    assert all(v is None for k,v in obj['atlas']['cases'][1]['engineering_inputs'].items() if k in av.CANONICAL_DA04_FIELDS)
    assert (root/av.ATLAS).read_bytes()==av.canonical(atlas)
    assert (root/snapshot.relative_path).read_bytes()==snapshot.payload
    assert not (root/'simulations/staging/old/cert.json').exists()


def test_growth_and_existing_parent_replay(scenario):
    root,_,closure=scenario
    first,_=closure(); a,_=publish(first)
    again, existed=publish({**first,'expected_parent_sha256':a.sha256})
    assert existed and again.sha256==a.sha256 and again.new_case_count==0
    second,_=closure('TRM-DDOE-001-W07',(('third','d'),))
    b,existed=publish({**second,'expected_parent_sha256':a.sha256})
    assert not existed and b.distinct_case_count==3 and b.parent_sha256==a.sha256
    assert (root/a.relative_path).read_bytes()==a.payload
    third,_=closure('TRM-DDOE-001-W08',(('fourth','e'),))
    c,_=publish({**third,'expected_parent_sha256':b.sha256})
    assert c.distinct_case_count==4


@pytest.mark.parametrize('which',['frozen','policy','closure','certificate','parent'])
def test_wrong_authority(scenario,which):
    root,_,closure=scenario; args,record=closure()
    if which=='certificate': (root/record['cases'][0]['acceptance_record']).write_bytes(b'changed')
    else: args['expected_'+ {'frozen':'frozen_atlas','policy':'policy','closure':'closure','parent':'parent'}[which] +'_sha256']='f'*64
    with pytest.raises(GatewayIntegrityError): publish(args)
    assert not (root/av.VERSION_DIR).exists()


@pytest.mark.parametrize('ids',[(('base','c'),),(('different','a'),)])
def test_identity_collision(scenario,ids):
    root,_,closure=scenario; args,_=closure(identifiers=ids)
    with pytest.raises(GatewayIntegrityError): publish(args)
    assert not (root/av.VERSION_DIR).exists()


def test_tampered_parent(scenario):
    root,_,closure=scenario; args,_=closure(); a,_=publish(args)
    record=json.loads(a.payload); record['atlas']['cases'][0]['engineering_inputs']['fixture']='changed'
    data=av.canonical(record); sha=av.digest(data); write(root,av._version_path(sha),data)
    b,_=closure('TRM-DDOE-001-W07',(('third','d'),))
    with pytest.raises(GatewayIntegrityError): publish({**b,'expected_parent_sha256':sha})


def test_forged_lineage_row_rejected(scenario):
    root,_,closure=scenario; args,_=closure(); a,_=publish(args)
    record=json.loads(a.payload); record['atlas']['cases'][1]['engineering_inputs']['target_preload_n']=123
    raw=av.canonical(record); sha=av.digest(raw); write(root,av._version_path(sha),raw)
    b,_=closure('TRM-DDOE-001-W07',(('third','d'),))
    with pytest.raises(GatewayIntegrityError): publish({**b,'expected_parent_sha256':sha})


def test_previous_closure_changed(scenario):
    root,_,closure=scenario; args,_=closure(); a,_=publish(args)
    (root/'docs/phase3_governed_wave_closure/TRM-DDOE-001-W06.wave_closure.json').write_bytes(b'changed')
    b,_=closure('TRM-DDOE-001-W07',(('third','d'),))
    with pytest.raises(GatewayIntegrityError): publish({**b,'expected_parent_sha256':a.sha256})


def test_conflicting_acceptance_path(scenario):
    root,_,closure=scenario
    args,record=closure(mutate=lambda r:r['cases'][0].update(acceptance_record='wrong.json'))
    write(root,'wrong.json',b'wrong')
    with pytest.raises(GatewayIntegrityError): publish(args)


def test_unauthorized(scenario):
    root,_,closure=scenario; args,_=closure()
    with pytest.raises(GatewayIntegrityError): av.publish_successor_atlas(**args)
    assert not (root/av.VERSION_DIR).exists()


def test_existing_file_conflict(scenario):
    root,_,closure=scenario; args,_=closure(); a=av.plan_successor_atlas(**args)
    write(root,a.relative_path,b'wrong')
    with pytest.raises(GatewayIntegrityError): publish(args)
    assert (root/a.relative_path).read_bytes()==b'wrong'


def test_original_da11_boundary_preserved(scenario):
    from threadrom.factory.rom_dataset_holdout_protection import evaluate_member_shortening_holdout_protection, RomDatasetHoldoutProtectionError
    root,_,closure=scenario; args,_=closure(); a,_=publish(args)
    with pytest.raises(RomDatasetHoldoutProtectionError):
        evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=a.sha256,expected_policy_sha256=args['expected_policy_sha256'],case_id='next',case_hash='c'*64)


def test_archived_certificate_reference(scenario):
    root,_,closure=scenario
    def archive(record):
        c=record['cases'][0]
        old=root/c['acceptance_record']
        relative=(Path('simulations/archive/accepted')/c['case_run_id']/c['run_id']/av.CERTIFICATE_FILENAME).as_posix()
        write(root,relative,old.read_bytes()); old.unlink(); c['acceptance_record']=relative
    args,_=closure(mutate=archive)
    snapshot,_=publish(args)
    assert snapshot.new_case_count==1
    assert json.loads(snapshot.payload)['atlas']['cases'][1]['primary_evidence_path'].startswith('simulations/archive/')
