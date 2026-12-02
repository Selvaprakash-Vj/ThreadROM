from pathlib import Path
import shutil
from hashlib import sha256
import pytest
from threadrom import engineering_owner_response_extraction as E
from threadrom import engineering_response_model as M

@pytest.fixture
def evidence(tmp_path):
    root=tmp_path;archive=root/'scripts/e3_recovery_v1';archive.mkdir(parents=True)
    actual=Path(__file__).resolve().parents[2]/'scripts/e3_recovery_v1'
    for name in ('threadrom_e3_nodal_response_history_v1.py','threadrom_e3_evidence_inventory_v1.py'):shutil.copyfile(actual/name,archive/name)
    run='trm_fem_0123456789ab_cal_01';d=root/'run';d.mkdir();cert=d/'certificate.json';cert.write_bytes(b'{}');m=E.parser(root)
    deck=b'*NODE\n'+b''.join(f'{i},0,0,0\n'.encode() for i in range(1,17))
    for k,name in enumerate(E.H.REGIONS):deck+=f'*ELEMENT, TYPE=C3D4, ELSET={name}\n{k+1}, {4*k+1},{4*k+2},{4*k+3},{4*k+4}\n'.encode()
    sta=b''.join(f'1 {i} 1 1 {i/20:.5f} {i/20:.5f} .05\n'.encode() for i in range(1,21));frd=b''
    for i in range(1,21):
        for j,(name,values) in enumerate((('DISP',[3,4,0]),('STRESS',[100,0,0,0,0,0]),('TOSTRAIN',[.001,0,0,0,0,0]))):
            frd+=f'    1PSTEP {3*(i-1)+j+1} {i} 1\n'.encode()+b'  100CL     '+f'{i/20:12.5E}\n'.encode()+f' -4 {name} {len(m.SCHEMAS[name])}\n'.encode()
            frd+=b''.join(f' -5 {c}\n'.encode() for c in m.SCHEMAS[name])
            for k in range(1,17):frd+=f' -1{k:10d}'.encode()+b''.join(f'{v: .5E}'.encode() for v in values)+b'\n'
            frd+=b' -3\n'
    pins={}
    for key,ext,raw in [('input_deck','.inp',deck),('sta','.sta',sta),('frd','.frd',frd)]:
        (d/(run+ext)).write_bytes(raw);pins[key]=sha256(raw).hexdigest()
    return root,{'case_hash':'a'*64,'accepted_run_id':run,'certificate':{'path':'run/certificate.json','sha256':sha256(b'{}').hexdigest()},'artifact_sha256':pins}

def test_generic_extraction(evidence):
    root,r=evidence;d=E.extract_payload(root,r);raw=M.encode(d);path=root/'history.json';path.write_bytes(raw);a=d['source_artifact_sha256'];p=E.H.HistoryPin(sha256(raw).hexdigest(),r['case_hash'],r['accepted_run_id'],r['certificate']['sha256'],E.EXTRACTOR,E.INVENTORY,a['input_deck'],a['frd'],a['sta']);h=E.H.load_nodal_history(path,p)
    assert len(h.keys)==192 and len(h.checkpoints)==20
    assert h.query(E.H.ResponseKey('BOLT','displacement_magnitude_mm','max')).values==(5.,)*20

def test_hash_drift(evidence):
    root,r=evidence;r['artifact_sha256']['frd']='0'*64
    with pytest.raises(ValueError,match='FRD SHA'):E.extract_payload(root,r)

def test_raw_consent():
    with pytest.raises(ValueError,match='consent'):E.extract_owner_history(None,None,campaign=None,wave=None,completion_sha256=None,registry_directory=None,catalog_sha256=None,report_directory=None)
