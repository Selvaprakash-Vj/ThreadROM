"""Private frozen multi-response candidate. Compact inputs only, not a canonical gateway.
No pickle, raw FEM dependency, fitting on load, deployment or training authority.
"""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_response_screening as S
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_trajectory as T
from threadrom import engineering_learning as L

SCHEMA='threadrom.e3.frozen_response_candidate.v1'
FLAGS=('formal_training_authorized','production_use_authorized','promotion_authorized','independent_evaluation')
LIMIT=8*1024*1024
KEYS=[[k.region,k.quantity,k.statistic,H.UNITS[k.quantity]] for k in N.KEYS]

def encode(d):
    return (json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def array(v,shape):
    a=np.asarray(v)
    H.require(a.dtype.kind in 'fiu' and a.shape==shape,'Invalid numeric array shape/type')
    a=np.array(a,dtype=float);H.require(np.isfinite(a).all(),'Nonfinite model array');a.setflags(write=False);return a

def freeze(pop, *, evaluation_pins, accuracy, source_pins):
    m=T.TrajectoryModel(pop.cases);b=m.endpoint.base
    return {'schema':SCHEMA,'catalog_sha256':pop.catalog_sha256,'evaluation_pins':dict(evaluation_pins),'source_pins':dict(source_pins),'numpy_version':np.__version__,'accuracy':accuracy,
            'key_order':KEYS,'path_grid':T.GRID.tolist(),'input_fields':list(L.FIELDS),'anchors':[{'case_hash':r.case_hash,'group':r.group,'inputs':dict(r.inputs)} for r in b.train],
            'final_targets':b.y.tolist(),'center':b.center.tolist(),'active':b.active.tolist(),'std':b.std.tolist(),'coef':b.coef.tolist(),
            'selection':[m.endpoint.selection[f] for f in N.FAMILIES],'templates':[{'category':list(c),'values':v.tolist()} for c,v in sorted(m.templates.items())],
            **{f:False for f in FLAGS}},m

class FrozenModel:
    def __init__(self,d,digest):
        H.require(d['schema']==SCHEMA and all(d[k] is False for k in FLAGS),'Invalid model authority/schema')
        H.require(d['key_order']==KEYS and d['input_fields']==list(L.FIELDS) and d['path_grid']==T.GRID.tolist(),'Model contract drift')
        H.require(H.digest(d['catalog_sha256']) and set(d['evaluation_pins'])=={'nested','trajectory'} and all(H.digest(v) for v in d['evaluation_pins'].values()),'Invalid evidence pins')
        H.require(isinstance(d['source_pins'],dict) and bool(d['source_pins']) and isinstance(d['accuracy'],dict),'Missing provenance')
        H.require(d['numpy_version']==np.__version__,'NumPy runtime version drift')
        a=d['anchors'];n=len(a);H.require(3<=n<=1000 and all(H.digest(r['case_hash']) and H.digest(r['group']) and set(r['inputs'])==set(L.FIELDS) for r in a),'Invalid anchors')
        ids=[r['case_hash'] for r in a];H.require(ids==sorted(set(ids)),'Anchor identity drift')
        b=S.FoldModel.__new__(S.FoldModel);b.keys=N.KEYS;b.train=tuple(SimpleNamespace(case_hash=r['case_hash']) for r in a)
        b.inputs=[dict(r['inputs']) for r in a];b.groups=[r['group'] for r in a];f=[L.features(x) for x in b.inputs]
        H.require(all(v[3]==g for v,g in zip(f,b.groups)) and len(set(b.groups))>=3,'Anchor group drift')
        b.categories=[v[2] for v in f];b.vocab=tuple(tuple(sorted({c[i] for c in b.categories})) for i in range(len(L.CATS)))
        zlen=len(f[0][1]);b.center=array(d['center'],(zlen,));H.require(len(d['active'])==zlen and all(type(v) is bool for v in d['active']),'Invalid active mask');b.active=np.array(d['active'],dtype=bool)
        b.std=array(d['std'],(int(b.active.sum()),));H.require(np.all(b.std>1e-12),'Invalid feature std')
        cols=1+int(b.active.sum())+sum(len(v)-1 for v in b.vocab);b.coef=array(d['coef'],(cols,len(N.KEYS)))
        b.y=array(d['final_targets'],(n,len(N.KEYS)));b.s=np.array([S.scales(x,N.KEYS) for x in b.inputs]);b.ys=b.y/b.s
        H.require(all(N.valid(f,row[list(N.INDICES[f])]) for row in b.y for f in N.FAMILIES),'Invalid anchor statistics')
        sel=d['selection'];H.require(len(sel)==len(N.FAMILIES) and all(v in S.METHODS for v in sel),'Invalid family selection')
        endpoint=N.SelectedModel.__new__(N.SelectedModel);endpoint.base=b;endpoint.selection=dict(zip(N.FAMILIES,sel))
        m=T.TrajectoryModel.__new__(T.TrajectoryModel);m.endpoint=endpoint;m.templates={}
        for r in d['templates']:
            cat=tuple(r['category']);H.require(cat in b.categories and cat not in m.templates,'Template category drift')
            v=array(r['values'],(20,len(N.KEYS)));H.require(all(N.valid(f,row[list(N.INDICES[f])]) for row in v for f in N.FAMILIES),'Invalid template statistics');m.templates[cat]=v
        H.require(set(m.templates)==set(b.categories),'Missing template')
        self._model=m;self.sha256=digest;self.catalog_sha256=d['catalog_sha256'];self.accuracy=d['accuracy'];self.evaluation_pins=d['evaluation_pins']
    def query(self,x,*,exploratory=False,trajectory=False):
        H.require(type(exploratory) is bool and type(trajectory) is bool and type(x) is dict and set(x)==set(L.FIELDS),'Exact compact input schema required')
        b=self._model.endpoint.base;strict=L.support(x,b.inputs);local=L.local_geometry_support(x,b.inputs,L.PRIMARY)
        out={'source_kind':'FROZEN_COMPACT_RESEARCH_PREDICTION','model_sha256':self.sha256,'strict_compact_support':strict,'local_support':local,'compact_features_exclude_bolt_length':True,'canonical_case_checked':False,'production_use_authorized':False,'formal_numerical_qualification':False,'formal_training_authorized':False,'prediction':None}
        if 'reason' in local or (not exploratory and strict not in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION')):
            out['status']='ABSTAIN';return out
        if trajectory:
            _,_,p,n=self._model.query(x);v=p['guarded_shape_correction'];out['trajectory_fallbacks']=n;out['path_grid']=T.GRID.tolist()
        else:
            _,_,v,_,n=self._model.endpoint.query(x);out['endpoint_fallbacks']=n
        out['status']='RESEARCH_PREDICTION';out['prediction']=v.tolist();return out

def load(path,expected_sha256):
    H.require(H.digest(expected_sha256),'Expected artifact digest required');p=Path(path).absolute()
    H.require(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)) and p.is_file(),'Unsafe artifact path')
    with p.open('rb') as f:raw=f.read(LIMIT+1)
    H.require(len(raw)<=LIMIT and sha256(raw).hexdigest()==expected_sha256,'Model artifact digest mismatch')
    return FrozenModel(json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant),expected_sha256)
