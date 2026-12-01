"""E2 reusable, read-only ingestion from the registered accepted FEM atlas.

One versioned certificate/response adapter. No wave names or population counts.
Rows are quarantine observations, never a formal dataset or training authority.
The cached-certificate validation is derived from the frozen M5H binder.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path

from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.factory.diversified_fem_physics_certificate import CERTIFICATE_SCHEMA, CERTIFICATE_DISPOSITION
from threadrom.factory.rom_dataset_input_resolution import (
    CANONICAL_DA04_FIELDS, RomDatasetInputResolutionError, resolve_rom_engineering_inputs,
)
from threadrom.factory.rom_dataset_holdout_protection import (
    HoldoutProtectionDecision, evaluate_member_shortening_holdout_protection,
)
from threadrom.factory.rom_dataset_applicability import ApplicabilityDecision, evaluate_rom_case_applicability
from threadrom.factory.rom_dataset_admission import (
    AdmissionDecision, AdmissionGateState, evaluate_member_shortening_post_target_admission,
)

TARGET = 'docs/phase3_rom_targets/member_shortening_v1.target_contract.json'
ADMISSION = 'docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json'
DOMAIN = 'docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json'
DESIGN_POLICY = 'config/phase3_diversified_doe.toml'
# These are the approved v1 target's authority identities, not mutable atlas pins.
TARGET_PINS = {
    TARGET: 'b8fcf7519e1fe805f5093b9f3a0d01f53b64ba705b118e4d271677895e47a2bf',
    ADMISSION: '5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11',
    DOMAIN: '8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6',
    DESIGN_POLICY: '6d0e45c109b1ba0a279ec0f06467ea91392760171b9a91bf0467d763896108d9',
}
# Exact recorded Windows worktree source bytes from the frozen handoff.
# Do not normalize line endings to make a source pin pass.
CODE_PINS = {
    'src/threadrom/factory/rom_dataset_holdout_protection.py': '7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2',
    'src/threadrom/factory/rom_dataset_input_resolution.py': '988b076f408800336c43bb3009b40db8bd4a76709c84d299da401fc3c0597284',
    'src/threadrom/factory/rom_dataset_applicability.py': '7ae9aaafe2efa8ebcca4cd7ec3dafe19fef7f7e1224a82593f87334e8d401d82',
    'src/threadrom/factory/rom_dataset_admission.py': '3e5ae43faeb676d399e5cb99233aa71582ff2cbf67ff81eb37c3ed124ec82d13',
}
KIND = 'DIVERSIFIED_FULL_PHYSICS_ACCEPTED'
FIELD = 'physics_result_evidence.deformation_state.member_shortening_mm'


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, ensure_ascii=True) + '\n').encode('ascii')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def _object(pairs):
    out = {}
    for key, value in pairs:
        _require(key not in out, 'Duplicate JSON key')
        out[key] = value
    return out


def _constant(value):
    raise ValueError('Nonfinite JSON constant')


def _checked_json(root, relative, sha):
    _require(_digest(sha), 'Invalid source pin')
    raw = _file(root, relative).read_bytes()
    _require(digest(raw) == sha, 'Source SHA mismatch')
    obj = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_object, parse_constant=_constant)
    _require(isinstance(obj, dict), 'Expected JSON object')
    return obj


def _nonblank(x):
    return isinstance(x, str) and bool(x) and x == x.strip()


def _finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def _ident(row):
    return tuple(row[k] for k in ('case_id', 'case_hash', 'case_run_id'))


class _IncompleteAssessmentIdentity(Exception):
    """The verified certificate is outside this cached response adapter's scope."""


def _bind_certificate(row, entry, cert):
    """Versioned adapter for the existing M5H full-physics certificate family.

    13 checks and 20 increments are this historical acceptance contract, not
    global gateway constraints. New acceptance families need their own adapter.
    """
    _require(cert.get('holdout_access_authorized') is False, 'Certificate scope mismatch')
    _require(cert.get('schema') == CERTIFICATE_SCHEMA and cert.get('record_status') == 'FINAL'
             and cert.get('disposition') == entry.get('disposition') == CERTIFICATE_DISPOSITION,
             'Certificate not final and accepted')
    _require(_ident(cert) == _ident(row), 'Certificate case identity mismatch')
    run, trial = entry['accepted_run_id'], cert.get('trial_index')
    _require(_nonblank(run) and type(trial) is int and trial > 0 and cert.get('run_id') == run
             and run == f"{row['case_run_id']}_cal_{trial:02d}", 'Accepted execution identity mismatch')
    ass = cert['assessment']
    _require(isinstance(ass, dict), 'Invalid assessment object')
    # The original certificate producer accepts assessments that do not repeat
    # the outer identity. Do not synthesize missing fields from the envelope:
    # this cached-response adapter requires the independent nested binding.
    expected_identity = {k: row[k] for k in ('case_id', 'case_hash', 'case_run_id')}
    expected_identity.update(run_id=run, trial_index=trial, record_status='FINAL')
    for key, expected in expected_identity.items():
        if key in ass:
            _require(type(ass[key]) is type(expected) and ass[key] == expected,
                     'Assessment identity mismatch')
    if any(key not in ass for key in expected_identity):
        raise _IncompleteAssessmentIdentity('Nested assessment identity incomplete')
    _require(all(ass.get(k) is True for k in ('calibration_accepted', 'full_physics_accepted',
             'full_physics_passed', 'all_hard_gates_passed')), 'Physics acceptance not established')
    checks = ass['physics_checks']
    _require(isinstance(checks, list) and all(isinstance(x, dict) for x in checks), 'Invalid physics checks')
    hard = [x for x in checks if x.get('kind') == 'hard_gate']
    _require(len(hard) == 13 and all(_nonblank(x.get('name')) and x.get('passed') is True for x in hard)
             and len({x['name'] for x in hard}) == 13 and ass.get('hard_gate_count') == ass.get('hard_gates_passed') == 13,
             'Full-physics gate mismatch')
    result = ass['physics_result_evidence']
    _require(ass.get('accepted_increment_count') == 20 and isinstance(result.get('accepted_increments'), list)
             and len(result['accepted_increments']) == 20, 'Accepted history mismatch')
    _require(result.get('extraction_policy_id') == 'complete_joint_semantic_results_v1'
             and type(result.get('return_code')) is int and result['return_code'] == 0, 'Extraction policy or solver result mismatch')
    deform = result['deformation_state']
    y, head, nut = (deform[k] for k in ('member_shortening_mm', 'head_bearing_mean_uz_mm', 'nut_bearing_mean_uz_mm'))
    _require(all(_finite(x) for x in (y, head, nut)) and y != 0 and math.isclose(y, head-nut, rel_tol=1e-10, abs_tol=1e-12),
             'Signed target formula mismatch')
    return run, trial, y


def _inputs(root, row, atlas_sha, design_sha):
    original = row.get('engineering_inputs')
    _require(isinstance(original, dict), 'Invalid atlas inputs')
    if original.get('configuration_status') == 'NEW_CAMPAIGN_INPUT_ADAPTER_REQUIRED':
        _require(all(original.get(k) is None for k in CANONICAL_DA04_FIELDS), 'Conflicting unresolved atlas inputs')
        resolved = resolve_rom_engineering_inputs(repo_root=root, case_id=row['case_id'], expected_case_hash=row['case_hash'])
        _require((resolved.case_id, resolved.case_hash) == _ident(row)[:2] and resolved.policy_sha256 == design_sha,
                 'Resolved input authority mismatch')
        _require(_digest(resolved.source_sha256) and _sha(_file(root, resolved.source_relative_path)) == resolved.source_sha256,
                 'Resolved input source drift')
        values = resolved.engineering_inputs
        provenance = {'kind': resolved.source_kind, 'path': resolved.source_relative_path,
                      'sha256': resolved.source_sha256, 'policy_sha256': design_sha,
                      'campaign_coordinates': list(resolved.normalized_coordinates), 'basis': 'DERIVED_PHYSICAL_COORDINATES'}
    else:
        values = original
        provenance = {'kind': 'PINNED_ATLAS_INPUTS', 'path': ATLAS, 'sha256': atlas_sha,
                      'basis': 'NATIVE_OR_DERIVED_PHYSICAL_COORDINATES'}
    out = {}
    for field in CANONICAL_DA04_FIELDS:
        v = values.get(field)
        _require(_nonblank(v) if field.endswith('_id') or field == 'thread_designation' else _finite(v), 'Invalid canonical engineering input')
        out[field] = v
    if provenance['kind'] == 'PINNED_ATLAS_INPUTS' and values.get('normalized_coordinates') is not None:
        coords = values['normalized_coordinates']
        _require(isinstance(coords, (list, tuple)) and len(coords) == 3 and all(_finite(v) for v in coords), 'Invalid physical coordinates')
        out['normalized_coordinates'] = list(coords)
    # The recovered campaign coordinates are not DA10 physical coordinates (M5G v1.1).
    return out, provenance


@dataclass(frozen=True)
class ObservationBatch:
    """Private canonical bytes; never send these rows to logs or the UI."""
    payload: bytes = field(repr=False)
    sha256: str
    counts: tuple[tuple[str, int], ...]
    observation_count: int
    training_authorized: bool = False
    dataset_admission_authorized: bool = False


def _collect(root, *, atlas_sha, policy_sha, pins, case_scope=None):
    """Internal shared engine; production entry uses frozen target pins below."""
    root = Path(root).resolve(strict=True)
    atlas = _checked_json(root, ATLAS, atlas_sha)
    _require(_digest(policy_sha) and _sha(_file(root, POLICY)) == policy_sha, 'Policy SHA mismatch')
    target = _checked_json(root, TARGET, pins[TARGET])
    admission = _checked_json(root, ADMISSION, pins[ADMISSION])
    domain = _checked_json(root, DOMAIN, pins[DOMAIN])
    _require(_sha(_file(root, DESIGN_POLICY)) == pins[DESIGN_POLICY], 'Design policy SHA mismatch')
    _require(target['target']['source_field'] == FIELD, 'Unexpected target binding')
    extractor = target['extraction']['implementation']
    _require(_digest(extractor['sha256']) and _sha(_file(root, extractor['path'])) == extractor['sha256'], 'Target extractor SHA mismatch')
    required = admission['canonical_sample_schema']['engineering_inputs']['minimum_semantic_fields']
    _require(isinstance(required, list) and set(required) == set(CANONICAL_DA04_FIELDS) and len(required) == len(set(required)), 'Unexpected DA04 field contract')
    _require(atlas.get('schema_version') == 1 and atlas.get('atlas_name') == 'threadrom_phase3_accepted_fem_evidence'
             and atlas.get('governing_c01_policy_sha256') == policy_sha, 'Unexpected atlas authority')
    cases = atlas['cases']
    _require(isinstance(cases, list) and atlas.get('distinct_case_count') == len(cases), 'Atlas population mismatch')
    ids, hashes, index = set(), set(), {}
    for row in cases:
        cid, chash, case_run = _ident(row)
        _require(_nonblank(cid) and _digest(chash) and _nonblank(case_run) and cid not in ids and chash not in hashes, 'Invalid or ambiguous atlas identity')
        ids.add(cid); hashes.add(chash); index[(cid, chash)] = row
    if case_scope is not None:
        _require(isinstance(case_scope, tuple) and len(set(case_scope)) == len(case_scope) and all(x in index for x in case_scope), 'Unregistered or duplicate completion identity')
        cases = [index[x] for x in case_scope]
    rows, counts = [], Counter()
    for row in sorted(cases, key=lambda x: x['case_hash']):
        if row.get('dataset_partition') is not None:
            counts['UNAVAILABLE_FOR_RESEARCH'] += 1; continue
        clearance = evaluate_member_shortening_holdout_protection(repo_root=root, expected_atlas_sha256=atlas_sha,
                     expected_policy_sha256=policy_sha, case_id=row['case_id'], case_hash=row['case_hash'])
        if clearance is not HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED:
            counts['UNAVAILABLE_FOR_RESEARCH'] += 1; continue
        primary = [e for e in row['evidence'] if e.get('path') == row.get('primary_evidence_path')]
        _require(len(primary) == 1, 'Missing or ambiguous primary evidence')
        entry = primary[0]
        if entry.get('kind') != KIND:
            counts['CERTIFICATE_ADAPTER_REQUIRED'] += 1; continue
        try:
            values, provenance = _inputs(root, row, atlas_sha, pins[DESIGN_POLICY])
        except RomDatasetInputResolutionError:
            counts['INPUT_AUTHORITY_UNAVAILABLE'] += 1; continue
        app = evaluate_rom_case_applicability(engineering_inputs=values, supported_domain=domain)
        if app.decision is not ApplicabilityDecision.PASS:
            counts['DA10_' + app.decision.value] += 1; continue
        path = entry['path']
        _require(isinstance(path, str) and path.startswith(('simulations/staging/', 'simulations/archive/')), 'Evidence outside governed roots')
        cert = _checked_json(root, path, entry['sha256'])
        try:
            run, trial, y = _bind_certificate(row, entry, cert)
        except _IncompleteAssessmentIdentity:
            # Deliberate case-local deferral, only after DA11, DA10, the
            # certificate digest and outer execution identity have passed.
            # All other integrity failures still abort the batch.
            counts['DEFERRED_INCOMPLETE_ASSESSMENT_IDENTITY'] += 1
            continue
        # Verify the original solver manifest without re-reading large DAT/FRD files.
        manifest_rel = str(Path(path).parent / 'fem_run_manifest.json').replace('\\', '/')
        manifest_sha = cert['artifact_sha256']['manifest']
        manifest = _checked_json(root, manifest_rel, manifest_sha)
        _require(manifest.get('run_id') == run and manifest.get('case_hash') == row['case_hash']
                 and manifest.get('disposition') == 'succeeded' and type(manifest.get('return_code')) is int
                 and manifest['return_code'] == 0 and manifest.get('job_finished') is True, 'Solver manifest mismatch')
        # DA08 is deliberately unresolved here; this is cached evidence, not a raw numerical replay.
        readiness = evaluate_member_shortening_post_target_admission(
            atlas_case={**row, 'engineering_inputs': {**values, 'configuration_status': 'RESOLVED'}},
            required_engineering_input_fields=tuple(required), target_binding_valid=True, case_identity_valid=True,
            execution_identity_valid=True, physics_acceptance_valid=True, target_extraction_valid=True, target_value_mm=y,
            numerical_certification_passed=None, provenance_valid=True, applicability_passed=True,
            opaque_holdout_oracle_available=True, opaque_holdout_membership_cleared=True, partition_unassigned=True)
        _require(readiness.decision is AdmissionDecision.DEFERRED and
                 all(g.state is (AdmissionGateState.DEFERRED if g.gate_id == 'DA08_NUMERICAL_CERTIFICATION' else AdmissionGateState.PASS)
                     for g in readiness.gates), 'Unexpected cached-candidate gate result')
        identity = {'case_hash': row['case_hash'], 'target_id': 'member_shortening_v1', 'run_id': run, 'trial_index': trial}
        rows.append({**identity, 'observation_id': digest(canonical(identity)), 'case_id': row['case_id'],
                     'case_run_id': row['case_run_id'], 'engineering_inputs': values, 'input_source': provenance,
                     'target': {'value': y, 'unit': 'mm', 'source_field': 'assessment.' + FIELD},
                     'source': {'path': path, 'sha256': entry['sha256'], 'kind': KIND},
                     'manifest_source': {'path': manifest_rel, 'sha256': manifest_sha},
                     'gates': {g.gate_id: g.state.value for g in readiness.gates},
                     'status': 'QUARANTINED_CACHED_OBSERVATION_NOT_ADMITTED'})
        counts['QUARANTINED_CACHED_OBSERVATION'] += 1
    _require(sum(counts.values()) == len(cases), 'Incomplete intake accounting')
    for path, sha in {**pins, ATLAS: atlas_sha, POLICY: policy_sha, extractor['path']: extractor['sha256']}.items():
        _require(_sha(_file(root, path)) == sha, 'Authority changed during intake')
    # Recheck source bytes before handing off any observations.
    for row in rows:
        for source in (row['source'], row['input_source'], row['manifest_source']):
            _require(_sha(_file(root, source['path'])) == source['sha256'], 'Observation source changed during intake')
    payload = canonical({'schema': 'threadrom.engineering.observation_batch.v1', 'status': 'QUARANTINED_NOT_ADMITTED',
                         'authority_pins': {**pins, ATLAS: atlas_sha, POLICY: policy_sha, extractor['path']: extractor['sha256']},
                         'counts': dict(counts), 'rows': rows, 'training_authorized': False,
                         'dataset_admission_authorized': False})
    return ObservationBatch(payload, digest(payload), tuple(sorted(counts.items())), len(rows))


def collect_registered_observations(*, repo_root: Path, expected_atlas_sha256: str,
                                    expected_policy_sha256: str, case_scope: tuple[tuple[str, str], ...] | None = None):
    """Read only. A producer may supply an exact completed-case scope, or review the atlas.

    Caller must provide trusted current atlas and DA11 policy pins. This adapter does
    not authorize the inputs, publish labels, admit data, or invoke the solver.
    """
    root = Path(repo_root).resolve(strict=True)
    import sys
    for relative, expected in CODE_PINS.items():
        path = _file(root, relative)
        name = relative.removeprefix('src/').removesuffix('.py').replace('/', '.')
        _require(_sha(path) == expected and Path(sys.modules[name].__file__).resolve() == path,
                 'Admission dependency source identity drift: ' + relative)
    return _collect(root, atlas_sha=expected_atlas_sha256, policy_sha=expected_policy_sha256,
                    pins={**TARGET_PINS, **CODE_PINS}, case_scope=case_scope)
