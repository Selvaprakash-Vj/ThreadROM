import numpy as np
import pytest
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_screening as S
from test_engineering_response_screening import population

F=('BOLT','von_mises_stress_mpa')
def test_guard():
    p={m:np.zeros(len(N.KEYS)) for m in S.METHODS};ix=list(N.INDICES[F]);p[N.DEFAULT][ix]=[1,2,3,4];p['scaled_ridge'][ix]=[-1,2,3,4]
    v,m=N.guarded(F,p,'scaled_ridge');assert m==N.DEFAULT and np.array_equal(v,[1,2,3,4]);assert p['scaled_ridge'][ix[0]]==-1
    p[N.DEFAULT][ix]=[4,2,3,1]
    with pytest.raises(ValueError):N.guarded(F,p,'scaled_ridge')

def test_order():
    assert N.valid(F,[0,3,2,4]);assert not N.valid(F,[0,5,2,4]);assert not N.valid(F,[-1,2,3,4]);assert N.valid(('BOLT','axial_stress_mpa'),[-4,-3,-2,-1])
    assert not N.valid(F,[0,1,np.nan,4])

def test_nested():
    p=population();r,e=N.review(p);assert r['local_covered']==6 and len(r['folds'])==6
    assert len(r['per_response'])==192 and sum(r['selection_counts'].values())==6*48
    assert r['method_summary']['nested_guarded']['constraint_diagnostics']=={'unordered_statistic_sets':0,'negative_nonnegative_statistics':0}
    assert all(f['outer_group'] not in f['training_groups'] for f in r['folds'])
    assert not r['production_use_authorized'] and N.benchmark(e,3)['queries']==3

def test_outer_label_not_seen():
    p=population();g,tr,ev=next(p.folds());a=N.SelectedModel(tr)
    assert g not in a.base.groups
    # Selection is independent of even a broken held-out history.
    from dataclasses import replace
    class Bomb:
        def query(self,k):raise AssertionError('held-out truth accessed')
    altered=replace(ev[0],history=Bomb());b=N.SelectedModel(tr)
    assert a.selection==b.selection
    assert np.array_equal(a.query(dict(altered.inputs))[2],b.query(dict(altered.inputs))[2])

def test_small_group_rejected():
    with pytest.raises(ValueError):N.choose(population().cases[:3])
