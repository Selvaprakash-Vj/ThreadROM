from dataclasses import replace
from copy import deepcopy
import pytest
from threadrom import engineering_response_quality as Q
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_trajectory as T
from test_engineering_response_trajectory import pop

@pytest.fixture(scope='module')
def data():
    p=pop();n,_=N.review(p);t,_=T.evaluate(p);return p,n,t

def test_grouped_profile(data):
    p,n,t=data;q=Q.QualityProfile(p,n,t)
    assert sum(q.counts(*s)[0] for s in q.strata())==n['local_covered']
    for c,s in q.strata():
        for k in N.KEYS:
            r=q.lookup(k,c,s);assert r.unit==Q.H.UNITS[k.quantity] and r.rows>=r.geometry_groups>0 and r.endpoint_max_absolute_error>=r.endpoint_mae-1e-10

def test_no_pooling(data):
    q=Q.QualityProfile(*data);c,s=q.strata()[0];k=N.KEYS[0]
    assert q.lookup(k,c,'OBSERVED_INPUT') is None
    assert q.screen(k,c,'OBSERVED_INPUT',minimum_groups=2,max_endpoint_absolute_error=1)=='INSUFFICIENT_MATCHED_HISTORICAL_EVIDENCE'
    assert q.lookup(k,('unknown',*c[1:]),s) is None

def test_tolerance(data):
    q=Q.QualityProfile(*data);c,s=max(q.strata(),key=lambda z:q.counts(*z)[1]);k=N.KEYS[0];r=q.lookup(k,c,s)
    assert q.screen(k,c,s,minimum_groups=r.geometry_groups+1,max_endpoint_absolute_error=1e9)=='INSUFFICIENT_MATCHED_HISTORICAL_EVIDENCE'
    assert q.screen(k,c,s,minimum_groups=2,max_endpoint_absolute_error=1e9)=='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED'
    if r.endpoint_max_absolute_error>0:assert q.screen(k,c,s,minimum_groups=2,max_endpoint_absolute_error=0)=='HISTORICAL_ERROR_TOLERANCE_EXCEEDED'
    with pytest.raises(ValueError):q.screen(k,c,s,minimum_groups=1,max_endpoint_absolute_error=1)
    with pytest.raises(ValueError):q.screen(k,c,s,minimum_groups=2,max_endpoint_absolute_error=float('nan'))

@pytest.mark.parametrize('which,mut',[(1,lambda d:d.update(production_use_authorized=True)),(1,lambda d:d['predictions'][0].update(group='bad')),(2,lambda d:d['predictions'][0]['truth'][0].__setitem__(0,999.)),(2,lambda d:d['predictions'][0]['predictions']['guarded_shape_correction'][-1].__setitem__(0,999.)),(1,lambda d:d['support_rows'][0].update(strict_support='OBSERVED_INPUT')),(2,lambda d:d['predictions'].append(d['predictions'][0]))])
def test_drift(data,which,mut):
    v=list(data);v[which]=deepcopy(v[which]);mut(v[which]);
    with pytest.raises(ValueError):Q.QualityProfile(*v)
