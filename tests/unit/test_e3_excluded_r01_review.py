from types import SimpleNamespace
import pytest
from threadrom import engineering_response_history as H
from threadrom import engineering_response_trajectory as T
from threadrom import engineering_response_model as M
from threadrom_e3_review_excluded_r01 import compare

class History:
    keys=tuple(sorted(H.ResponseKey(r,q,s) for r in H.REGIONS for q in H.UNITS for s in H.STATISTICS))
    checkpoints=tuple((i+1,1,float(t)) for i,t in enumerate(T.GRID))
    def query(self,k):
        assert k in self.keys
        return SimpleNamespace(values=tuple(float(i) for i in range(1,21)))

def fixture():
    h=History();keys=[list(k) for k in M.KEYS];path=[[float(i)+1]*192 for i in range(1,21)]
    return h,keys,path[-1].copy(),path

def test_exact_errors_and_units():
    rows=compare(*fixture());assert len(rows)==12
    assert {r['unit'] for r in rows}=={'MPa','mm','1'}
    assert all(r['absolute_final_error']==1 and r['interior_path_mae']==1 for r in rows)

@pytest.mark.parametrize('bad',['keys','endpoint','grid','nonfinite','shape'])
def test_fail_closed(bad):
    h,k,e,p=fixture()
    if bad=='keys':k[0][0]='MISSING'
    elif bad=='endpoint':e[0]+=1
    elif bad=='grid':h.checkpoints=((1,1,.04),*h.checkpoints[1:])
    elif bad=='nonfinite':p[1][0]=float('nan')
    elif bad=='shape':p.pop()
    with pytest.raises(RuntimeError):compare(h,k,e,p)
