"""Live, read-only exact owner-research evidence query. No model or solver run."""
from dataclasses import asdict,replace
import argparse,json,statistics,time
from pathlib import Path
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import case_sha256
from threadrom.engineering_request import route_engineering_request
from threadrom.engineering_owner_evidence import OwnerEvidencePin
from threadrom.engineering_gateway import _require

p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--registry-directory',type=Path,required=True);p.add_argument('--owner-authorizes-read-only-query',action='store_true',required=True)
a=p.parse_args()
c=phase2_certification_case();c=replace(c,loading=replace(c.loading,target_preload_n=18000.0))
h='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c'
_require(case_sha256(c)==h,'Canonical 18 kN case drift')
pin=OwnerEvidencePin(h,'f3bb542d439833738c9e7f79f461c64a54a57e270d2b00c5d6512030e1391e24')
kw=dict(repo_root=a.root,case=c,expected_atlas_sha256='2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515',expected_policy_sha256='43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1',expected_successor_sha256='f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b',owner_authorizes_research_query=a.owner_authorizes_read_only_query,owner_evidence_pins=(pin,),owner_evidence_directory=a.registry_directory)
times=[];first=None
for _ in range(3):
    start=time.perf_counter();r=route_engineering_request(**kw);times.append((time.perf_counter()-start)*1000)
    _require(r.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED' and r.owner_evidence is not None and r.owner_evidence.accepted_run_id=='trm_fem_ea59afc5f6c8_cal_02' and r.owner_evidence.certificate_sha256=='d0fe38ee2658c524ddd75b5bc336fa26e25e55d789ea515e99528f32fc902930' and r.research is None and r.warm_start is None and not r.solver_launch_authorized and not r.training_authorized and not r.production_prediction_authorized,'Unexpected evidence route')
    if first is None:first=r
    _require(first==r,'Nondeterministic evidence route')
print('RECEIPT_JSON: '+json.dumps({'route':first.route,'case_hash':h,'evidence':asdict(first.owner_evidence),'query_ms':times,'median_query_ms':statistics.median(times),'measurement_scope':'cached exact research evidence route, excludes Python startup; not ROM inference','replay_equal':True,'solver_launch_authorized':False,'training_authorized':False,'production_prediction_authorized':False},sort_keys=True,allow_nan=False))
