"""Reuse the pinned archived FRD parser for explicitly authorized accepted owner runs.
Not a solver launcher, historical holdout reader, or training/admission authority.
"""
from hashlib import sha256
from pathlib import Path
import importlib.util
import numpy as np
from threadrom import engineering_response_growth as G
from threadrom import engineering_owner_registration as R
from threadrom.engineering_owner_evidence import select_owner_pin
from threadrom.engineering_owner_handoff import load_owner_catalog,route_with_owner_catalog
from threadrom.engineering_observation_registry import _check_path
from threadrom.engineering_response_model import encode
H=G.H
EXTRACTOR='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff'
INVENTORY='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'

def parser(root):
    base=Path('scripts/e3_recovery_v1');p=R.checked(root,base/'threadrom_e3_nodal_response_history_v1.py',EXTRACTOR);R.checked(root,base/'threadrom_e3_evidence_inventory_v1.py',INVENTORY)
    spec=importlib.util.spec_from_file_location('threadrom_e3_owner_parser_pinned',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def extract_payload(root,record):
    """Numerical extraction only; public entrypoint below verifies owner authority first."""
    m=parser(root);inv=m.inventory_module();run=record['accepted_run_id'];pins=record['artifact_sha256'];cert=R.checked(root,record['certificate']['path'],record['certificate']['sha256']);relative=cert.parent.relative_to(root)
    paths={k:R.checked(root,relative/(run+ext)) for k,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]}
    with paths['sta'].open('rb') as f:raw=f.read(1024*1024+1)
    H.require(len(raw)<=1024*1024 and sha256(raw).hexdigest()==pins['sta'],'STA SHA/size mismatch')
    rows=[v.groups() for line in raw.decode('ascii').splitlines() if (v:=inv.STA_RE.fullmatch(line))];times={(int(v[0]),int(v[1])):float(v[4].replace('D','E').replace('d','e')) for v in rows}
    H.require(set(times)==inv.accepted_pairs(raw) and np.allclose([times[k] for k in sorted(times)],G.T.GRID,atol=5e-6,rtol=0),'Unsupported STA path grid')
    with paths['input_deck'].open('rb') as f:d,regions,counts=m.deck_regions(f)
    H.require(d==pins['input_deck'] and set(regions)==set(H.REGIONS),'Deck SHA/region mismatch')
    with paths['frd'].open('rb',buffering=4*1024*1024) as f:d,history=m.frd_history(f,regions,times)
    H.require(d==pins['frd'],'FRD SHA mismatch')
    return {'schema':'threadrom.e3.nodal_response_history.v1','case_hash':record['case_hash'],'run_id':run,'certificate_sha256':record['certificate']['sha256'],'source_artifact_sha256':{k:pins[k] for k in paths},'extractor_sha256':EXTRACTOR,'inventory_sha256':INVENTORY,'solid_sets':{k:{'nodes':len(v),'elements':counts[k]} for k,v in regions.items()},'history':history,'method':H.EXTRACTION_METHOD,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}

def extract_owner_history(session,case,*,campaign,wave,completion_sha256,registry_directory,catalog_sha256,report_directory,owner_authorizes_raw_owner_review=False,owner_confirms_exclusive_window=False):
    H.require(owner_authorizes_raw_owner_review is True and owner_confirms_exclusive_window is True,'Explicit raw owner evidence consent required')
    session._check_pins();root=session.root;directory=Path(report_directory).absolute();_check_path(directory,directory=True);directory=directory.resolve(strict=True)
    H.require(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private output boundary')
    registry=Path(registry_directory).absolute();pins=load_owner_catalog(root=root,registry_directory=registry,expected_catalog_sha256=catalog_sha256,owner_authorizes_research_query=True)
    h=G.C.case_sha256(case);pin=select_owner_pin(pins,h);H.require(pin is not None,'Missing owner evidence pin')
    decision=route_with_owner_catalog(repo_root=root,case=case,expected_atlas_sha256=session.atlas_sha256,expected_policy_sha256=session.policy_sha256,expected_successor_sha256=session.successor_sha256,expected_catalog_sha256=catalog_sha256,owner_evidence_directory=registry,owner_authorizes_research_query=True)
    H.require(decision.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED' and decision.owner_evidence.evidence_sha256==pin.sha256 and not decision.training_authorized,'Owner evidence route veto')
    # Derive paths from the original governed completion contract, not arbitrary FRD paths.
    record=R.plan(root=root,campaign=campaign,wave=wave,completion_sha=completion_sha256)
    H.require(record['case_hash']==h and R.digest(R.canonical(record))==pin.sha256,'Registered evidence replay drift')
    payload=extract_payload(root,record);raw=encode(payload);digest=sha256(raw).hexdigest();p=directory/f'ThreadROM_E3_owner_history_{h}_{digest}.json'
    session._check_pins();R.publish_exact(p,raw)
    a=payload['source_artifact_sha256'];hp=H.HistoryPin(digest,h,payload['run_id'],payload['certificate_sha256'],EXTRACTOR,INVENTORY,a['input_deck'],a['frd'],a['sta'])
    history=H.load_nodal_history(p,hp);H.require(len(history.keys)==192 and len(history.checkpoints)==20,'History contract mismatch');session._check_pins()
    return p,hp
