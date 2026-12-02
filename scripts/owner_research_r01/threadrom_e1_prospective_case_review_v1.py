"""Private prospective single-case execution review request, never approval.
No solver, source-label inspection, holdout membership query, or job creation.
Run in a quiescent repository with its existing Python environment.
"""
from __future__ import annotations
import argparse
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HEAD = 'e75e17c589ddedd4a0d83ff3e3201c22d7a49134'
FROZEN = '2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515'
SUCCESSOR = 'f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b'
POLICY = '43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1'
W06_REVIEW = '6e0853af89199827c54e4d8dbea81c1d9c8705648a847eeafeb37fecfddac6ff'
CASE = '1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c'
RESOLUTION = 'ea59afc5f6c82172ced602146af6cc061a27a67eb669d2bdca8e173d025bee7f'
PINS = {
    'src/threadrom/engineering_request.py':'0da081949361c1c9e60ed05e59933e60beb7750413d1fb480b7c23eedf4b48a0',
    'src/threadrom/engineering_atlas_versions.py':'2cd87f5817123bdd6f286316260cffcc9c615e7915607c50f7612046f39a9b07',
    'src/threadrom/engineering_observations.py':'14099bc59f753d66b3b8700494e8d9fbacd3c9f81a2c689215cbddb99c226928',
    'src/threadrom/engineering_single_case_runner.py':'53755d8c75ec6a2c351fcd80beb2d9ec268dcad76a55edff2de183a1135809ca',
    'src/threadrom/factory/rom_dataset_applicability.py':'7ae9aaafe2efa8ebcca4cd7ec3dafe19fef7f7e1224a82593f87334e8d401d82',
    'src/threadrom/factory/rom_dataset_input_resolution.py':'988b076f408800336c43bb3009b40db8bd4a76709c84d299da401fc3c0597284',
    'docs/phase3_fem_atlas/atlas.json':FROZEN,
    'config/phase3_production_doe.toml':POLICY,
    'docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json':'8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6',
    'docs/phase3_rom_dataset_admission/member_shortening_v1.da08_sentinel_protocol.json':'540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54',
    'docs/phase3_rom_dataset_admission/member_shortening_v1.numerical_certification_authority.json':'ff80aa0a8c030c3c258d91c96a8fa5315be078b14b74203cfc9456d5b1de722d',
    'docs/phase4/M4AA_C04_DA08_V2_INDEPENDENT_METHOD_REVIEW_PACKET_v1.json':'1bb66b25b8f6ef3342f21aa25b7c610ee720fa49e34e651ed420aee7821c3d6b',
    'docs/phase4/M5L_EXPLORATORY_GROUPED_ROM_v1.json':'2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb',
    'docs/phase4/M5M_BOUNDED_RESEARCH_INFERENCE_v1.json':'fec9fad462eb9ce224d3f7ada2c52ad64f6951b5d01c8c38e386e746e67abe61',
}

def require(ok, message):
    if not ok: raise RuntimeError(message)

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])

def candidate():
    from threadrom.case.reference_cases import phase2_certification_case
    c=phase2_certification_case()
    return replace(c,loading=replace(c.loading,target_preload_n=18000.0))

def analyze_case(c, atlas, domain):
    """Only already registered metadata; not a full duplicate search."""
    from threadrom.case import CalculationMode,AnalysisFidelity
    from threadrom.case.contract import AnalysisSelection
    from threadrom.case.serialization import case_sha256,canonical_case_payload
    from threadrom.case.resolver import resolve_case
    from threadrom.case.resolution_serialization import resolution_sha256
    from threadrom.case.preflight_engine import preflight_case
    from threadrom.case.preflight import PreflightTarget
    from threadrom.engineering_request import CATALOG,_project
    from threadrom.factory.rom_dataset_applicability import evaluate_rom_case_applicability
    from threadrom.factory.fem_case_preparation import derive_fem_case_preparation
    require(case_sha256(c)==CASE,'Predeclared candidate identity changed')
    report=preflight_case(c,PreflightTarget.FEM,material_catalog=CATALOG)
    require(report.can_proceed and report.case_hash==CASE,'Canonical FEM preflight blocked')
    resolved=resolve_case(c,material_catalog=CATALOG)
    require(resolution_sha256(resolved)==RESOLUTION,'Resolved candidate identity changed')
    x=_project(c); require(x is not None,'Canonical ROM projection unavailable')
    a=evaluate_rom_case_applicability(engineering_inputs=x,supported_domain=domain)
    # Analysis preferences affect canonical hashes but do not change the physical
    # joint. Check the finite preference variants against registered metadata.
    hashes=set(); runs=set()
    for mode in CalculationMode:
        for fidelity in AnalysisFidelity:
            v=replace(c,analysis=AnalysisSelection(mode,fidelity))
            hashes.add(case_sha256(v))
            runs.add(derive_fem_case_preparation(resolve_case(v,material_catalog=CATALOG)).identity.run_id)
    hit=any(r['case_hash'] in hashes or r['case_run_id'] in runs for r in atlas['cases'])
    status=('REGISTERED_METADATA_MATCH_REVIEW_EXISTING_EVIDENCE' if hit else
            'CURRENT_ROM_DOMAIN_NOT_PASS' if not a.passed else
            'PROSPECTIVE_CASE_REVIEW_REQUIRED_EXECUTION_BLOCKED')
    return {'status':status,'case':canonical_case_payload(c),'case_hash':CASE,'resolution_hash':RESOLUTION,
            'case_run_id':derive_fem_case_preparation(resolved).identity.run_id,
            'engineering_inputs':x,'applicability':a.decision.value,'applicability_reason':a.reason_code,
            'catalog_case_count':len(atlas['cases']),'registered_metadata_match':hit,
            'analysis_preference_variants_checked':len(hashes),'physical_equivalence_search_complete':False,
            'evidence_search_complete':False,'independent_execution_clearance_required':True,
            'prospective_prediction_frozen':False,'source_inspection_authorized':False,
            'solver_launch_authorized':False,'dataset_admission_authorized':False,
            'training_authorized':False,'production_promotion_authorized':False}

def publish(directory, raw):
    from threadrom.engineering_observation_registry import _check_path
    digest=hashlib.sha256(raw).hexdigest()
    target=directory/f'prospective_case_review_{digest}.json'
    _check_path(target,directory=False,missing_leaf=True)
    if target.exists():
        require(target.read_bytes()==raw,'Existing private proposal conflict')
        return digest,True
    fd,tmp=tempfile.mkstemp(prefix='.prospective_',dir=directory)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        try: os.link(tmp,target)
        except FileExistsError:
            require(target.read_bytes()==raw,'Concurrent proposal conflict')
            return digest,True
        require(target.read_bytes()==raw,'Published proposal mismatch')
        return digest,False
    finally: Path(tmp).unlink()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--registry-directory',required=True,type=Path)
    p.add_argument('--owner-authorizes-private-proposal-write',required=True,action='store_true')
    a=p.parse_args();root=a.root.resolve(strict=True)
    require(git(root,'rev-parse','HEAD').decode().strip()==HEAD,'Checkpoint mismatch')
    require(git(root,'branch','--show-current').decode().strip()=='main','Unexpected branch')
    require(not git(root,'status','--porcelain','--untracked-files=no').strip(),'Tracked changes detected')
    # Verify known source identities before loading project modules.
    for rel,pin in PINS.items(): require(sha(root/rel)==pin,'Authority SHA drift: '+rel)
    sys.path[:0]=[str(root/'src'),str(root)]
    from threadrom import engineering_atlas_versions as av, engineering_observations as eo
    from threadrom.engineering_gateway import _file,_sha
    from threadrom.engineering_observation_registry import _database_path,_check_path
    directory=a.registry_directory;db=_database_path(root,directory)
    review=directory/f'successor_review_{W06_REVIEW}.json'
    _check_path(review,directory=False)
    require(sha(review)==W06_REVIEW,'W06 review identity mismatch')
    db_sha=sha(db)
    print('PASS: Checkpoint, source and existing review identities.')
    atlas,_,lineage=av._load_parent(root,SUCCESSOR,FROZEN,POLICY)
    domain=eo._checked_json(root,eo.DOMAIN,PINS[eo.DOMAIN])
    result=analyze_case(candidate(),atlas,domain)
    require(result['catalog_case_count']==47,'Unexpected successor population')
    pins={**PINS,**dict(lineage)}
    result.update({'schema':'threadrom.engineering.prospective_case_review.v1','checkpoint':HEAD,
        'authority_pins':pins,'successor_sha256':SUCCESSOR,'w06_review_sha256':W06_REVIEW,
        'proposed_purpose':'Single-case adaptive execution and prospective member-shortening research check; same geometry as reference, 10 percent lower preload.',
        'review_requirements':['Independently establish physical novelty across all permissible historical, active and archived execution metadata; check equivalent inputs, aliases, backend variants and in-flight work.',
            'Use authorized independent holdout protection authority for the exact proposed case; disclose no membership or labels.',
            'Review applicability, prospective case role and DA08 method/threshold requirements before computation; separately decide W06 source scope.',
            'Freeze model identity, prediction or abstention, evaluation rule, group-disjoint role and permitted response access before solver launch.',
            'Bind any subsequent execution authorization to exact preparation, solver binary, policies, resource reservation, output contract and acceptance scope.'],
        'review_approval':None})
    for rel,pin in pins.items(): require(_sha(_file(root,rel))==pin,'Authority drift: '+rel)
    require(sha(db)==db_sha and sha(review)==W06_REVIEW,'Private evidence changed')
    require(git(root,'rev-parse','HEAD').decode().strip()==HEAD and not git(root,'status','--porcelain','--untracked-files=no').strip(),'Repository changed')
    digest,replayed=publish(directory,eo.canonical(result))
    print('RECEIPT_JSON: '+json.dumps({k:v for k,v in result.items() if k not in ('case','engineering_inputs','authority_pins','review_requirements','review_approval','proposed_purpose')} | {'review_sha256':digest,'already_published':replayed},sort_keys=True,allow_nan=False))
    print('PRIVATE PROPOSAL ONLY / NO COMPLETE DUPLICATE CLEARANCE / NO SOLVER / NO LABEL INSPECTION / NO TRAINING')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr);sys.exit(1)
