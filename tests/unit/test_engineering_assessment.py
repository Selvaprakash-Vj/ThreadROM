from dataclasses import replace
import json
import math
import pytest
from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.engineering_assessment import analytical_assessment, engineering_assessment
from threadrom.case.preflight_engine import preflight_case
from threadrom.case.preflight import PreflightTarget
from threadrom.engineering_assessment import CATALOG
from test_engineering_response_canonical import setup, fitted


def reference(preload=20000., external=0., aluminium=False):
    c=phase2_certification_case()
    if aluminium:
        c=replace(c,members=replace(c.members,layers=tuple(replace(l,material_id='member_aluminium_en_aw_6082_t6') for l in c.members.layers)))
    return replace(c,loading=replace(c.loading,target_preload_n=preload,external_axial_load_n=external))


def test_nominal_reference():
    r=analytical_assessment(reference());a=r['assessment'];s=a['axial_state'];b=a['bolt_nominal_strength_reference'];m=a['bulk_member_compression_reference'];t=a['elastic_thread_load_reference']
    assert r['status']=='ANALYTICAL_SCREENING_NOT_DESIGN_CERTIFICATION'
    assert s['bolt_force_n']==s['member_compression_force_n']==20000
    assert s['bolt_stiffness_n_per_mm']==pytest.approx(405927.1783129164)
    assert s['member_shortening_mm']==pytest.approx(.0031132454177765453)
    assert b['highest_nominal_tensile_stress_mpa']==pytest.approx(20000/b['tensile_stress_area_mm2'])
    assert b['proof_utilisation']==pytest.approx(b['highest_nominal_tensile_stress_mpa']/580)
    assert sum(x['load_n'] for x in t['turns'])==pytest.approx(20000)
    assert m['head_mean_bearing_pressure_mpa']==pytest.approx(20000/m['head_bearing_area_mm2'])
    assert not r['production_use_authorized'] and not r['design_adequacy_established']
    json.dumps(r,allow_nan=False)


def test_aluminium_separate_fem_boundary():
    c=reference(aluminium=True);r=analytical_assessment(c);a=r['assessment'];s=a['axial_state']
    assert not preflight_case(c,PreflightTarget.FEM,material_catalog=CATALOG).can_proceed
    assert s['member_stiffness_n_per_mm']==pytest.approx(analytical_assessment(reference())['assessment']['axial_state']['member_stiffness_n_per_mm']/3)
    assert all(m['yield_strength_mpa'] is None for m in a['materials'] if m['material_id']=='member_aluminium_en_aw_6082_t6')

@pytest.mark.parametrize('external',[10000.,100000.])
def test_service_force_equilibrium(external):
    a=analytical_assessment(reference(external=external))['assessment'];s=a['axial_state'];m=a['bulk_member_compression_reference'];t=a['elastic_thread_load_reference']
    assert s['bolt_force_n']-s['member_compression_force_n']==pytest.approx(external)
    assert m['head_mean_bearing_pressure_mpa']==pytest.approx(s['member_compression_force_n']/m['head_bearing_area_mm2'])
    assert t['total_transferred_load_n']==s['bolt_force_n']
    if external==100000:
        assert s['regime']=='separated' and s['joint_opening_mm']>0 and m['head_mean_bearing_pressure_mpa']==0
    else: assert s['regime']=='clamped' and s['joint_opening_mm']==0


def test_zero_preload():
    a=analytical_assessment(reference(preload=0))['assessment'];assert a['elastic_thread_load_reference'] is None
    assert a['axial_state']['member_compression_force_n']==0

@pytest.mark.parametrize('change',[lambda c:replace(c,loading=replace(c.loading,external_axial_load_n=-1.)),lambda c:replace(c,fastener=replace(c.fastener,bolt_length_mm=5.)),lambda c:replace(c,fastener=replace(c.fastener,starts=2)),lambda c:replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.FEM)),lambda c:replace(c,analysis=replace(c.analysis,fidelity=AnalysisFidelity.CERTIFICATION))])
def test_blocked_inputs(change):
    r=analytical_assessment(change(reference()));assert r['status']=='ABSTAIN' and r['assessment'] is None


def test_analytical_only():
    r=engineering_assessment(reference());assert r['research_rom'] is None and r['analytical']['assessment']


def test_combined_preserves_original_prediction(setup):
    model,cs,session,b,_,_=setup;s=session(model,b);c=cs[0]
    r=engineering_assessment(c,response_session=s,owner_authorizes_research_query=True)
    assert r['research_rom']==s.query(c,owner_authorizes_research_query=True)
    assert r['analytical']['assessment'] and len(r['research_rom']['prediction'])==192
    assert not r['design_adequacy_established']


def test_combined_no_implicit_authority(setup):
    model,cs,session,b,_,_=setup;s=session(model,b);c=cs[0]
    assert engineering_assessment(c,response_session=s)['research_rom']['reason']=='RESEARCH_AUTHORIZATION_REQUIRED'
    c=replace(c,loading=replace(c.loading,external_axial_load_n=100.))
    r=engineering_assessment(c,response_session=s,owner_authorizes_research_query=True)
    assert r['research_rom']['prediction'] is None and r['analytical']['assessment'] is not None
    c=replace(cs[0],analysis=replace(cs[0].analysis,calculation_mode=CalculationMode.ANALYTICAL))
    assert engineering_assessment(c,response_session=s,owner_authorizes_research_query=True)['research_rom'] is None
