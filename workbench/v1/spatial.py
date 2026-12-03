"""Bounded, opt-in spatial evidence bundles. No raw solver access from the server."""
import hashlib,json,math,re
from pathlib import Path
REGIONS=('BOLT','NUT','HEAD_SIDE_MEMBER','NUT_SIDE_MEMBER')
QUANTITIES={'displacement_magnitude_mm':'mm','axial_displacement_mm':'mm','axial_stress_mpa':'MPa','von_mises_stress_mpa':'MPa','minimum_principal_stress_mpa':'MPa','maximum_principal_stress_mpa':'MPa',**{k+'_reported_total_strain':'1' for k in ('EXX','EYY','EZZ','EXY','EYZ','EZX')}}
SCHEMA='threadrom.workbench.sampled_nodal_field.v1'
MAX_NODES=6000
MAX_BYTES=24*1024*1024

def need(ok,msg):
    if not ok: raise ValueError(msg)

def numeric(v):return type(v) in (float,int) and math.isfinite(v)
def digest(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None

def validate(bundle,assessment):
    ex=assessment['exact_fem'];pin=ex['source_pin']
    need(ex['status']=='EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY' and pin is not None,'No exact historical evidence')
    need(bundle['schema']==SCHEMA and bundle['case_hash']==assessment['case_hash'] and bundle['source_pin']==pin,'Field identity mismatch')
    need(bundle['snapshot_sha256']==assessment['snapshot_sha256'] and bundle['catalog_sha256']==assessment['catalog_sha256'],'Field snapshot mismatch')
    need(bundle['checkpoint']==list(ex['checkpoints'][-1]) and bundle['checkpoint_index']==20,'Field checkpoint mismatch')
    need(bundle['sampling']=='sorted_node_id_uniform_plus_field_extrema' and bundle['production_use_authorized'] is False and bundle['formal_numerical_qualification'] is False,'Field scope mismatch')
    need(set(bundle['regions'])==set(REGIONS) and bundle['quantities']==QUANTITIES,'Field definitions mismatch')
    refs={(r['key']['region'],r['key']['quantity'],r['key']['statistic']):r['value'][-1] for r in ex['responses']}
    seen=set()
    for name,r in bundle['regions'].items():
        n=r['node_count'];ids=r['node_ids'];xyz=r['coordinates_mm'];fields=r['fields'];m=len(ids)
        need(type(n) is int and 0<m<=min(n,MAX_NODES) and len(xyz)==m,'Invalid sample population')
        need(all(type(i) is int and i>0 for i in ids) and len(set(ids))==m and not seen.intersection(ids),'Invalid or duplicate node IDs');seen.update(ids)
        need(all(type(p) is list and len(p)==3 and all(numeric(v) for v in p) for p in xyz),'Invalid nodal coordinates')
        need(set(fields)==set(QUANTITIES) and set(r['full_extrema'])==set(QUANTITIES),'Missing nodal fields')
        for q,vals in fields.items():
            need(len(vals)==m and all(numeric(v) for v in vals),'Invalid nodal values')
            lo,hi=r['full_extrema'][q];need(numeric(lo) and numeric(hi) and lo<=hi,'Invalid field range')
            # Extrema are deliberately retained in sample, and must agree with the
            # pinned original history, allowing only floating-point roundoff.
            close=lambda a,b:math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-12)
            need(close(min(vals),lo) and close(max(vals),hi) and close(lo,refs[(name,q,'min')]) and close(hi,refs[(name,q,'max')]),'Field extrema differ from pinned history')
    return bundle

def load_bundle(path,expected,P,provider):
    need(digest(expected),'Explicit field SHA256 required');p=Path(path).absolute()
    need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked field bundle rejected')
    with p.open('rb') as f:raw=f.read(MAX_BYTES+1)
    need(len(raw)<=MAX_BYTES and hashlib.sha256(raw).hexdigest()==expected,'Field bundle size or SHA mismatch')
    b=P.decode(raw);cases=dict(provider.cases());h=b['case_hash'];need(h in cases,'Field case not in frozen snapshot')
    a=provider.query(P.parse_case(cases[h]),trajectory=True,owner_authorizes_exact_evidence=True)
    return validate(b,a)
