"""Append-only closure-backed FEM evidence metadata versions.

This registers evidence references, not response values. A successor is NOT the
frozen DA11 atlas and grants no source-inspection, dataset or training authority.
Only trusted closure and parent pins supplied by the owner/producer are accepted.
The caller serializes against all evidence, policy and admission writers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import tempfile

from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_completion import _validated_closure
from threadrom.engineering_observations import canonical, digest, _checked_json, KIND
from threadrom.engineering_observation_registry import _check_path
from threadrom.factory.diversified_fem_physics_certificate import CERTIFICATE_FILENAME, CERTIFICATE_DISPOSITION
from threadrom.factory.rom_dataset_input_resolution import CANONICAL_DA04_FIELDS

VERSION_DIR = 'docs/phase3_fem_atlas/versions'
SCHEMA = 'threadrom.engineering.fem_atlas_metadata_version.v1'
STATUS = 'CLOSURE_BOUND_METADATA_REGISTERED_SOURCE_INSPECTION_BLOCKED'


@dataclass(frozen=True)
class AtlasVersion:
    relative_path: str
    sha256: str
    parent_sha256: str
    previous_case_count: int
    distinct_case_count: int
    new_case_count: int
    closure_case_count: int
    payload: bytes = field(repr=False)
    status: str = STATUS
    source_inspection_authorized: bool = False
    dataset_admission_authorized: bool = False
    training_authorized: bool = False
    solver_launch_authorized: bool = False
    production_promotion_authorized: bool = False


def _version_path(sha):
    _require(_digest(sha), 'Invalid version fingerprint')
    return f'{VERSION_DIR}/atlas_{sha}.json'


def _identity(row):
    cid, ch, cr = (row.get(k) for k in ('case_id', 'case_hash', 'case_run_id'))
    _require(isinstance(cid, str) and bool(cid) and cid == cid.strip() and _digest(ch)
             and isinstance(cr, str) and bool(cr), 'Invalid atlas identity')
    return cid, ch, cr


def _index(atlas, policy_sha):
    _require(atlas.get('schema_version') == 1 and
             atlas.get('atlas_name') == 'threadrom_phase3_accepted_fem_evidence' and
             atlas.get('governing_c01_policy_sha256') == policy_sha, 'Invalid atlas authority')
    rows = atlas.get('cases')
    _require(isinstance(rows, list) and atlas.get('distinct_case_count') == len(rows)
             and all(isinstance(r, dict) for r in rows), 'Invalid atlas population')
    by_id, hashes, runs, paths = {}, set(), set(), set()
    count = 0
    for row in rows:
        cid, ch, cr = _identity(row)
        _require(cid not in by_id and ch not in hashes and cr not in runs, 'Conflicting atlas identity')
        by_id[cid] = row; hashes.add(ch); runs.add(cr)
        evidence = row.get('evidence')
        _require(isinstance(evidence, list) and bool(evidence), 'Invalid atlas evidence metadata')
        for entry in evidence:
            path = entry.get('path')
            _require(isinstance(path, str) and bool(path) and path not in paths
                     and _digest(entry.get('sha256')), 'Conflicting evidence reference')
            paths.add(path); count += 1
    _require(atlas.get('acceptance_source_count') == count, 'Atlas evidence count mismatch')
    return by_id, hashes, runs, paths


def _certificate_path(root, case):
    # Use the actual immutable closure reference (including archived paths),
    # not a guessed campaign directory. Require the exact execution suffix.
    recorded = Path(case['acceptance_record'])
    if not recorded.is_absolute():
        recorded = root / recorded
    _require(recorded.is_relative_to(root), 'Closure acceptance outside repository')
    relative = recorded.relative_to(root)
    _require('..' not in relative.parts and len(relative.parts) >= 5 and
             relative.parts[:2] in (('simulations','staging'),('simulations','archive')) and
             relative.parts[-3:] == (case['case_run_id'],case['run_id'],CERTIFICATE_FILENAME),
             'Closure acceptance path mismatch')
    return relative.as_posix()


def _certificate_reference(root, case):
    relative = _certificate_path(root,case)
    _require(_sha(_file(root,relative)) == case['certificate_sha256'], 'Closure certificate byte mismatch')
    return relative


def _append(root, atlas, policy_sha, closed):
    by_id, hashes, runs, paths = _index(atlas, policy_sha)
    new = []
    for case in closed:
        cid, ch, cr = _identity(case)
        current = by_id.get(cid)
        if current is not None:
            _require(_identity(current) == (cid,ch,cr), 'Conflicting closure identity')
            matches = [e for e in current['evidence'] if e.get('kind') == KIND and
                       e.get('accepted_run_id') == case['run_id'] and e.get('sha256') == case['certificate_sha256'] and
                       e.get('path') == _certificate_path(root,case)]
            _require(len(matches) == 1, 'Conflicting existing closure evidence')
            # Existing evidence metadata is sufficient for identity replay. Do
            # not reopen earlier certificates or query protected membership.
            continue
        _require(ch not in hashes and cr not in runs, 'Conflicting closure identity')
        relative = _certificate_reference(root, case)
        _require(relative not in paths, 'Evidence path already registered')
        paths.add(relative)
        directory = Path(relative).parent.as_posix()
        entry = {'kind': KIND, 'path': relative, 'sha256': case['certificate_sha256'],
                 'accepted_run_id': case['run_id'], 'disposition': CERTIFICATE_DISPOSITION,
                 'certification_scope': 'Closure-bound evidence metadata; certificate contents not assessed by this version.',
                 'run_directory': directory, 'run_directory_status': 'LOCATED'}
        new.append({'case_id': cid, 'case_hash': ch, 'case_run_id': cr,
                    'engineering_inputs': {**dict.fromkeys(CANONICAL_DA04_FIELDS),
                        'normalized_coordinates': None, 'configuration_status': 'NEW_CAMPAIGN_INPUT_ADAPTER_REQUIRED',
                        'configuration_sources': [], 'fastener_fixed_configuration': None},
                    'evidence': [entry], 'primary_evidence_path': relative,
                    'primary_run_directory': directory, 'rom_admission_status': 'NOT_EVALUATED',
                    'dataset_partition': None})
    successor = {**atlas, 'cases': sorted([*atlas['cases'], *new], key=lambda r:r['case_id']),
                 'distinct_case_count': len(atlas['cases']) + len(new),
                 'acceptance_source_count': atlas['acceptance_source_count'] + len(new)}
    _index(successor, policy_sha)
    return successor, len(new)


def _load_parent(root, parent_sha, frozen_sha, policy_sha):
    frozen = _checked_json(root, ATLAS, frozen_sha)
    _index(frozen, policy_sha)
    if parent_sha == frozen_sha:
        return frozen, ATLAS, []
    # Validate the entire metadata lineage without parsing any certificates or
    # querying sealed membership. Historical pins are not inferred from disk.
    chain = []
    closure_pins = []
    seen = set()
    current = parent_sha
    while current != frozen_sha:
        _require(current not in seen, 'Cyclic atlas lineage')
        seen.add(current)
        path = _version_path(current)
        record = _checked_json(root, path, current)
        _require(set(record) == {'schema','status','frozen_atlas_sha256','parent_sha256','policy_sha256',
                 'closure_relative_path','closure_sha256','new_case_count','atlas','source_inspection_authorized',
                 'dataset_admission_authorized','training_authorized'} and
                 record.get('schema') == SCHEMA and record.get('status') == STATUS and
                 record.get('frozen_atlas_sha256') == frozen_sha and record.get('policy_sha256') == policy_sha and
                 record.get('source_inspection_authorized') is False and record.get('training_authorized') is False and
                 record.get('dataset_admission_authorized') is False, 'Invalid successor authority')
        chain.append((current, record))
        current = record.get('parent_sha256')
        _require(_digest(current), 'Invalid parent identity')
    # Exact preserved prior rows and monotonic identity growth at every link.
    previous = frozen
    for _, record in reversed(chain):
        atlas = record['atlas']
        old, *_ = _index(previous, policy_sha)
        now, *_ = _index(atlas, policy_sha)
        _require(all(now.get(k) == v for k,v in old.items()) and len(now) > len(old), 'Successor changed prior evidence')
        _require({k:v for k,v in atlas.items() if k not in ('cases','distinct_case_count','acceptance_source_count')} ==
                 {k:v for k,v in previous.items() if k not in ('cases','distinct_case_count','acceptance_source_count')},
                 'Successor changed atlas contract')
        _require(type(record.get('new_case_count')) is int and record['new_case_count'] == len(now)-len(old), 'Invalid successor growth count')
        closure_path = record['closure_relative_path']
        match = re.fullmatch(r'docs/phase3_governed_wave_closure/([A-Za-z0-9][A-Za-z0-9_-]*-W[0-9]+)\.wave_closure\.json', closure_path)
        _require(match is not None, 'Invalid successor closure path')
        wave = match.group(1)
        closure_sha = record['closure_sha256']
        closed = _validated_closure(root,closure_path,closure_sha,wave)
        reconstructed, added = _append(root,previous,policy_sha,closed)
        _require(reconstructed == atlas and added == record['new_case_count'], 'Successor not reproducible from closure')
        closure_pins.append((closure_path,closure_sha))
        previous = atlas
    return previous, _version_path(parent_sha), [(_version_path(s),s) for s,_ in chain] + closure_pins


def plan_successor_atlas(*, repo_root: Path, expected_frozen_atlas_sha256: str,
                         expected_parent_sha256: str, expected_policy_sha256: str,
                         wave_id: str, expected_closure_sha256: str) -> AtlasVersion:
    """Construct an append-only version from one trusted, immutable closure."""
    root = Path(repo_root).resolve(strict=True)
    _require(_digest(expected_policy_sha256) and _sha(_file(root,POLICY)) == expected_policy_sha256,
             'Policy SHA mismatch')
    parent, parent_path, lineage = _load_parent(root, expected_parent_sha256, expected_frozen_atlas_sha256, expected_policy_sha256)
    _require(isinstance(wave_id,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*-W[0-9]+',wave_id) is not None,
             'Invalid governed wave identity')
    closure_path = f'docs/phase3_governed_wave_closure/{wave_id}.wave_closure.json'
    closed = _validated_closure(root,closure_path,expected_closure_sha256,wave_id)
    atlas, added = _append(root,parent,expected_policy_sha256,closed)
    for path, sha in [(ATLAS,expected_frozen_atlas_sha256), (POLICY,expected_policy_sha256),
                      (closure_path,expected_closure_sha256), *lineage]:
        _require(_sha(_file(root,path)) == sha, 'Authority drift during successor planning')
    if not added:
        raw = _file(root,parent_path).read_bytes()
        _require(digest(raw) == expected_parent_sha256, 'Parent authority drift')
        return AtlasVersion(parent_path,expected_parent_sha256,expected_parent_sha256,len(parent['cases']),
                            len(parent['cases']),0,len(closed),raw)
    record = {'schema': SCHEMA,'status': STATUS,'frozen_atlas_sha256':expected_frozen_atlas_sha256,
              'parent_sha256':expected_parent_sha256,'policy_sha256':expected_policy_sha256,
              'closure_relative_path':closure_path,'closure_sha256':expected_closure_sha256,
              'new_case_count':added,'atlas':atlas,'source_inspection_authorized':False,
              'dataset_admission_authorized':False,'training_authorized':False}
    raw = canonical(record); sha = digest(raw)
    return AtlasVersion(_version_path(sha),sha,expected_parent_sha256,len(parent['cases']),len(atlas['cases']),added,len(closed),raw)


def publish_successor_atlas(*, owner_authorizes_metadata_version_write: bool = False, **kwargs):
    """Exclusive publication; never overwrite the frozen atlas or a prior version."""
    _require(owner_authorizes_metadata_version_write is True,'Metadata version write not authorized')
    snapshot = plan_successor_atlas(**kwargs)
    root = Path(kwargs['repo_root']).resolve(strict=True)
    if not snapshot.new_case_count:
        return snapshot, True
    directory = root / VERSION_DIR
    _check_path(directory.parent,directory=True)
    _check_path(directory,directory=True,missing_leaf=True)
    directory.mkdir(exist_ok=True)
    _check_path(directory,directory=True)
    target = root / snapshot.relative_path
    _check_path(target,directory=False,missing_leaf=True)
    if target.exists():
        _require(target.read_bytes() == snapshot.payload,'Existing version byte conflict')
        return snapshot, True
    fd,tmp = tempfile.mkstemp(prefix='.atlas_',suffix='.tmp',dir=directory)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(snapshot.payload); stream.flush(); os.fsync(stream.fileno())
        # Reconstruct and recheck all new evidence before publication.
        _require(plan_successor_atlas(**kwargs) == snapshot,'Successor inputs changed during publication')
        existed = False
        try:
            os.link(tmp,target)
        except FileExistsError:
            existed = True
        _check_path(target,directory=False)
        _require(target.read_bytes() == snapshot.payload,'Published version byte conflict')
        return snapshot, existed
    finally:
        Path(tmp).unlink(missing_ok=True)
