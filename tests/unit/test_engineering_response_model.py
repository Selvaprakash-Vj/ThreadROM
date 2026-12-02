import json
from hashlib import sha256
import numpy as np
import pytest
from threadrom import engineering_response_model as M
from test_engineering_response_trajectory import pop

def build(tmp_path,modify=None):
    p=pop();d,original=M.freeze(p,evaluation_pins={'nested':'b'*64,'trajectory':'c'*64},accuracy={},source_pins={'test':'d'*64})
    if modify:modify(d)
    raw=M.encode(d);path=tmp_path/'model.json';path.write_bytes(raw);return p,original,path,sha256(raw).hexdigest()

def test_reload_parity(tmp_path,monkeypatch):
    p,orig,path,h=build(tmp_path)
    def fail(*a,**kw):raise AssertionError('fit called on load')
    monkeypatch.setattr(M.T.TrajectoryModel,'__init__',fail);monkeypatch.setattr(M.N.SelectedModel,'__init__',fail);monkeypatch.setattr(M.S.FoldModel,'__init__',fail)
    m=M.load(path,h)
    for r in p.cases:
        x=dict(r.inputs);a=m.query(x);b=m.query(x,trajectory=True)
        assert a['status']=='RESEARCH_PREDICTION' and not a['production_use_authorized']
        assert np.array_equal(a['prediction'],orig.endpoint.query(x)[2]);assert np.array_equal(b['prediction'],orig.query(x)[2]['guarded_shape_correction']);assert np.array_equal(a['prediction'],b['prediction'][-1])

def test_abstention_and_optin(tmp_path):
    p,_,path,h=build(tmp_path);m=M.load(path,h);x=dict(p.cases[0].inputs);x['target_preload_n']*=.99
    assert m.query(x)['status']=='ABSTAIN';assert m.query(x,exploratory=True)['status']=='RESEARCH_PREDICTION'
    x['thread_designation']='M12x1.75';assert m.query(x,exploratory=True)['prediction'] is None
    x['bolt_length_mm']=30
    with pytest.raises(ValueError,match='schema'):m.query(x)

def test_hash(tmp_path):
    _,_,path,h=build(tmp_path);path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='digest'):M.load(path,h)
@pytest.mark.parametrize('mut',[lambda d:d.update(production_use_authorized=True),lambda d:d.update(coef=[[1]]),lambda d:d.update(selection=['bad']*48),lambda d:d.update(templates=[]),lambda d:d['anchors'][0].update(group='a'*64),lambda d:d.update(path_grid=[1])])
def test_invalid_artifact(tmp_path,mut):
    _,_,path,h=build(tmp_path,mut)
    with pytest.raises(ValueError):M.load(path,h)
