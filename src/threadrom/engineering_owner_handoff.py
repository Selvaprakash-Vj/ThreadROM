"""Finish completed owner research and publish a private pinned evidence catalog.

Only explicit, trusted completion and prior catalog digests are accepted. No
latest-pointer, scan, solver, historical response recovery or training. The
caller serializes all evidence writers. A snapshot is not formal authority.
"""
from dataclasses import dataclass
import json
from pathlib import Path

from threadrom.engineering_gateway import _require as require, _digest
from threadrom.engineering_observations import canonical, digest, _object, _constant
from threadrom.engineering_observation_registry import _database_path, _check_path
from threadrom.engineering_owner_evidence import OwnerEvidencePin, select_owner_pin
from threadrom.engineering_owner_registration import plan, publish_exact

SCHEMA = 'threadrom.engineering.owner_evidence_catalog.v1'
DENIED = ('formal_numerical_qualification', 'dataset_admission_authorized',
          'training_authorized', 'production_promotion_authorized', 'solver_launch_authorized',
          'holdout_access_authorized', 'historical_source_inspection_authorized')
MAX_BYTES = 2_000_000


@dataclass(frozen=True)
class OwnerHandoffReceipt:
    case_hash: str
    accepted_run_id: str
    evidence_sha256: str
    catalog_sha256: str
    catalog_count: int
    evidence_already_registered: bool
    catalog_already_registered: bool
    status: str = 'OWNER_RESEARCH_HANDOFF_COMPLETE_NOT_NUMERICALLY_QUALIFIED'
    training_authorized: bool = False
    dataset_admission_authorized: bool = False
    solver_launch_authorized: bool = False
    production_promotion_authorized: bool = False


def _directory(root, directory):
    return _database_path(Path(root).resolve(strict=True), Path(directory)).parent


def _path(directory, sha):
    require(_digest(sha), 'Invalid catalog SHA')
    return directory / ('owner_evidence_catalog_' + sha + '.json')


def _payload(pins, parent):
    return {'schema': SCHEMA, 'parent_sha256': parent,
            'entries': [{'case_hash': p.case_hash, 'sha256': p.sha256} for p in pins],
            **dict.fromkeys(DENIED, False)}


def _load(directory, sha):
    p = _path(directory, sha)
    _check_path(p, directory=False)
    pending = p.with_name(p.name + '.pending')
    _check_path(pending, directory=False, missing_leaf=True)
    require(not pending.exists(), 'Catalog publication interrupted; resume handoff')
    require(p.stat().st_size <= MAX_BYTES, 'Oversized catalog')
    raw = p.read_bytes()
    require(digest(raw) == sha, 'Catalog SHA mismatch')
    obj = json.loads(raw, object_pairs_hook=_object, parse_constant=_constant)
    require(type(obj) is dict and canonical(obj) == raw and obj.get('schema') == SCHEMA and
            set(obj) == {'schema', 'parent_sha256', 'entries', *DENIED} and
            all(obj[k] is False for k in DENIED), 'Invalid catalog scope')
    parent = obj['parent_sha256']
    require(parent is None or (_digest(parent) and parent != sha), 'Invalid catalog parent')
    rows = obj['entries']
    require(type(rows) is list and bool(rows) and all(type(r) is dict and set(r) == {'case_hash','sha256'} for r in rows), 'Invalid catalog entries')
    pins = tuple(OwnerEvidencePin(**r) for r in rows)
    select_owner_pin(pins, '')  # validate all entries and uniqueness
    require(pins == tuple(sorted(pins, key=lambda x:x.case_hash)), 'Noncanonical catalog order')
    return pins


def load_owner_catalog(*, root, registry_directory, expected_catalog_sha256, owner_authorizes_research_query=False):
    require(owner_authorizes_research_query is True, 'Explicit private catalog read required')
    return _load(_directory(root, registry_directory), expected_catalog_sha256)


def complete_owner_handoff(*, root, registry_directory, campaign, wave, completion_sha,
                           previous_catalog_sha256=None, owner_authorizes_private_write=False,
                           owner_confirms_exclusive_window=False):
    require(owner_authorizes_private_write is True and owner_confirms_exclusive_window is True,
            'Explicit private write and exclusive window required')
    root = Path(root).resolve(strict=True)
    directory = _directory(root, registry_directory)
    pins = () if previous_catalog_sha256 is None else _load(directory, previous_catalog_sha256)
    # Do the actual certificate recovery BEFORE publishing anything.
    record = plan(root=root, campaign=campaign, wave=wave, completion_sha=completion_sha)
    raw = canonical(record)
    pin = OwnerEvidencePin(record['case_hash'], digest(raw))
    existing = select_owner_pin(pins, pin.case_hash)
    require(existing is None or existing == pin, 'Conflicting evidence for catalog case')
    if existing is None:
        new_pins = tuple(sorted((*pins, pin), key=lambda x:x.case_hash))
        catalog_raw = canonical(_payload(new_pins, previous_catalog_sha256))
        catalog_sha = digest(catalog_raw)
    else:
        new_pins = pins
        catalog_sha = previous_catalog_sha256
        catalog_raw = _path(directory, catalog_sha).read_bytes()
        require(digest(catalog_raw) == catalog_sha, 'Catalog changed during handoff')
    require(len(catalog_raw) <= MAX_BYTES, 'Oversized successor catalog')
    evidence_path = directory / ('owner_research_evidence_' + pin.case_hash + '.json')
    evidence_replay = publish_exact(evidence_path, raw)
    catalog_replay = publish_exact(_path(directory, catalog_sha), catalog_raw)
    require(_load(directory, catalog_sha) == new_pins, 'Catalog verification failed')
    return OwnerHandoffReceipt(pin.case_hash, record['accepted_run_id'], pin.sha256,
                               catalog_sha, len(new_pins), evidence_replay, catalog_replay)


def route_with_owner_catalog(*, expected_catalog_sha256, owner_evidence_directory,
                             owner_authorizes_research_query=False, **request):
    """Load only explicitly trusted metadata; original gateway retains vetoes."""
    from threadrom.engineering_request import route_engineering_request
    pins = load_owner_catalog(root=request['repo_root'], registry_directory=owner_evidence_directory,
                              expected_catalog_sha256=expected_catalog_sha256,
                              owner_authorizes_research_query=owner_authorizes_research_query)
    require('owner_evidence_pins' not in request, 'Conflicting pin inputs')
    return route_engineering_request(**request, owner_evidence_pins=pins,
        owner_evidence_directory=owner_evidence_directory,
        owner_authorizes_research_query=owner_authorizes_research_query)
