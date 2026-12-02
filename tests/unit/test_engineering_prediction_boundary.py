"""Real resolver, original FEM preflight and original DA11, synthetic atlas only."""
from dataclasses import replace
import json
import pytest
from threadrom.engineering_gateway import (ATLAS,POLICY,plan_fem_request,review_prediction_request,GatewayIntegrityError)
from threadrom.engineering_request import CATALOG
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import case_sha256
from threadrom.case import CalculationMode
from test_engineering_gateway import write

@pytest.fixture
def mixed(tmp_path):
    base=phase2_certification_case()
    case=replace(base,members=replace(base.members,layers=tuple(replace(l,material_id='member_aluminium_en_aw_6082_t6') for l in base.members.layers)))
    path='simulations/staging/fixture/accepted.json'
    digest=write(tmp_path,path,b'opaque acceptance')
    policy=b''.join(f'[[holdouts.points]]\ncase_id = "sealed-fixture-{i}"\n'.encode() for i in range(6))
    psha=write(tmp_path,POLICY,policy)
    row={'case_id':'fixture-case','case_hash':case_sha256(case),'dataset_partition':None,'evidence':[{'path':path,'sha256':digest,'kind':'CALIBRATION_ACCEPTED','accepted_run_id':'fixture-run'}]}
    atlas={'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':psha,'distinct_case_count':1,'cases':[row]}
    def run(candidate=case,*,route=review_prediction_request,wrong_pin=False):
        a=write(tmp_path,ATLAS,json.dumps(atlas).encode())
        return route(repo_root=tmp_path,case=candidate,expected_atlas_sha256='0'*64 if wrong_pin else a,expected_policy_sha256=psha,material_catalog=CATALOG)
    return tmp_path,case,row,path,run

def test_mixed_material_routes_separate(mixed):
    _,case,_,_,run=mixed
    f=run(route=plan_fem_request);p=run()
    assert f.route=='FEM_PREFLIGHT_BLOCKED' and f.findings==('fem_elastic_model_supported',)
    assert p.route=='EXACT_REGISTERED_EVIDENCE_VERIFIED_FOR_REVIEW' and p.case_hash==f.case_hash==case_sha256(case)
    assert not p.solver_launch_authorized and not p.dataset_admission_authorized and not p.production_prediction_authorized

def test_invalid_geometry_still_blocked(mixed):
    _,case,_,_,run=mixed
    assert run(replace(case,fastener=replace(case.fastener,bolt_length_mm=1.))).route=='RESOLUTION_PREFLIGHT_BLOCKED'

@pytest.mark.parametrize('kind',['sealed','partitioned'])
def test_protected_no_artifact_access(mixed,kind):
    root,_,row,path,run=mixed
    if kind=='sealed':row['case_id']='sealed-fixture-0'
    else:row['dataset_partition']='fixture'
    (root/path).unlink()
    result=run();assert result.route=='EVIDENCE_UNAVAILABLE_FOR_RESEARCH' and not result.evidence

def test_drift(mixed):
    root,_,_,path,run=mixed
    with pytest.raises(GatewayIntegrityError,match='Atlas authority SHA'):run(wrong_pin=True)
    (root/path).write_bytes(b'drift')
    with pytest.raises(GatewayIntegrityError,match='acceptance SHA'):run()

def test_unregistered_not_cleared(mixed):
    _,case,_,_,run=mixed
    result=run(replace(case,analysis=replace(case.analysis,calculation_mode=CalculationMode.ROM)))
    assert result.route=='NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED' and not result.evidence
    assert not result.solver_launch_authorized and not result.production_prediction_authorized
