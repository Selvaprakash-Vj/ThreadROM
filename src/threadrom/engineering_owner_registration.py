"""Reusable registration for an explicitly pinned completed owner-research campaign.
Historical R01 script and certificates are preserved; the plan below is the
same verified recovery logic. No execution, training or formal admission.
"""
from __future__ import annotations
import json
import math
import os
from pathlib import Path

from threadrom.engineering_observations import canonical, digest, _object, _constant, _bind_certificate
from threadrom.engineering_gateway import _require as require, _digest, _sha
from threadrom.engineering_observation_registry import _check_path
from threadrom.factory.governed_wave_contract import build_governed_wave_execution_contract
from threadrom.factory.diversified_fem_physics_certificate import (
    CERTIFICATE_FILENAME, CERTIFICATE_DISPOSITION, DEFAULT_SOURCE_PATHS,
    _artifact_paths, recover_governed_physics_certificate,
)

DENIED = ('independent_clearance_issued','formal_numerical_qualification',
          'historical_source_inspection_authorized','holdout_access_authorized',
          'dataset_admission_authorized','training_authorized','production_promotion_authorized',
          'prospective_prediction_error_applicable')
SOURCE_PATHS = (*DEFAULT_SOURCE_PATHS, 'src/threadrom/factory/governed_wave_runner.py')


def checked(root, relative, pin=None):
    p = Path(relative)
    require(not p.is_absolute() and not p.drive and '..' not in p.parts and ':' not in str(p), 'Unsafe relative path')
    path = root / p
    _check_path(path, directory=False)
    if pin is not None:
        require(_digest(pin) and _sha(path)==pin, 'Source fingerprint mismatch: '+str(relative))
    return path


def read(root, relative, pin):
    p = checked(root, relative, pin)
    raw = p.read_bytes()
    require(digest(raw)==pin, 'Receipt changed during read')
    record = json.loads(raw, object_pairs_hook=_object, parse_constant=_constant)
    require(type(record) is dict and canonical(record)==raw, 'Invalid canonical receipt')
    return record


def plan(*, root, campaign, wave, completion_sha):
    root = Path(root).resolve(strict=True)
    _check_path(root, directory=True)
    # Use the original contract to derive all paths, not a scanned catalog.
    require(campaign.startswith('TRM-OWNER-'), 'Not an owner-research campaign')
    contract = build_governed_wave_execution_contract(campaign_id=campaign,wave_token=wave,
        expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,
        authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    base = contract.campaign_root
    rel = base/'owner_research_completion.json'
    r = read(root,rel,completion_sha)
    require(r['schema']=='threadrom.engineering.owner_research_completion.v1' and
        r['status']=='OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED' and
        r['campaign_id']==campaign and r['wave_id']==contract.wave_id and
        all(r[k] is False for k in DENIED), 'Invalid completion scope')
    ch, cr, run, n = (r[k] for k in ('case_hash','case_run_id','accepted_run_id','accepted_trial_index'))
    require(_digest(ch) and type(n) is int and type(r['trial_count']) is int and
            1<=n==r['trial_count']<=6 and cr.startswith('trm_fem_') and len(cr)==20 and
            all(c in '0123456789abcdef' for c in cr[8:]) and run==f'{cr}_cal_{n:02d}', 'Invalid run identity')
    identity = {'case_id':'OWNER-R-'+ch[:16], 'case_hash':ch, 'case_run_id':cr}
    auth = read(root, contract.owner_authorization_path, r['authorization_sha256'])
    require(auth['schema']=='threadrom.engineering.owner_research_execution_authorization.v1' and
        auth['campaign_id']==campaign and auth['wave_id']==contract.wave_id and
        all(auth[k]==v for k,v in identity.items()), 'Authorization identity mismatch')
    scope=auth['scope']; bound=auth['bound_artifacts']
    require(all(scope[k] is True for k in ('research_only','owner_authorizes_research_execution',
        'owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window')) and
        all(scope[k] is False for k in ('independent_clearance_issued','historical_physical_equivalence_search_complete',
        'historical_source_inspection_authorized','holdout_access_authorized','dataset_admission_authorized',
        'training_authorized','production_promotion_authorized')) and
        (scope['maximum_cases'],scope['maximum_trial_index'],scope['maximum_concurrent_solver_slots'])==(1,6,1), 'Authorization scope mismatch')
    require(bound['trial1_preparation_sha256']==r['preparation_index_sha256'], 'Preparation authority mismatch')
    idx=read(root,contract.preparation_index_path,r['preparation_index_sha256'])
    require(idx['schema']=='threadrom.engineering.owner_research_preparation_index.v1' and
        idx['campaign_id']==campaign and idx['wave_id']==contract.wave_id and len(idx['prepared_trials'])==1, 'Preparation index mismatch')
    row=idx['prepared_trials'][0]
    prep_rel=contract.solver_root/cr/(cr+'_cal_01')/'owner_research_trial1_binding.json'
    require(row['preparation_relative_path']==prep_rel.as_posix() and row['preparation_sha256']==bound['trial1_binding_sha256'], 'Preparation reference mismatch')
    prep=read(root,prep_rel,row['preparation_sha256'])
    require(prep['schema']=='threadrom.engineering.owner_research_trial1_binding.v1' and prep['record_status']=='FINAL' and
        all(row[k]==prep[k]==v for k,v in identity.items()) and
        prep['candidate_receipt_sha256']==bound['candidate_receipt_sha256'] and
        prep['research_protocol_sha256']==bound['research_protocol_sha256'], 'Canonical input binding mismatch')
    case=prep['case']
    require(digest(json.dumps(case,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8'))==ch,'Canonical case digest mismatch')
    cert_rel=contract.solver_root/cr/run/CERTIFICATE_FILENAME
    require(r['certificate_relative_path']==cert_rel.as_posix(), 'Certificate reference mismatch')
    cert_path=checked(root,cert_rel,r['certificate_sha256'])
    # Check all original recovery paths against linked/reparse files before hashing.
    for p in _artifact_paths(cert_path.parent,run).values(): _check_path(p,directory=False)
    for p in SOURCE_PATHS: checked(root,p,bound['source_pins'][p])
    cert=recover_governed_physics_certificate(repo_root=root,run_dir=cert_path.parent,
        **identity,run_id=run,trial_index=n,source_paths=SOURCE_PATHS)
    require(cert is not None and _sha(cert_path)==r['certificate_sha256'], 'Certificate recovery mismatch')
    _,_,shortening=_bind_certificate(identity,{'accepted_run_id':run,'disposition':CERTIFICATE_DISPOSITION},cert)
    a=cert['assessment']; e=a['physics_result_evidence']; d=e['deformation_state']
    target=a['calibration_target_force_n']; actual=a['calibration_mean_force_n']; extension=d['bolt_mechanical_extension_mm']
    values=(target,actual,shortening,extension,a['thread_normal_force_n'])
    require(all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in values) and
        target==case['loading']['target_preload_n'] and case['loading']['external_axial_load_n']==0 and
        e['final_time']==1.0, 'Invalid accepted response or load state')
    require(_sha(checked(root,rel))==completion_sha and _sha(cert_path)==r['certificate_sha256'], 'Completion drift')
    return {'schema':'threadrom.engineering.owner_research_evidence.v1',
        'status':'REGISTERED_OWNER_RESEARCH_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED',
        **identity,'case':case,'accepted_run_id':run,'trial_index':n,'campaign_id':campaign,'wave_id':contract.wave_id,
        'completion':{'path':rel.as_posix(),'sha256':completion_sha},
        'certificate':{'path':cert_rel.as_posix(),'sha256':r['certificate_sha256']},
        'input_binding':{'path':prep_rel.as_posix(),'sha256':row['preparation_sha256']},
        'authorization_sha256':r['authorization_sha256'], 'artifact_sha256':cert['artifact_sha256'],
        'responses':{'target_clamp_force_n':target,'actual_clamp_force_n':actual,
            'member_shortening_mm':shortening,'bolt_mechanical_extension_mm':extension,
            'thread_normal_force_n':a['thread_normal_force_n']},
        'accepted_increment_count':a['accepted_increment_count'],'hard_gates_passed':a['hard_gates_passed'],
        'rotational_equilibrium':a['rotational_moment_equilibrium_status'],
        'historical_physical_equivalence_search_complete':False,
        **{k:False for k in DENIED}}



def publish_exact(path, raw):
    """Publish/recover only a fully verified exact payload, exclusive writer.

    Never remove a mismatching or partial pending file. The caller must
    serialize all private writers. Hard links require a compatible filesystem.
    """
    pending = path.with_name(path.name + '.pending')
    for p in (path, pending):
        _check_path(p, directory=False, missing_leaf=True)
    existed = path.exists()
    if existed:
        require(path.read_bytes() == raw, 'Conflicting immutable publication')
    if pending.exists():
        require(pending.read_bytes() == raw, 'Interrupted publication differs; preserve pending')
    elif not existed:
        with pending.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    if not existed:
        os.link(pending, path)
    require(path.read_bytes() == raw, 'Publication verification failed')
    if pending.exists():
        require(pending.read_bytes() == raw, 'Pending publication changed')
        pending.unlink()
    return existed
