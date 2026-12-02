"""Response-level historical error screening. No prediction intervals or design approval.
Raw ROM predictions remain internal to this interface until an explicit screen is met.
"""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
from threadrom import engineering_response_quality as Q
from threadrom import engineering_response_canonical as C
from threadrom import engineering_assessment as E
from threadrom import engineering_response_population as P

H=Q.H
KEYS=Q.N.KEYS
LIMIT=64*1024*1024

@dataclass(frozen=True)
class ErrorTolerance:
    unit: str
    minimum_groups: int
    endpoint_max_absolute_error: float
    interior_max_absolute_error: float | None = None

    def validate(self,key):
        H.require(self.unit==H.UNITS[key.quantity],'Tolerance unit mismatch')
        H.require(type(self.minimum_groups) is int and self.minimum_groups>=2,'Minimum groups must be >=2')
        H.require(H.numeric(self.endpoint_max_absolute_error) and self.endpoint_max_absolute_error>=0,'Invalid endpoint tolerance')
        H.require(self.interior_max_absolute_error is None or H.numeric(self.interior_max_absolute_error) and self.interior_max_absolute_error>=0,'Invalid interior tolerance')


def _document(raw,pin):
    H.require(type(raw) is bytes and len(raw)<=LIMIT and sha256(raw).hexdigest()==pin,'Evaluation report digest mismatch')
    return json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)


class ScreenedAssessmentSession:
    """Use a canonical session plus freshly cleared population and its pinned evaluations.

    No implicit pooling across support classes, including observed-input requests.
    Caller must renew population clearance before construction and exclude writers.
    """
    def __init__(self,session,population,*,nested_bytes,trajectory_bytes):
        H.require(isinstance(session,C.CanonicalResponseSession) and isinstance(population,P.ResponsePopulation),'Verified canonical session and population required')
        model=session.model;b=model._model.endpoint.base
        H.require(model.catalog_sha256==population.catalog_sha256 and {r.case_hash:(dict(r.inputs),r.group) for r in population.cases}=={r.case_hash:(x,g) for r,x,g in zip(b.train,b.inputs,b.groups)},'Quality population/model mismatch')
        pins=dict(model.evaluation_pins)
        n=_document(nested_bytes,pins['nested']);t=_document(trajectory_bytes,pins['trajectory'])
        self._quality=Q.QualityProfile(population,n,t)
        self._session=session;self._model=model;self._model_sha=model.sha256;self._pins=pins
        self._catalog=population.catalog_sha256

    def query(self,case,*,requests=None,owner_authorizes_research_query=False,exploratory=False,trajectory=False):
        """requests maps ResponseKey to ErrorTolerance or None (evidence only).

        Missing tolerance withholds values. Trajectories require both tolerances.
        Passing this retrospective screen does not certify future error.
        """
        H.require(self._session.model is self._model and self._model.sha256==self._model_sha and self._model.evaluation_pins==self._pins and self._model.catalog_sha256==self._catalog,'Quality/model binding drift')
        if requests is None:requests={k:None for k in KEYS}
        H.require(type(requests) is dict and bool(requests) and all(k in KEYS and (v is None or isinstance(v,ErrorTolerance)) for k,v in requests.items()),'Invalid requested responses')
        requests=dict(requests)
        for k,v in requests.items():
            if v is not None:v.validate(k)
        out=E.engineering_assessment(case,response_session=self._session,owner_authorizes_research_query=owner_authorizes_research_query,exploratory=exploratory,trajectory=trajectory)
        raw=out.pop('research_rom');records=[];label=None;category=None;pred=None
        if raw is not None:
            pred=raw['prediction'];raw={k:v for k,v in raw.items() if k not in ('prediction','response_keys')}
            if pred is not None:
                x=C._project(case);category=Q.L.features(x)[2];label=raw['canonical_local_support']['support']
        for i,k in enumerate(KEYS):
            if k not in requests:continue
            tolerance=requests[k];quality=None;value=None
            if pred is None:status='ROM_NOT_REQUESTED' if raw is None else 'ROM_APPLICABILITY_ABSTAIN'
            else:
                quality=self._quality.lookup(k,category,label)
                if tolerance is None:status='EXPLICIT_ERROR_TOLERANCE_REQUIRED'
                elif trajectory and tolerance.interior_max_absolute_error is None:status='EXPLICIT_INTERIOR_ERROR_TOLERANCE_REQUIRED'
                else:
                    status=self._quality.screen(k,category,label,minimum_groups=tolerance.minimum_groups,max_endpoint_absolute_error=tolerance.endpoint_max_absolute_error,max_path_absolute_error=tolerance.interior_max_absolute_error if trajectory else None)
                    if status=='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED':value=[r[i] for r in pred] if trajectory else pred[i]
            records.append({'key':asdict(k),'unit':H.UNITS[k.quantity],'status':status,'value':value,'historical_quality':None if quality is None else asdict(quality),'tolerance':None if tolerance is None else asdict(tolerance)})
        out.update(schema='threadrom.engineering.screened_assessment.v1',research_rom={'canonical_disposition':raw,'responses':records,'support_class':label,'evaluation_pins':dict(self._pins),'model_sha256':self._model_sha,'catalog_sha256':self._catalog,'prediction_interval':None,'accuracy_scope':'Matched retrospective geometry-held-out error screen; no independent validation or guaranteed future error','production_use_authorized':False,'promotion_authorized':False,'formal_numerical_qualification':False})
        json.dumps(out,allow_nan=False)
        return out
