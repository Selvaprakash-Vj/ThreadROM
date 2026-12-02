import copy
import pytest
from threadrom import engineering_response_lifecycle as L
from test_engineering_response_growth import extra
from test_engineering_response_trajectory import pop

@pytest.fixture(scope='module')
def report():
    b=pop();return L.G.compare(b,(extra(b),))

def test_assess_recomputes(report):
    r=L.assess(report);assert r['matched_cases']==6 and r['matched_groups']==6 and not r['promotion_authorized']
    assert r['matched_summary']['baseline']['endpoint_median_nmae_percent']==pytest.approx(report['matched_summary']['baseline']['endpoint_median_nmae_percent'])
    assert r['disposition']=='RETAIN_BASELINE' # synthetic near-exact baseline cannot meet strict improvement

def test_forged_metrics(report):
    r=copy.deepcopy(report);r['matched_summary']['challenger']['endpoint_median_nmae_percent']+=1
    with pytest.raises(ValueError,match='metric drift'):L.assess(r)

def test_fold_leakage(report):
    r=copy.deepcopy(report);r['folds'][0]['challenger_training'].append(r['folds'][0]['evaluation'][0])
    with pytest.raises(ValueError,match='Fold exclusion'):L.assess(r)

def test_scope_and_coverage(report):
    r=copy.deepcopy(report);r['promotion_authorized']=True
    with pytest.raises(ValueError,match='authority'):L.assess(r)
    r=copy.deepcopy(report);r['lost_cases']=[r['matched_cases'][0]]
    with pytest.raises(ValueError,match='Paired case'):L.assess(r)

def test_read_pin(tmp_path):
    p=tmp_path/'r.json';p.write_bytes(b'{}');h=L.sha256(p.read_bytes()).hexdigest()
    assert L.read_pinned(p,h)=={}
    with pytest.raises(ValueError,match='digest mismatch'):L.read_pinned(p,'0'*64)

def test_explicit_consent():
    with pytest.raises(ValueError,match='authorization'):L.review(None,None,growth_sha256='0'*64,model_sha256='1'*64)

def test_rejected_draft_no_fit(tmp_path,report,monkeypatch):
    root=tmp_path/'repo';root.mkdir();directory=tmp_path/'private';directory.mkdir();base=pop()
    d,_=L.M.freeze(base,evaluation_pins={'nested':'a'*64,'trajectory':'b'*64},accuracy={},source_pins={'x':'c'*64});raw=L.M.encode(d);mh=L.sha256(raw).hexdigest();(directory/f'ThreadROM_E3_frozen_response_candidate_{mh}.json').write_bytes(raw)
    r=copy.deepcopy(report);r.update(baseline_model_sha256=mh,baseline_replay_verified=True);raw=L.M.encode(r);gh=L.sha256(raw).hexdigest();(directory/f'ThreadROM_E3_response_growth_{gh}.json').write_bytes(raw)
    decision,digest,replay=L.review(root,directory,growth_sha256=gh,model_sha256=mh,owner_authorizes_private_receipt=True)
    assert not replay and decision['disposition']=='RETAIN_BASELINE' and L.review(root,directory,growth_sha256=gh,model_sha256=mh,owner_authorizes_private_receipt=True)[2]
    def fail(*a,**k):raise AssertionError('fit called for rejected candidate')
    monkeypatch.setattr(L.G,'compare',fail);monkeypatch.setattr(L.M,'freeze',fail)
    result=L.freeze_private_draft(root,directory,base,(extra(base),),growth_sha256=gh,model_sha256=mh,source_pins={},owner_authorizes_private_fit=True,owner_confirms_exclusive_window=True)
    assert not result['candidate_written'] and not result['refit_performed'] and not list(directory.glob('*private_growth_draft*'))

def test_eligible_private_draft_is_not_serving_model(tmp_path,report,monkeypatch):
    import numpy as np
    root=tmp_path/'repo';root.mkdir();directory=tmp_path/'private';directory.mkdir();base=pop();addition=extra(base)
    source=root/'source.py';source.write_bytes(b'# synthetic fixture\n');pins={'source.py':L.sha256(source.read_bytes()).hexdigest()}
    d,_=L.M.freeze(base,evaluation_pins={'nested':'a'*64,'trajectory':'b'*64},accuracy={},source_pins=pins);raw=L.M.encode(d);mh=L.sha256(raw).hexdigest();(directory/f'ThreadROM_E3_frozen_response_candidate_{mh}.json').write_bytes(raw)
    # Deliberately controlled synthetic comparison, not a performance assertion:
    # simulate an eligible review to exercise artifact construction and quarantine.
    r=copy.deepcopy(report)
    for row in r['baseline_review']['predictions']:
        row['predictions']['guarded_shape_correction']=(np.array(row['truth'])*2).tolist()
    r['matched_summary']['baseline'].update(endpoint_median_nmae_percent=100.,path_median_nmae_percent=100.)
    r.update(baseline_model_sha256=mh,baseline_replay_verified=True);raw=L.M.encode(r);gh=L.sha256(raw).hexdigest();(directory/f'ThreadROM_E3_response_growth_{gh}.json').write_bytes(raw)
    assert L.assess(r)['disposition']=='ELIGIBLE_FOR_PRIVATE_DRAFT_ONLY'
    monkeypatch.setattr(L.G,'compare',lambda *_:r)
    result=L.freeze_private_draft(root,directory,base,(addition,),growth_sha256=gh,model_sha256=mh,source_pins=pins,owner_authorizes_private_fit=True,owner_confirms_exclusive_window=True)
    assert result['candidate_written'] and not result['serving_authorized']
    path=directory/f"ThreadROM_E3_private_growth_draft_{result['draft_sha256']}.json"
    with pytest.raises(ValueError,match='schema'):L.M.load(path,result['draft_sha256'])
    assert L.read_pinned(path,result['draft_sha256'])['quality_profile_available'] is False
