"""Private multi-response sensitivity study on already accepted owner histories.
No solver, extraction, formal admission, candidate promotion or active-pointer writes.
"""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import json
import numpy as np
from threadrom import engineering_response_population as P
from threadrom import engineering_response_trajectory as T
from threadrom import engineering_response_canonical as C
from threadrom.engineering_owner_handoff import route_with_owner_catalog, load_owner_catalog
from threadrom.engineering_owner_evidence import select_owner_pin
from threadrom.engineering_observation_registry import _database_path, _check_path
from threadrom.engineering_observations import digest

H=T.H; L=T.L; S=T.S
STRICT=('OBSERVED_INPUT','PAIRWISE_INTERPOLATION')


def bind_history(case, record, pin, path):
    """Numerical join; caller must have verified the exact owner record and route."""
    h=C.case_sha256(case)
    H.require(record['case_hash']==pin.case_hash==h and record['accepted_run_id']==pin.run_id and record['certificate']['sha256']==pin.certificate_sha256,'Owner/history identity mismatch')
    H.require(all(record['artifact_sha256'][k]==getattr(pin,k+'_sha256') for k in ('input_deck','frd','sta')),'Owner/history artifact mismatch')
    H.require(record['training_authorized'] is False and record['formal_numerical_qualification'] is False,'Owner authority mismatch')
    x=C._project(case);H.require(x is not None and set(x)==set(L.FIELDS),'Unrepresentable case')
    r=P.ResponseCase(h,L.features(x)[3],MappingProxyType(x),H.load_nodal_history(path,pin))
    T.history(r)
    return r


def intake(session,case,*,registry_directory,catalog_sha256,history_path,history_pin,owner_authorizes_exploratory_fit=False,owner_accepts_unqualified_numerics_and_incomplete_equivalence=False):
    H.require(owner_authorizes_exploratory_fit is True and owner_accepts_unqualified_numerics_and_incomplete_equivalence is True,'Explicit physics-only exploratory consent required')
    session._check_pins()
    root=session.root;directory=Path(registry_directory).absolute()
    pins=load_owner_catalog(root=root,registry_directory=directory,expected_catalog_sha256=catalog_sha256,owner_authorizes_research_query=True)
    h=C.case_sha256(case);pin=select_owner_pin(pins,h);H.require(pin is not None,'Missing owner evidence pin')
    decision=route_with_owner_catalog(repo_root=root,case=case,expected_atlas_sha256=session.atlas_sha256,expected_policy_sha256=session.policy_sha256,expected_successor_sha256=session.successor_sha256,expected_catalog_sha256=catalog_sha256,owner_evidence_directory=directory,owner_authorizes_research_query=True)
    H.require(decision.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED' and decision.owner_evidence.evidence_sha256==pin.sha256 and not decision.training_authorized,'Owner evidence route veto')
    # Conservative canonical checks; no required local proximity for training,
    # but no new category or omitted-field aliasing in this compact experiment.
    x=C._project(case);H.require(x is not None and C.evaluate_rom_case_applicability(engineering_inputs=x,supported_domain=session.domain).passed,'Outside physical scope')
    cohort=[(k,a) for k,a in session._anchors if L.features(a)[2]==L.features(x)[2]]
    H.require(bool(cohort) and all(k in session._bindings and C.case_sha256(C._anchor_case(case,a))==k for k,a in cohort),'Unbound or incompatible category')
    ep=_database_path(root,directory).parent/('owner_research_evidence_'+h+'.json');_check_path(ep,directory=False)
    with ep.open('rb') as f:raw=f.read(100001)
    H.require(len(raw)<=100000 and digest(raw)==pin.sha256,'Owner evidence drift')
    record=json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)
    row=bind_history(case,record,history_pin,history_path)
    H.require(digest(ep.read_bytes())==pin.sha256,'Owner evidence changed during join');session._check_pins()
    return row,{'case_hash':h,'owner_catalog_sha256':catalog_sha256,'owner_evidence_sha256':pin.sha256,'history_pin':vars(history_pin),'completion_sha256':record['completion']['sha256'],'raw_artifacts_reverified':False}


@dataclass(frozen=True)
class HistoricalEvaluation:
    catalog_sha256:str
    cases:tuple
    additions:tuple
    @property
    def groups(self):return tuple(sorted({r.group for r in self.cases}))
    def folds(self):
        for g in sorted({r.group for r in self.cases}):
            yield g,tuple(r for r in (*self.cases,*self.additions) if r.group!=g),tuple(r for r in self.cases if r.group==g)


def compare(base,additions):
    """Same historical evaluation rows, additions only in training, group exclusion."""
    additions=tuple(sorted(additions,key=lambda r:r.case_hash));old=tuple(sorted(base.cases,key=lambda r:r.case_hash));allrows=old+additions
    H.require(bool(additions) and len({r.case_hash for r in allrows})==len(allrows),'Duplicate case identity')
    H.require(all(H.digest(r.case_hash) and r.group==L.features(r.inputs)[3] and set(r.inputs)==set(L.FIELDS) for r in allrows),'Feature/group identity drift')
    ids=[tuple(r.inputs[k] for k in L.FIELDS) for r in allrows];H.require(len(set(ids))==len(ids),'Duplicate compact inputs')
    for r in allrows:T.history(r)
    reports=[]
    for a in ((),additions):
        ev=HistoricalEvaluation(base.catalog_sha256,old,a);report,_=T.evaluate(ev);reports.append(report)
    before,after=reports
    b={r['case_hash']:r for r in before['predictions']};c={r['case_hash']:r for r in after['predictions']};common=sorted(set(b)&set(c));H.require(bool(common),'No matched supported evaluation')
    H.require(all(b[k]['truth']==c[k]['truth'] and b[k]['group']==c[k]['group'] for k in common),'Paired evaluation truth drift')
    y=np.array([b[k]['truth'] for k in common]);groups=[b[k]['group'] for k in common];weights=S.weights(groups)
    method='guarded_shape_correction';per=[];summary={}
    for label,table in (('baseline',b),('challenger',c)):
        p=np.array([table[k]['predictions'][method] for k in common]);end=np.average(np.abs(p[:,-1]-y[:,-1]),axis=0,weights=weights);path=np.average(np.mean(np.abs(p[:,:-1]-y[:,:-1]),axis=1),axis=0,weights=weights)
        de=np.average(np.abs(y[:,-1]),axis=0,weights=weights);dp=np.average(np.mean(np.abs(y[:,:-1]),axis=1),axis=0,weights=weights)
        en=[float(100*v/d) if d>0 else None for v,d in zip(end,de)];pn=[float(100*v/d) if d>0 else None for v,d in zip(path,dp)]
        summary[label]={'endpoint_median_nmae_percent':float(np.median([v for v in en if v is not None])) if any(v is not None for v in en) else None,'path_median_nmae_percent':float(np.median([v for v in pn if v is not None])) if any(v is not None for v in pn) else None,'endpoint_zero_scale_nonzero_error_count':sum(bool(d==0 and v>0) for d,v in zip(de,end)),'path_zero_scale_nonzero_error_count':sum(bool(d==0 and v>0) for d,v in zip(dp,path))}
        per.append({'method':label,'metrics':[dict(region=k.region,quantity=k.quantity,statistic=k.statistic,unit=H.UNITS[k.quantity],endpoint_mae=float(e),path_mae=float(v),endpoint_nmae_percent=n,path_nmae_percent=m) for k,e,v,n,m in zip(T.N.KEYS,end,path,en,pn)]})
    return dict(schema='threadrom.e3.response_growth_review.v1',catalog_sha256=base.catalog_sha256,baseline_rows=len(old),challenger_rows=len(allrows),baseline_groups=len(base.groups),challenger_groups=len({r.group for r in allrows}),added_cases=[r.case_hash for r in additions],evaluation_cases=[r.case_hash for r in old],matched_cases=common,matched_groups=len(set(groups)),lost_cases=sorted(set(b)-set(c)),gained_cases=sorted(set(c)-set(b)),baseline_local_covered=len(b),challenger_local_covered=len(c),baseline_strict_covered=before['strict_covered'],challenger_strict_covered=after['strict_covered'],matched_summary=summary,per_response=per,folds=[dict(group=g,evaluation=[r.case_hash for r in ev],baseline_training=[r.case_hash for r in old if r.group!=g],challenger_training=[r.case_hash for r in tr]) for g,tr,ev in HistoricalEvaluation(base.catalog_sha256,old,additions).folds()],baseline_review=before,challenger_review=after,formal_training_authorized=False,dataset_admission_authorized=False,production_use_authorized=False,promotion_authorized=False,independent_evaluation=False,solver_launch=False,active_pointer_changed=False)
