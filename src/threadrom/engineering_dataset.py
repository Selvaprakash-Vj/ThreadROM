"""Content-addressed candidate population manifests, never training releases.

Freshly revalidate source observations, reconcile private registry metadata,
then publish a manifest of references (no response values or partitions).
No historical database payload is opened. Reconstruct from fresh sources, not
from a manifest alone. Serialize with FEM admission and registry writers.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile

from threadrom.engineering_gateway import ATLAS, POLICY, _file, _require, _sha
from threadrom.engineering_observations import canonical, digest, collect_registered_observations
from threadrom.engineering_observation_registry import _database_path, _check_path, _schema, _fresh_rows

GEOMETRY_FIELDS = ('head_member_thickness_mm', 'nut_member_thickness_mm',
                   'member_outer_diameter_mm', 'member_clearance_hole_diameter_mm')
GROUP_METHOD = 'm5l_thread_and_four_member_dimensions_9sig_v1'
SCHEMA = 'threadrom.engineering.candidate_population_manifest.v1'


def geometry_group(inputs: dict) -> str:
    """Exactly the frozen M5L grouping encoding; not a full leakage proof."""
    thread = inputs['thread_designation']
    _require(isinstance(thread, str) and bool(thread) and thread == thread.strip(), 'Invalid thread group')
    values = [inputs[k] for k in GEOMETRY_FIELDS]
    _require(all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in values), 'Invalid geometry group')
    payload = [thread] + [format(float(v), '.9g') for v in values]
    return digest((json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + '\n').encode())


@dataclass(frozen=True)
class CandidatePopulation:
    sha256: str
    payload: bytes = field(repr=False)
    observation_count: int
    geometry_group_count: int
    registry_unique_count: int
    registry_not_in_current_population: int
    gate_state_counts: tuple[tuple[str, int], ...]
    status: str = 'QUARANTINED_NOT_ADMITTED'
    training_authorized: bool = False
    dataset_admission_authorized: bool = False
    partitions_assigned: bool = False


def _recheck(root, obj):
    for path, sha in obj['authority_pins'].items():
        _require(_sha(_file(root, path)) == sha, 'Authority drift during population assembly')
    for row in obj['rows']:
        for ref in (row['source'], row['input_source'], row['manifest_source']):
            _require(_sha(_file(root, ref['path'])) == ref['sha256'], 'Evidence drift during population assembly')


def build_candidate_population(*, repo_root: Path, registry_directory: Path,
                               expected_atlas_sha256: str, expected_policy_sha256: str) -> CandidatePopulation:
    """Full current supported intake, never a union of stale historical labels.

    All fresh rows must already have been registered. A newly eligible case
    needs the normal intake registration before this version may be published.
    Registry-only identities are counted, not exposed or read as responses.
    """
    root = Path(repo_root).resolve(strict=True)
    db = _database_path(root, Path(registry_directory))
    _require(db.is_file(), 'Existing private registry required')
    batch = collect_registered_observations(repo_root=root, expected_atlas_sha256=expected_atlas_sha256,
                                           expected_policy_sha256=expected_policy_sha256)
    obj, index = _fresh_rows(batch)
    _require(obj['authority_pins'][ATLAS] == expected_atlas_sha256 and
             obj['authority_pins'][POLICY] == expected_policy_sha256, 'Unexpected candidate authority')
    _recheck(root, obj)
    refs, gates = [], Counter()
    con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, isolation_level=None, timeout=30)
    try:
        con.execute('PRAGMA query_only=ON')
        con.execute('PRAGMA trusted_schema=OFF')
        con.execute('BEGIN')
        _schema(con, fresh=False)
        total = con.execute('SELECT count(*) FROM observations').fetchone()[0]
        for row in obj['rows']:
            key = row['observation_id']
            prior = con.execute('SELECT semantic_sha, first_batch FROM observations WHERE id=?', (key,)).fetchone()
            _require(prior is not None, 'Fresh observation not registered')
            _require(prior[0] == index[key], 'Registered observation semantic conflict')
            _require(con.execute('SELECT 1 FROM batch_members WHERE batch_sha=? AND observation_id=?', (prior[1], key)).fetchone() is not None,
                     'Registry first-batch membership missing')
            _require(row['gates'].get('DA08_NUMERICAL_CERTIFICATION') == 'DEFERRED' and
                     all(v == 'PASS' for k,v in row['gates'].items() if k != 'DA08_NUMERICAL_CERTIFICATION'),
                     'Unexpected observation gate state')
            gates.update(f'{k}:{v}' for k,v in row['gates'].items())
            refs.append({'observation_id':key, 'semantic_sha256':index[key],
                         'geometry_group_id':geometry_group(row['engineering_inputs'])})
        _require(total >= len(refs), 'Registry population accounting mismatch')
        _recheck(root, obj)
    finally:
        con.close()
    refs.sort(key=lambda r:r['observation_id'])
    group_count = len({r['geometry_group_id'] for r in refs})
    manifest = {'schema':SCHEMA, 'status':'QUARANTINED_NOT_ADMITTED', 'target_id':'member_shortening_v1',
                'source_batch_sha256':batch.sha256, 'authority_pins':obj['authority_pins'],
                'group_method':GROUP_METHOD, 'geometry_group_count':group_count,
                'observation_count':len(refs), 'observations':refs, 'intake_counts':obj['counts'],
                'gate_state_counts':dict(gates), 'training_authorized':False,
                'dataset_admission_authorized':False, 'partitions_assigned':False}
    payload = canonical(manifest)
    return CandidatePopulation(digest(payload), payload, len(refs), group_count, total, total-len(refs), tuple(sorted(gates.items())))


def publish_candidate_population(*, repo_root: Path, registry_directory: Path,
                                 expected_atlas_sha256: str, expected_policy_sha256: str,
                                 owner_authorizes_private_manifest_write: bool = False):
    """Rebuild under fresh pins, then atomically create an immutable-by-convention file.

    Hard-link publication is exclusive; no overwrite or partial visible file.
    Requires local filesystem support. No new directory or database writes.
    """
    _require(owner_authorizes_private_manifest_write is True, 'Private manifest write not authorized')
    root = Path(repo_root).resolve(strict=True)
    directory = Path(registry_directory)
    snapshot = build_candidate_population(repo_root=root, registry_directory=directory,
               expected_atlas_sha256=expected_atlas_sha256, expected_policy_sha256=expected_policy_sha256)
    _database_path(root, directory)
    target = directory / ('candidate_population_' + snapshot.sha256 + '.json')
    _check_path(target, directory=False, missing_leaf=True)
    if target.exists():
        _require(target.read_bytes() == snapshot.payload, 'Existing candidate manifest byte mismatch')
        return snapshot, True
    fd, temp = tempfile.mkstemp(prefix='.candidate_', suffix='.tmp', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(snapshot.payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temp, target)
        except FileExistsError:
            _check_path(target, directory=False)
            _require(target.read_bytes() == snapshot.payload, 'Concurrent candidate manifest conflict')
            return snapshot, True
        _require(target.read_bytes() == snapshot.payload, 'Published candidate manifest mismatch')
        return snapshot, False
    finally:
        Path(temp).unlink(missing_ok=True)
