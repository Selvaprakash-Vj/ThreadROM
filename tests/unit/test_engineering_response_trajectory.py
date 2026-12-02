from dataclasses import replace
from types import SimpleNamespace
import numpy as np
import pytest
from threadrom import engineering_response_trajectory as T
from threadrom import engineering_response_screening as S
from threadrom import engineering_response_selection as N
from test_engineering_response_screening import population

class History:
    def __init__(self,original,power=2):
        self.original=original;self.power=power;self.checkpoints=tuple((i+1,1,t) for i,t in enumerate(T.GRID))
    def query(self,k):return SimpleNamespace(values=tuple(self.original.query(k).values[-1]*T.GRID**self.power))
def pop():
    p=population();return replace(p,cases=tuple(replace(r,history=History(r.history)) for r in p.cases))
def test_history_review():
    r,e=T.evaluate(pop());assert r['local_covered']==6 and r['response_count']==192
    assert r['method_summary']['guarded_shape_correction']['median_group_balanced_path_nmae_percent']<1e-8
    assert r['method_summary']['linear_endpoint']['median_group_balanced_path_nmae_percent']>0
    assert r['evaluated_interior_checkpoints']==19 and not r['production_use_authorized']
    assert T.benchmark(e,2)['queries']==2

def test_endpoint_and_order():
    _,tr,ev=next(pop().folds());m=T.TrajectoryModel(tr);x=dict(ev[0].inputs);_,_,p,_=m.query(x)
    assert np.array_equal(p['guarded_shape_correction'][-1],m.endpoint.query(x)[2])
    assert all(S.violations(N.KEYS,row)=={'unordered_statistic_sets':0,'negative_nonnegative_statistics':0} for a in p.values() for row in a)
def test_heldout_history_not_read():
    g,tr,ev=next(pop().folds());m=T.TrajectoryModel(tr)
    class Bomb:
        def query(self,k):raise AssertionError('held-out truth')
    r=replace(ev[0],history=Bomb());assert g not in m.endpoint.base.groups and m.query(dict(r.inputs))[2] is not None

def test_grid_drift():
    r=pop().cases[0];r.history.checkpoints=((1,1,.04),*r.history.checkpoints[1:]);
    with pytest.raises(ValueError,match='grid'):T.history(r)
def test_unknown_category():
    _,tr,ev=next(pop().folds());m=T.TrajectoryModel(tr);assert m.query(dict(ev[0].inputs,thread_designation='M12x1.75'))[2] is None

def test_family_fallback():
    _,tr,ev=next(pop().folds());m=T.TrajectoryModel(tr);x=dict(ev[0].inputs);cat=T.L.features(x)[2];a=m.templates[cat].copy();ix=list(N.INDICES[('BOLT','von_mises_stress_mpa')]);a[:,ix]*=100;a[-1,ix]*=2;m.templates[cat]=a
    _,_,p,n=m.query(x);assert n>=1 and np.array_equal(p['guarded_shape_correction'][:,ix],p['linear_endpoint'][:,ix])

def test_report_serializes():
    import json
    r,_=T.evaluate(pop());assert json.loads(json.dumps(r,allow_nan=False))['response_count']==192
