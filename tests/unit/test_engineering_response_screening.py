from types import SimpleNamespace, MappingProxyType
import numpy as np
import pytest
from threadrom import engineering_response_screening as S, engineering_learning as L, engineering_response_history_v1_1 as H, engineering_response_population as P

class History:
    def __init__(self,x,offset=0.):self.x=x;self.offset=offset
    def query(self,k):
        stat={'min':1.,'mean':2.,'p95':3.,'max':4.}[k.statistic]
        return SimpleNamespace(values=(float(S.scales(self.x,[k])[0])*stat+self.offset,))
def case(i,*,load=None,thread='M10x1.5',offset=0.):
    x=dict(zip(L.CATS,[thread,'steel','steel','member','member']))
    x.update(dict(zip(L.NUMS,[10+i*.1,10,30,11,.15,.15,.15,.15,load or 18000+100*i,0])))
    return P.ResponseCase(f'{i+1:064x}',L.features(x)[3],MappingProxyType(x),History(x,offset))
def population():return P.ResponsePopulation('a'*64,tuple(case(i) for i in range(6)))
def test_full_screen():
    p=population();r,example=S.review(p);assert r['response_count']==192 and len(r['per_response'])==192
    assert r['local_covered']==6 and r['strict_geometric_support_count']<=6 and r['rows']==6
    assert r['method_summary']['scaled_ridge']['median_group_balanced_nmae_percent_across_responses']<1e-10
    assert not r['production_use_authorized'];assert S.benchmark(example,3)['queries']==3

def test_unseen_category_abstains():
    m=S.FoldModel(population().cases,S.KEYS);_,local,p=m.query(dict(case(9,thread='M12x1.75').inputs));assert p is None and local['reason']=='UNOBSERVED_CATEGORY_COMBINATION'
def test_distant_case_abstains():
    m=S.FoldModel(population().cases,S.KEYS);_,local,p=m.query(dict(case(8,load=50000).inputs));assert p is None

def test_positive_scaling():
    x=dict(case(0).inputs);k=S.KEYS;assert np.allclose(S.scales(dict(x,target_preload_n=2*x['target_preload_n']),k),2*S.scales(x,k))
def test_scale_invalid():
    with pytest.raises(ValueError):S.scales(dict(case(0).inputs,thread_designation='M1x2'),S.KEYS)
def test_group_weights():assert np.allclose(S.weights(['a','a','b']),[.5,.5,1.])
def test_zero_truth():assert S.metrics(np.array([0.,0.]),np.array([1.,2.]),['a','b'])['group_balanced_nmae_percent'] is None

def test_unordered_diagnostic():
    ks=[H.ResponseKey('BOLT','von_mises_stress_mpa',s) for s in H.STATISTICS];r=S.violations(ks,[-1.,5.,3.,4.]);assert r=={'unordered_statistic_sets':1,'negative_nonnegative_statistics':1}
def test_group_exclusion():
    p=population();g,tr,ev=next(p.folds());m=S.FoldModel(tr,S.KEYS);assert g not in m.groups
    x=dict(ev[0].inputs);_,_,a=m.query(x);_,_,b=m.query(x);assert all(np.array_equal(a[k],b[k]) for k in S.METHODS)
def test_bad_keys():
    with pytest.raises(ValueError):S.review(population(),[S.KEYS[0]]*2)
