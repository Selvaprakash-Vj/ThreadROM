"""Read compact, pinned research histories. No solver or training authority.

The provider exposes exact recovered nodal statistics, never inferred fields.
A ResponseKey deliberately identifies region, physical quantity and statistic;
future providers can implement the same query interface without changing it.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Protocol
import json
import math
import re

REGIONS = ('BOLT', 'HEAD_SIDE_MEMBER', 'NUT', 'NUT_SIDE_MEMBER')
STATISTICS = ('min', 'mean', 'p95', 'max')
FIELDS = {
    'DISP': ('displacement_magnitude_mm', 'axial_displacement_mm'),
    'STRESS': ('axial_stress_mpa', 'von_mises_stress_mpa',
               'minimum_principal_stress_mpa', 'maximum_principal_stress_mpa'),
    'TOSTRAIN': tuple(f'{c}_reported_total_strain' for c in
                      ('EXX','EYY','EZZ','EXY','EYZ','EZX')),
}
UNITS = {q: {'DISP':'mm','STRESS':'MPa','TOSTRAIN':'1'}[f]
         for f, qs in FIELDS.items() for q in qs}
METHODS = {'DISP':'unweighted nodal displacement statistics',
           'STRESS':'unweighted extrapolated nodal stress statistics; not integration-point values',
           'TOSTRAIN':'unweighted reported total-strain component statistics; shear convention not resolved'}
EXTRACTION_METHOD = ('unweighted statistics of physical nodal values, grouped by explicit deck C3D4 set; '
                     'STRESS extrapolated nodal tensors; TOSTRAIN reported components, no shear conversion '
                     'or mechanical/plastic inference; no contact or integration-point fields')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(s):
    return isinstance(s, str) and re.fullmatch('[a-f0-9]{64}', s) is not None


def numeric(v):
    return type(v) in (float,int) and math.isfinite(v)


def obj(pairs):
    out = {}
    for k,v in pairs:
        require(k not in out, 'Duplicate JSON key')
        out[k]=v
    return out


def bad_constant(v):
    raise ValueError('Nonfinite JSON constant: '+v)


@dataclass(frozen=True, order=True)
class ResponseKey:
    region: str
    quantity: str
    statistic: str


@dataclass(frozen=True)
class ResponseSeries:
    key: ResponseKey
    unit: str
    method: str
    values: tuple[float, ...]
    source_kind: str = 'EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY'
    formal_numerical_qualification: bool = False
    production_use_authorized: bool = False
    training_authorized: bool = False


class HistoryProvider(Protocol):
    def query(self, key: ResponseKey) -> ResponseSeries: ...


@dataclass(frozen=True)
class HistoryPin:
    report_sha256: str
    case_hash: str
    run_id: str
    certificate_sha256: str
    extractor_sha256: str
    inventory_sha256: str
    input_deck_sha256: str
    frd_sha256: str
    sta_sha256: str


@dataclass(frozen=True)
class NodalHistory:
    pin: HistoryPin
    checkpoints: tuple[tuple[int,int,float], ...]
    _series: MappingProxyType

    @property
    def keys(self):
        return tuple(sorted(self._series))

    def query(self, key: ResponseKey) -> ResponseSeries:
        require(type(key) is ResponseKey and key in self._series, 'Unsupported response')
        return self._series[key]


def load_nodal_history(path: Path, pin: HistoryPin) -> NodalHistory:
    """Trust only explicitly pinned compact research reports; no raw artifact replay."""
    require(type(pin) is HistoryPin and all(digest(v) for k,v in vars(pin).items() if k!='run_id'), 'Invalid history pin')
    require(isinstance(pin.run_id,str) and re.fullmatch(r'trm_fem_[0-9a-f]{12}_cal_(?:[0-9]{2}|01_wsv21_rfobs1)',pin.run_id), 'Invalid run ID')
    p=Path(path).absolute()
    for part in (p,*p.parents):
        require(not part.is_symlink() and not getattr(part,'is_junction',lambda:False)(), 'Linked report path')
    require(p.is_file(), 'Missing report')
    with p.open('rb') as f: raw=f.read(4*1024*1024+1)
    require(len(raw)<=4*1024*1024 and sha256(raw).hexdigest()==pin.report_sha256, 'Report SHA or size mismatch')
    r=json.loads(raw,object_pairs_hook=obj,parse_constant=bad_constant)
    require(type(r) is dict and r.get('schema')=='threadrom.e3.nodal_response_history.v1','Unsupported history schema')
    require(all(r.get(k)==getattr(pin,k) for k in ('case_hash','run_id','certificate_sha256','extractor_sha256','inventory_sha256')),'Report identity mismatch')
    require(r.get('source_artifact_sha256')=={'input_deck':pin.input_deck_sha256,'frd':pin.frd_sha256,'sta':pin.sta_sha256},'Artifact identity mismatch')
    require(all(r.get(k) is False for k in ('formal_numerical_qualification','training_authorized','production_use_authorized')),'Unexpected research authority')
    require(r.get('method')==EXTRACTION_METHOD,'Unknown extraction methodology')
    sets=r.get('solid_sets');require(type(sets) is dict and set(sets)==set(REGIONS),'Invalid solid sets')
    for v in sets.values():
        require(type(v) is dict and set(v)=={'nodes','elements'} and all(type(n) is int and n>0 for n in v.values()),'Invalid solid counts')
    rows=r.get('history');require(type(rows) is list and 0<len(rows)<=10000,'Invalid history')
    data={}; checkpoints=[]; sequences=set()
    for row in rows:
        step,inc,t=(row.get(k) for k in ('step','increment','sta_total_time'))
        require(type(step) is int and step>0 and type(inc) is int and inc>0 and numeric(t) and t>0,'Invalid checkpoint')
        require(not checkpoints or ((step,inc)>checkpoints[-1][:2] and t>checkpoints[-1][2]),'Nonmonotonic checkpoint')
        checkpoints.append((step,inc,float(t)))
        fields=row.get('fields');require(type(fields) is dict and set(fields)==set(FIELDS),'Invalid field set')
        for f,qs in FIELDS.items():
            b=fields[f];seq=b.get('sequence');ft=b.get('time')
            require(type(seq) is int and seq>0 and seq not in sequences and numeric(ft) and abs(ft-t)<=5e-6,'Field sequence or time mismatch');sequences.add(seq)
            regions=b.get('sets');require(type(regions) is dict and set(regions)==set(REGIONS),'Invalid field regions')
            for region in REGIONS:
                qset=regions[region];require(type(qset) is dict and set(qset)==set(qs),'Invalid quantities')
                for q in qs:
                    stats=qset[q];require(type(stats) is dict and set(stats)==set(STATISTICS) and all(numeric(v) for v in stats.values()),'Invalid statistics')
                    lo,hi=stats['min'],stats['max']
                    tol=1e-12*max(1,abs(lo),abs(hi))
                    require(lo<=hi and all(lo-tol<=stats[k]<=hi+tol for k in ('mean','p95')),'Inconsistent statistics')
                    if q in ('von_mises_stress_mpa','displacement_magnitude_mm'):require(lo>=0,'Negative magnitude')
                    for stat in STATISTICS:
                        data.setdefault(ResponseKey(region,q,stat),[]).append(float(stats[stat]))
    series={k:ResponseSeries(k,UNITS[k.quantity],METHODS[next(f for f,qs in FIELDS.items() if k.quantity in qs)],tuple(v)) for k,v in data.items()}
    return NodalHistory(pin,tuple(checkpoints),MappingProxyType(series))
