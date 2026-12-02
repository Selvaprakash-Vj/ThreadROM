"""Private owner-authorized exploratory model candidate, not DA01--DA12 admission.

New physics-only owner evidence is allowed in this distinct experiment only
with new explicit consent acknowledging the numerical and historical limits.
The original evidence, formal admission flags, frozen models and active
pointers are never modified. No holdout query for an unknown candidate.
Historical evaluation is retrospective, never independent.
"""
from dataclasses import dataclass
from pathlib import Path
import importlib.util
import math

from threadrom import engineering_learning as L
from threadrom.case.serialization import case_sha256
from threadrom.engineering_request import _project
from threadrom.engineering_gateway import _file, _sha, _require as require
from threadrom.engineering_observation_registry import _database_path, _check_path
from threadrom.engineering_owner_handoff import route_with_owner_catalog, load_owner_catalog
from threadrom.engineering_owner_registration import plan, publish_exact
from threadrom.engineering_owner_evidence import select_owner_pin
from threadrom.engineering_observations import canonical, digest
from threadrom.factory.rom_dataset_applicability import evaluate_rom_case_applicability

M5O='scripts/threadrom_phase4_m5o_research_query_interface_v1.py'
M5N='scripts/threadrom_phase4_m5n_local_support_research_v1.py'
MATH='src/threadrom/engineering_learning.py'
SOURCES={M5O:'e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79',
         M5N:'48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009',
         MATH:'9fb506056c76639673df23b75f83be9a42dc60ee8a3ac0aa0cb729e0c5289f97'}
BASE_POPULATION='2c3a8cd57bf106ce439bf0af3bcd2fca27d83a36368fa2cca3293374be5d6856'
BASE_FIT='2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb'
ALPHA=1.0


@dataclass(frozen=True)
class OwnerCaseRef:
    case: object
    campaign: str
    wave: str
    completion_sha256: str


def compare_new_evidence(baseline_records, additional_records):
    """Numerical comparison only; never authorizes or admits any data."""
    base=L._rows(baseline_records); additions=L._rows(additional_records)
    grown=L._rows(list(baseline_records)+list(additional_records))
    require(len(base)>=5 and len({r['g'] for r in base})>=4,'Insufficient historical geometry groups')
    require(all(r['y']>0 for r in grown),'Nonpositive member shortening')
    # Compact feature duplicates (even if distinct full-case identities) cannot
    # be introduced as an independent additional training observation.
    old_inputs={tuple(r['inputs'][k] for k in L.FIELDS) for r in base}
    new_inputs=[tuple(r['inputs'][k] for k in L.FIELDS) for r in additions]
    require(not old_inputs.intersection(new_inputs) and len(set(new_inputs))==len(new_inputs),'Duplicate compact physical input')
    folds=[];old_scores=[];new_scores=[];strict=[0,0]
    for group in sorted({r['g'] for r in base}):
        test=[r for r in base if r['g']==group]
        trains=([r for r in base if r['g']!=group],[r for r in grown if r['g']!=group])
        fits=[]
        for i,train in enumerate(trains):
            L._disjoint(train,test);fit=L.fit(train,ALPHA);fits.append(fit)
            (old_scores if i==0 else new_scores).extend(L._score(train,test,fit))
            anchors=[r['inputs'] for r in train]
            strict[i]+=sum(L.support(r['inputs'],anchors) in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') and (L.predict(fit,r)['physics_ridge'] or 0)>0 for r in test)
        folds.append({'evaluation_group':group,'evaluation_rows':len(test),
                      'additional_training_rows':len(trains[1])-len(trains[0]),
                      'base_fit_sha256':L.sha(L.canonical(fits[0])),
                      'candidate_fit_sha256':L.sha(L.canonical(fits[1]))})
    require(len(old_scores)==len(new_scores)==len(base),'Evaluation accounting drift')
    comparison=L._compare(old_scores,new_scores);comparison.pop('disposition')
    comparison['disposition']='RETROSPECTIVE_IMPROVEMENT' if not comparison['reasons'] else 'RETAIN_BASELINE_OR_INSUFFICIENT_EVIDENCE'
    return {'baseline_population_sha256':L._population_sha(base),'candidate_population_sha256':L._population_sha(grown),
        'baseline_rows':len(base),'candidate_rows':len(grown),'baseline_geometry_groups':len({r['g'] for r in base}),
        'candidate_geometry_groups':len({r['g'] for r in grown}),'new_rows':len(additions),
        'new_geometry_groups':len({r['g'] for r in grown}-{r['g'] for r in base}),
        'folds':folds,'strict_covered':{'baseline':strict[0],'candidate':strict[1]},'comparison':comparison,
        'candidate_fit':L.fit(grown,ALPHA),'candidate_anchors':[r['inputs'] for r in grown],
        'candidate_row_ids':[r['id'] for r in grown],
        'ridge_alpha_both':ALPHA,'new_case_used_as_evaluation':False,'independent_evaluation':False,
        'promotion_authorized':False,'active_pointer_changed':False}


def _pinned(root,rel,h):
    p=_file(root,rel);require(_sha(p)==h,'Research source drift: '+rel);return p


def _baseline(root):
    for rel,h in SOURCES.items():_pinned(root,rel,h)
    require(Path(L.__file__).resolve()==_file(root,MATH),'Learning math origin drift')
    spec=importlib.util.spec_from_file_location('threadrom_challenger_m5o',_file(root,M5O))
    o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o);n=o.module()
    model,anchors,_,_=o.authorize_and_load(root,n,True)
    _,_,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified}
    records=[{'id':r['case_hash'],'inputs':n.compact(r['engineering_inputs']),'target_mm':r['target']['value']} for r in obs['rows'] if r['case_hash'] in ids]
    rows=L._rows(records)
    require(len(rows)==20 and len({r['g'] for r in rows})==16 and L._population_sha(rows)==BASE_POPULATION,'Historical population drift')
    require([{k:v for k,v in r.items() if k!='inputs'} for r in rows]==verified and [r['inputs'] for r in rows]==anchors and n.equivalent(L.fit(rows,ALPHA),model),'Frozen baseline parity drift')
    pins={**SOURCES,**n.PINS,n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:o.N_SHA}
    require(n.FIT_HASH==BASE_FIT,'Baseline model identity drift')
    for rel,h in pins.items():_pinned(root,rel,h)
    return records,n,pins


def run_owner_challenger(*,root,registry_directory,cases,expected_catalog_sha256,expected_successor_sha256,
                         owner_authorizes_physics_only_exploratory_fit=False,
                         owner_accepts_unqualified_numerics_and_incomplete_equivalence=False,
                         owner_authorizes_private_write=False,owner_confirms_exclusive_window=False):
    require(all(v is True for v in (owner_authorizes_physics_only_exploratory_fit,
        owner_accepts_unqualified_numerics_and_incomplete_equivalence,owner_authorizes_private_write,
        owner_confirms_exclusive_window)),'Explicit separate exploratory fit scope and exclusive private write required')
    require(type(cases) is tuple and bool(cases) and all(type(c) is OwnerCaseRef for c in cases),'Explicit pinned owner cases required')
    root=Path(root).resolve(strict=True);directory=Path(registry_directory).absolute();db=_database_path(root,directory)
    db_pin=_sha(db) if db.exists() else None
    pins=load_owner_catalog(root=root,registry_directory=directory,expected_catalog_sha256=expected_catalog_sha256,owner_authorizes_research_query=True)
    require(len({case_sha256(c.case) for c in cases})==len(cases),'Duplicate owner case')
    base,n,source_pins=_baseline(root)
    adapter='src/threadrom/engineering_research_challenger.py'
    require(Path(__file__).resolve()==_file(root,adapter),'Challenger adapter origin drift')
    source_pins={**source_pins,adapter:_sha(Path(__file__))}
    protected={}
    lifecycle=root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json'
    _check_path(lifecycle,directory=False,missing_leaf=True)
    lifecycle_pin=_sha(lifecycle) if lifecycle.exists() else None
    added=[];refs=[]
    for ref in sorted(cases,key=lambda c:case_sha256(c.case)):
        h=case_sha256(ref.case);pin=select_owner_pin(pins,h);require(pin is not None,'Missing trusted owner evidence pin')
        # The existing gateway checks historical metadata/holdout vetoes first.
        query=route_with_owner_catalog(repo_root=root,case=ref.case,expected_atlas_sha256=n.PINS[n.ATLAS],
            expected_policy_sha256=n.PINS[n.POLICY],expected_successor_sha256=expected_successor_sha256,
            expected_catalog_sha256=expected_catalog_sha256,owner_evidence_directory=directory,owner_authorizes_research_query=True)
        require(query.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED' and query.owner_evidence.evidence_sha256==pin.sha256 and not query.training_authorized,'Owner case scope drift')
        # Reverify original accepted evidence and source identities, not merely a cache.
        evidence_path=directory/('owner_research_evidence_'+h+'.json')
        _check_path(evidence_path,directory=False);require(_sha(evidence_path)==pin.sha256,'Compact evidence drift')
        protected[evidence_path]=pin.sha256
        record=plan(root=root,campaign=ref.campaign,wave=ref.wave,completion_sha=ref.completion_sha256)
        require(digest(canonical(record))==pin.sha256 and record['case_hash']==h and record['training_authorized'] is False and record['formal_numerical_qualification'] is False,'Owner evidence identity or authority drift')
        projected=_project(ref.case)
        require(projected is not None and evaluate_rom_case_applicability(engineering_inputs=projected,supported_domain=n.load(root,n.DOMAIN)).passed,'Owner case outside current research domain')
        x=n.compact(projected);y=record['responses']['member_shortening_mm']
        require(math.isfinite(y) and y>0,'Invalid owner target')
        added.append({'id':h,'inputs':x,'target_mm':y})
        refs.append({'case_hash':h,'evidence_sha256':pin.sha256,'completion_sha256':ref.completion_sha256,
                     'certificate_sha256':record['certificate']['sha256'],'physics_gates':13,
                     'numerical_qualification':False,'historical_equivalence_complete':False})
    # New authorization is strictly an exploratory sensitivity-study scope. The
    # evidence's original training_authorized=False is not rewritten or inherited.
    authorization={'schema':'threadrom.engineering.physics_only_exploratory_fit_scope.v1',
        'scope':'PRIVATE_RESEARCH_CHALLENGER_ONLY_NOT_FORMAL_ADMISSION','baseline_fit_sha256':BASE_FIT,
        'baseline_population_sha256':BASE_POPULATION,'catalog_sha256':expected_catalog_sha256,
        'successor_sha256':expected_successor_sha256,'fit_adapter_sha256':source_pins[adapter],'owner_cases':refs,'owner_authorizes_exploratory_fit':True,
        'owner_accepts_unqualified_numerics_and_incomplete_equivalence':True,
        'formal_training_authorized':False,'dataset_admission_authorized':False,'production_use_authorized':False,
        'holdout_access_authorized':False,'promotion_authorized':False}
    auth_raw=canonical(authorization);auth_sha=digest(auth_raw)
    # Detect exact feature duplicates before creating any new private record.
    review=compare_new_evidence(base,added)
    require(review==compare_new_evidence(base[::-1],added[::-1]),'Non-deterministic challenger replay')
    # Preserve prior sources, exact catalog, and the existing observation registry.
    for rel,h in source_pins.items():_pinned(root,rel,h)
    require(load_owner_catalog(root=root,registry_directory=directory,expected_catalog_sha256=expected_catalog_sha256,owner_authorizes_research_query=True)==pins,'Catalog drift')
    require((_sha(db) if db.exists() else None)==db_pin,'Observation registry drift')
    require((_sha(lifecycle) if lifecycle.exists() else None)==lifecycle_pin,'Active lifecycle drift')
    require(all(_sha(p)==h for p,h in protected.items()),'Owner compact evidence drift')
    payload={'schema':'threadrom.engineering.owner_research_challenger.v1','status':'PRIVATE_CHALLENGER_EVALUATED_NOT_PROMOTED',
        'authorization_sha256':auth_sha,'source_pins':source_pins,'baseline_fit_sha256':BASE_FIT,
        'review':review,'formal_training_authorized':False,'dataset_admission_authorized':False,
        'production_use_authorized':False,'promotion_authorized':False,'active_pointer_changed':False}
    raw=canonical(payload);model_sha=digest(raw)
    auth_replay=publish_exact(directory/('owner_exploratory_fit_scope_'+auth_sha+'.json'),auth_raw)
    replay=publish_exact(directory/('owner_research_challenger_'+model_sha+'.json'),raw)
    require((_sha(db) if db.exists() else None)==db_pin,'Observation registry drift after publication')
    require((_sha(lifecycle) if lifecycle.exists() else None)==lifecycle_pin,'Active lifecycle drift after publication')
    require(all(_sha(p)==h for p,h in protected.items()),'Owner compact evidence drift after publication')
    summary={k:v for k,v in review.items() if k not in ('folds','candidate_fit','candidate_anchors','candidate_row_ids')}
    return {'status':payload['status'],'authorization_sha256':auth_sha,'challenger_sha256':model_sha,
        'authorization_replay':auth_replay,'candidate_replay':replay,'review':summary,
        'formal_training_authorized':False,'dataset_admission_authorized':False,'promotion_authorized':False,
        'active_pointer_changed':False,'production_use_authorized':False,'solver_launch_authorized':False,
        'independent_evaluation':False,'existing_observation_database_unchanged':True}
