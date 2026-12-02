import json
import pytest
from threadrom import engineering_owner_handoff as h
from threadrom import engineering_owner_registration as reg
from threadrom.engineering_owner_evidence import OwnerEvidencePin
from threadrom.engineering_observations import canonical, digest
from test_owner_research_evidence import evidence
from test_owner_evidence_gateway import query
import threadrom_owner_research_evidence_v1 as historical


def args(evidence):
    kw,*_=evidence
    return {**kw,'owner_confirms_exclusive_window':True}


def test_original_record_and_catalog(evidence):
    a=args(evidence)
    old=historical.register(**evidence[0])
    new=h.complete_owner_handoff(**a)
    assert new.evidence_sha256==old['evidence_sha256'] and new.evidence_already_registered
    assert new.catalog_count==1 and not new.catalog_already_registered
    assert not new.training_authorized and not new.solver_launch_authorized
    again=h.complete_owner_handoff(**a)
    assert again.catalog_sha256==new.catalog_sha256 and again.catalog_already_registered
    same=h.complete_owner_handoff(**a,previous_catalog_sha256=new.catalog_sha256)
    assert same.catalog_sha256==new.catalog_sha256 and same.catalog_count==1
    assert not (a['registry_directory']/'observations_v1.sqlite3').exists()


@pytest.mark.parametrize('flag',['owner_authorizes_private_write','owner_confirms_exclusive_window'])
def test_consent(evidence,flag):
    a=args(evidence);a[flag]=False
    with pytest.raises(RuntimeError): h.complete_owner_handoff(**a)
    assert not list(a['registry_directory'].iterdir())


@pytest.mark.parametrize('kind',['evidence','catalog'])
def test_recover_exact_pending(evidence,kind):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    name=('owner_research_evidence_'+r.case_hash if kind=='evidence' else 'owner_evidence_catalog_'+r.catalog_sha256)+'.json'
    p=a['registry_directory']/name; pending=p.with_name(p.name+'.pending');p.rename(pending)
    recovered=h.complete_owner_handoff(**a)
    assert recovered.catalog_sha256==r.catalog_sha256 and p.is_file() and not pending.exists()


def test_recover_pending_after_link(evidence):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    p=a['registry_directory']/('owner_evidence_catalog_'+r.catalog_sha256+'.json');pending=p.with_name(p.name+'.pending')
    pending.write_bytes(p.read_bytes())
    with pytest.raises(RuntimeError):h.load_owner_catalog(root=a['root'],registry_directory=a['registry_directory'],expected_catalog_sha256=r.catalog_sha256,owner_authorizes_research_query=True)
    assert h.complete_owner_handoff(**a).catalog_sha256==r.catalog_sha256 and not pending.exists()


def test_partial_pending_preserved(evidence):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    p=a['registry_directory']/('owner_research_evidence_'+r.case_hash+'.json');pending=p.with_name(p.name+'.pending');pending.write_bytes(b'partial')
    with pytest.raises(RuntimeError):h.complete_owner_handoff(**a)
    assert pending.read_bytes()==b'partial'


def test_raw_drift_blocks(evidence):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    cert=evidence[-1]/(r.accepted_run_id+'.frd');cert.write_bytes(b'drift')
    with pytest.raises(RuntimeError):h.complete_owner_handoff(**a)
    assert len(list(a['registry_directory'].iterdir()))==2


@pytest.mark.parametrize('bad',['sha','scope','duplicate','order','parent'])
def test_bad_catalog(evidence,bad):
    a=args(evidence);r=h.complete_owner_handoff(**a);p=a['registry_directory']/('owner_evidence_catalog_'+r.catalog_sha256+'.json');obj=json.loads(p.read_bytes())
    if bad=='sha':p.write_bytes(b'x');sha=r.catalog_sha256
    else:
        if bad=='scope':obj['training_authorized']=True
        if bad=='duplicate':obj['entries']*=2
        if bad=='order':obj['entries']=[{'case_hash':'f'*64,'sha256':'a'*64},{'case_hash':'0'*64,'sha256':'b'*64}]
        if bad=='parent':obj['parent_sha256']='bad'
        raw=canonical(obj);sha=digest(raw);(p.parent/('owner_evidence_catalog_'+sha+'.json')).write_bytes(raw)
    with pytest.raises(RuntimeError):h.load_owner_catalog(root=a['root'],registry_directory=a['registry_directory'],expected_catalog_sha256=sha,owner_authorizes_research_query=True)


def test_append_metadata_and_reject_conflict(evidence,monkeypatch):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    record=reg.plan(**{k:a[k] for k in ('root','campaign','wave','completion_sha')})
    # Isolate catalog semantics; certificate recovery exercised in other tests.
    different={**record,'case_hash':'0'*64}
    monkeypatch.setattr(h,'plan',lambda **k:different)
    second=h.complete_owner_handoff(**a,previous_catalog_sha256=r.catalog_sha256)
    assert second.catalog_count==2 and second.catalog_sha256!=r.catalog_sha256
    assert h.load_owner_catalog(root=a['root'],registry_directory=a['registry_directory'],expected_catalog_sha256=r.catalog_sha256,owner_authorizes_research_query=True)==(OwnerEvidencePin(r.case_hash,r.evidence_sha256),)
    different['accepted_run_id']='conflict'
    with pytest.raises(RuntimeError):h.complete_owner_handoff(**a,previous_catalog_sha256=second.catalog_sha256)


def test_gateway_catalog_query(query,evidence,monkeypatch):
    a=args(evidence);r=h.complete_owner_handoff(**a)
    q,*_=query;q.pop('owner_evidence_pins')
    first=h.route_with_owner_catalog(**q,expected_catalog_sha256=r.catalog_sha256)
    assert first.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED'
    assert first.owner_evidence.evidence_sha256==r.evidence_sha256 and not first.training_authorized
    assert first.research is None and first.warm_start is None
    q['owner_authorizes_research_query']=False
    with pytest.raises(RuntimeError):h.route_with_owner_catalog(**q,expected_catalog_sha256=r.catalog_sha256)
