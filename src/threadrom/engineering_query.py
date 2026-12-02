"""Versioned local query contract. Explicit offline or connected provider; no solver.
No request may authorize itself or silently fall back to another provider.
"""
from dataclasses import asdict
import json
from threadrom import engineering_portable as P

SCHEMA='threadrom.engineering.query.v1'
H=P.H

def parse_request(doc):
    P.shape(doc,'schema mode case trajectory exploratory responses')
    H.require(doc['schema']==SCHEMA and doc['mode'] in ('offline','connected'),'Invalid query schema or provider')
    H.require(type(doc['trajectory']) is bool and type(doc['exploratory']) is bool,'Invalid query flags')
    case=P.parse_case(doc['case']);rows=doc['responses'];requests={}
    if rows is None:requests={k:None for k in P.KEYS}
    else:
        H.require(type(rows) is list and 0<len(rows)<=len(P.KEYS),'Invalid response list')
        for row in rows:
            P.shape(row,'key tolerance');d=P.shape(row['key'],'region quantity statistic');P.strings(d,'region quantity statistic');k=H.ResponseKey(**d)
            H.require(k in P.KEYS and k not in requests,'Unknown or duplicate response')
            v=row['tolerance']
            if v is not None:
                P.shape(v,'unit minimum_groups endpoint_max_absolute_error interior_max_absolute_error')
                H.require(v['unit']==H.UNITS[k.quantity] and type(v['minimum_groups']) is int and v['minimum_groups']>=2,'Invalid tolerance unit or group count')
                H.require(H.numeric(v['endpoint_max_absolute_error']) and v['endpoint_max_absolute_error']>=0,'Invalid endpoint tolerance')
                H.require(v['interior_max_absolute_error'] is None or H.numeric(v['interior_max_absolute_error']) and v['interior_max_absolute_error']>=0,'Invalid interior tolerance')
            requests[k]=v
    if doc['mode']=='offline':H.require(not doc['exploratory'] and all(v is None for v in requests.values()),'Offline requests cannot specify ROM tolerances or exploratory mode')
    return case,requests

def dispatch(doc,*,portable=None,screened=None,owner_authorizes_exact_evidence=False,owner_authorizes_research_query=False):
    H.require(type(owner_authorizes_exact_evidence) is bool and type(owner_authorizes_research_query) is bool,'Invalid owner authorization')
    case,requests=parse_request(doc);mode=doc['mode'];trajectory=doc['trajectory']
    if mode=='offline':
        H.require(isinstance(portable,P.PortableSession),'Offline snapshot session required')
        result=portable.query(case,keys=tuple(sorted(requests)),trajectory=trajectory,owner_authorizes_exact_evidence=owner_authorizes_exact_evidence)
        source='PRIVATE_HISTORICAL_SNAPSHOT_NO_LIVE_CLEARANCE'
    else:
        from threadrom.engineering_screened_assessment import ScreenedAssessmentSession,ErrorTolerance
        H.require(isinstance(screened,ScreenedAssessmentSession),'Connected governed session required')
        converted={k:None if v is None else ErrorTolerance(**v) for k,v in requests.items()}
        result=screened.query(case,requests=converted,trajectory=trajectory,exploratory=doc['exploratory'],owner_authorizes_research_query=owner_authorizes_research_query)
        source='CONNECTED_GOVERNED_RESEARCH_ONLY'
    out={'schema':'threadrom.engineering.query_result.v1','mode':mode,'provider_scope':source,'case_hash':P.case_sha256(case),'trajectory':trajectory,'assessment':result,'production_use_authorized':False,'formal_numerical_qualification':False,'solver_launch_authorized':False,'promotion_authorized':False}
    H.require(result['case_hash']==out['case_hash'],'Provider identity mismatch');json.dumps(out,allow_nan=False);return out

def request(case,*,mode,trajectory=False,exploratory=False,responses=None):
    """Convenience constructor; use canonical JSON for clients in other languages."""
    return {'schema':SCHEMA,'mode':mode,'case':P.canonical_case_payload(case),'trajectory':trajectory,'exploratory':exploratory,'responses':responses}
