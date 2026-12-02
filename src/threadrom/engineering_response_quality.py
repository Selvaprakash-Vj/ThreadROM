"""Retrospective response-quality evidence, stratified by category and support.
No prediction authority, interval, refit or automatic tolerance selection.
"""
from collections import defaultdict
from dataclasses import dataclass
from types import MappingProxyType
import numpy as np
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_screening as S
from threadrom import engineering_response_trajectory as T
from threadrom import engineering_learning as L

SCHEMAS=('threadrom.e3.nested_response_selection.v1','threadrom.e3.response_trajectory_review.v1')
SUPPORT=('OBSERVED_INPUT','PAIRWISE_INTERPOLATION','LOCAL_RANGE_EXTRAPOLATION','LOCAL_WITHIN_AXIS_RANGES_NOT_PROVEN_INTERPOLATION')
FLAGS=('formal_training_authorized','production_use_authorized','promotion_authorized','new_owner_case_used')

@dataclass(frozen=True)
class ResponseQuality:
    rows: int
    geometry_groups: int
    endpoint_mae: float
    endpoint_nmae_percent: float | None
    endpoint_max_absolute_error: float
    interior_path_mae: float
    interior_path_nmae_percent: float | None
    interior_path_max_absolute_error: float
    unit: str


def _index(rows, expected):
    out={r['case_hash']:r for r in rows}
    H.require(len(out)==len(rows) and set(out)==expected,'Evaluation identity mismatch')
    return out


def _matrix(value,shape):
    a=np.asarray(value)
    H.require(a.dtype.kind in 'fiu' and a.shape==shape and np.isfinite(a).all(),'Invalid evaluation matrix')
    return a.astype(float)


def _metrics(y,p,groups,unit):
    e=S.metrics(y[:,-1],p[:,-1],groups)
    y=y[:,:-1];p=p[:,:-1];err=np.abs(y-p);w=S.weights(groups)
    a=float(np.average(err.mean(axis=1),weights=w));d=float(np.average(np.abs(y).mean(axis=1),weights=w))
    return ResponseQuality(len(groups),len(set(groups)),e['group_balanced_mae'],e['group_balanced_nmae_percent'],e['max_absolute_error'],a,100*a/d if d>0 else None,float(err.max()),unit)

class QualityProfile:
    """Use only matching category AND support class; no implicit pooling fallback.
    Caller must verify report digests and renew population clearance before construction.
    """
    def __init__(self,pop,nested,trajectory):
        rows={r.case_hash:r for r in pop.cases};ids=set(rows)
        H.require(len(rows)==len(pop.cases)>0,'Duplicate population identities')
        for doc,schema in zip((nested,trajectory),SCHEMAS):
            H.require(doc['schema']==schema and doc['catalog_sha256']==pop.catalog_sha256 and doc['rows']==len(rows) and doc['geometry_groups']==len(pop.groups) and all(doc[f] is False for f in FLAGS),'Evaluation scope or authority mismatch')
        H.require(trajectory['grid']==T.GRID.tolist() and trajectory['evaluated_interior_checkpoints']==19 and trajectory['response_count']==len(N.KEYS),'Trajectory contract mismatch')
        ns=_index(nested['support_rows'],ids);ts=_index(trajectory['support_rows'],ids)
        covered={h for h,r in ns.items() if 'reason' not in r['local_support']}
        H.require(len(covered)==nested['local_covered']==trajectory['local_covered'],'Coverage drift')
        n=_index(nested['predictions'],covered);t=_index(trajectory['predictions'],covered)
        strata=defaultdict(list)
        for h in sorted(ids):
            r=rows[h];a=ns[h];b=ts[h];x=dict(r.inputs)
            group=L.features(x)[3];H.require(group==r.group==a['group']==b['group'],'Geometry group drift')
            train=[dict(k.inputs) for k in rows.values() if k.group!=group]
            local=L.local_geometry_support(x,train,L.PRIMARY);strict=L.support(x,train)
            H.require(a['local_support']==b['local_support']==local and a['strict_support']==b['strict_support']==strict,'Support replay drift')
            if h not in covered:continue
            cat=L.features(x)[2];label=local['support'];H.require(label in SUPPORT,'Unexpected support class')
            y=_matrix(t[h]['truth'],(20,len(N.KEYS)));p=_matrix(t[h]['predictions']['guarded_shape_correction'],y.shape)
            H.require(n[h]['group']==t[h]['group']==group and np.array_equal(y,T.history(r)),'Evaluation truth drift')
            H.require(np.array_equal(_matrix(n[h]['truth'],(len(N.KEYS),)),y[-1]) and np.array_equal(_matrix(n[h]['predictions']['nested_guarded'],(len(N.KEYS),)),p[-1]),'Endpoint comparison drift')
            H.require(all(N.valid(f,row[list(N.INDICES[f])]) for row in p for f in N.FAMILIES),'Inconsistent predicted family')
            strata[(cat,label)].append((group,y,p))
        self.catalog_sha256=pop.catalog_sha256
        self._records={};self._counts={}
        for stratum,items in strata.items():
            groups=[a[0] for a in items];y=np.array([a[1] for a in items]);p=np.array([a[2] for a in items]);self._counts[stratum]=(len(items),len(set(groups)))
            self._records[stratum]=MappingProxyType({k:_metrics(y[:,:,i],p[:,:,i],groups,H.UNITS[k.quantity]) for i,k in enumerate(N.KEYS)})
    def strata(self):return tuple(sorted(self._counts))
    def counts(self,category,support):return self._counts.get((tuple(category),support),(0,0))
    def lookup(self,key,category,support):
        H.require(key in N.KEYS and support in SUPPORT and len(category)==len(L.CATS),'Unknown quality query')
        return self._records.get((tuple(category),support),{}).get(key)
    def screen(self,key,category,support,*,minimum_groups,max_endpoint_absolute_error,max_path_absolute_error=None):
        """Caller-specified historical error screen, NOT a validated release gate.
        Max errors are observed sample maxima, not bounds on future errors.
        """
        H.require(type(minimum_groups) is int and minimum_groups>=2,'Explicit minimum group count >=2 required')
        H.require(H.numeric(max_endpoint_absolute_error) and max_endpoint_absolute_error>=0 and (max_path_absolute_error is None or H.numeric(max_path_absolute_error) and max_path_absolute_error>=0),'Invalid physical-unit tolerance')
        r=self.lookup(key,category,support)
        if r is None or r.geometry_groups<minimum_groups:return 'INSUFFICIENT_MATCHED_HISTORICAL_EVIDENCE'
        if r.endpoint_max_absolute_error>max_endpoint_absolute_error or (max_path_absolute_error is not None and r.interior_path_max_absolute_error>max_path_absolute_error):return 'HISTORICAL_ERROR_TOLERANCE_EXCEEDED'
        return 'HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED'
