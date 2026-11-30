"""Write-once Phase 4 M1A candidate-dataset quarantine contract.

This installer produces a pure Python library and tests. It extracts no FEM
results and does not authorize or admit dataset samples.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get('THREADROM_ROOT', r'D:\ThreadROM'))
PINS = {
    'Phase 3 handoff': ('docs/phase3_rom_dataset_admission/phase3_evidence_boundary_and_phase4_handoff_v1.json', 'b8b1bc4c469e703129355702fb33c78d14889a8c6e35501b8b11f2939e5410e4'),
    'DA08 cohort review': ('simulations/staging/phase3_da08_numerical_diagnostics/da08_11_cohort_disposition_review_v1.json', '5593852bdfd64640a5fdbe53244befa2188fc48bc2d99d6cf5ac2d8249364d07'),
    'ROM admission contract': ('docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json', '5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11'),
    'M0 gateway': ('src/threadrom/rom_v1/gateway.py', '902d98451af89fcc637b3dbf60a4be160c5cc97b70b48ebd44584ae3d59d26b1'),
    'M0 tests': ('tests/test_phase4_member_shortening_gateway.py', '9b4774f7aad2e869cdfd82b2717e0c36ac21028d296c339806f658a521b5b754'),
}

FILES = {
'src/threadrom/rom_v1/dataset_boundary.py': '''"""Member-shortening v1 data *quarantine* boundary (Phase 4 M1A).

This module validates and deterministically fingerprints candidate data shapes.
It does not read real FEM results, issue admission decisions, clear holdouts,
assign training partitions, or grant training/model authority.

All snapshots remain quarantined even when their structure is valid. An
independent, governed DA01-DA12 admission issuer is still required.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from numbers import Real
from typing import Mapping

TARGET = "member_shortening_v1"
SNAPSHOT_SCHEMA = "threadrom.rom_v1.quarantined_candidate_snapshot.v1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class DatasetBoundaryError(ValueError):
    """Malformed candidate evidence; no dataset content accepted."""


class DatasetNotAuthorized(RuntimeError):
    """No approved admission authority available for model training."""


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise DatasetBoundaryError(f"{field} must be a nonempty trimmed string")
    return value


def _sha(value: object, field: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise DatasetBoundaryError(f"{field} must be lowercase SHA256")
    return value


def _real(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise DatasetBoundaryError(f"{field} must be a finite real number")
    converted = float(value)
    if not math.isfinite(converted):
        raise DatasetBoundaryError(f"{field} must be finite")
    return converted


def _json_sha(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class CandidateSample:
    sample_id: str
    case_id: str
    case_hash: str
    case_run_id: str
    accepted_run_id: str
    trial_index: int
    thread_designation: str
    member_material_id: str
    target_value_mm: float
    numeric_features: tuple[tuple[str, float], ...]
    target_contract_sha256: str
    source_evidence_sha256: str

    @property
    def target_id(self) -> str:
        return TARGET


@dataclass(frozen=True, slots=True)
class QuarantinedSnapshot:
    schema: str
    samples: tuple[CandidateSample, ...]
    feature_columns: tuple[str, ...]
    fingerprint_sha256: str
    status: str = "QUARANTINED_NOT_ADMITTED"
    admitted: bool = False
    partitions_assigned: bool = False
    training_allowed: bool = False


def normalize_candidate(source: Mapping[str, object]) -> CandidateSample:
    """Validate only data shape and reproducible identity, *not* its authority."""
    if not isinstance(source, Mapping):
        raise DatasetBoundaryError("candidate must be a mapping")

    allowed = {
        "case_id", "case_hash", "case_run_id", "accepted_run_id",
        "trial_index", "thread_designation", "member_material_id",
        "target_value_mm", "numeric_features", "target_contract_sha256",
        "source_evidence_sha256",
    }
    if set(source) != allowed:
        missing, extra = sorted(allowed - set(source)), sorted(set(source) - allowed)
        raise DatasetBoundaryError(f"candidate fields drift; missing={missing} extra={extra}")

    case_id = _text(source["case_id"], "case_id")
    case_hash = _sha(source["case_hash"], "case_hash")
    case_run_id = _text(source["case_run_id"], "case_run_id")
    accepted_run_id = _text(source["accepted_run_id"], "accepted_run_id")
    trial_index = source["trial_index"]
    if type(trial_index) is not int or trial_index < 1:
        raise DatasetBoundaryError("trial_index must be a positive integer")
    thread = _text(source["thread_designation"], "thread_designation")
    material = _text(source["member_material_id"], "member_material_id")
    target = _real(source["target_value_mm"], "target_value_mm")
    if target == 0.0:
        raise DatasetBoundaryError("target_value_mm must be nonzero")
    target_sha = _sha(source["target_contract_sha256"], "target_contract_sha256")
    source_sha = _sha(source["source_evidence_sha256"], "source_evidence_sha256")

    numeric_features = source["numeric_features"]
    if not isinstance(numeric_features, Mapping) or not numeric_features:
        raise DatasetBoundaryError("numeric_features must be a nonempty mapping")
    features = []
    for key, value in numeric_features.items():
        feature_name = _text(key, "feature name")
        features.append((feature_name, _real(value, f"feature {feature_name}")))
    features.sort(key=lambda pair: pair[0])

    sample_id = _json_sha({
        "case_hash": case_hash,
        "accepted_run_id": accepted_run_id,
        "trial_index": trial_index,
        "target_contract_sha256": target_sha,
        "source_evidence_sha256": source_sha,
    })
    return CandidateSample(
        sample_id=sample_id, case_id=case_id, case_hash=case_hash,
        case_run_id=case_run_id, accepted_run_id=accepted_run_id,
        trial_index=trial_index, thread_designation=thread,
        member_material_id=material, target_value_mm=target,
        numeric_features=tuple(features),
        target_contract_sha256=target_sha,
        source_evidence_sha256=source_sha,
    )


def prepare_quarantined_snapshot(
    candidates: tuple[Mapping[str, object], ...] | list[Mapping[str, object]],
) -> QuarantinedSnapshot:
    """Produce an immutable, order-independent *non-admitted* snapshot."""
    if not isinstance(candidates, (tuple, list)) or not candidates:
        raise DatasetBoundaryError("candidates must be a nonempty list/tuple")
    samples = tuple(sorted(
        (normalize_candidate(row) for row in candidates),
        key=lambda row: row.sample_id,
    ))
    ids = [s.sample_id for s in samples]
    if len(ids) != len(set(ids)):
        raise DatasetBoundaryError("duplicate sample identity")
    case_hashes = [s.case_hash for s in samples]
    if len(case_hashes) != len(set(case_hashes)):
        raise DatasetBoundaryError("same source case appears more than once")
    columns = tuple(name for name, _ in samples[0].numeric_features)
    if any(tuple(n for n, _ in s.numeric_features) != columns for s in samples):
        raise DatasetBoundaryError("feature schema mismatch across candidates")
    fingerprint = _json_sha({
        "schema": SNAPSHOT_SCHEMA,
        "samples": [
            {
                "sample_id": s.sample_id,
                "case_id": s.case_id,
                "case_hash": s.case_hash,
                "case_run_id": s.case_run_id,
                "accepted_run_id": s.accepted_run_id,
                "trial_index": s.trial_index,
                "thread_designation": s.thread_designation,
                "member_material_id": s.member_material_id,
                "target_value_mm": s.target_value_mm,
                "numeric_features": s.numeric_features,
                "target_contract_sha256": s.target_contract_sha256,
                "source_evidence_sha256": s.source_evidence_sha256,
            } for s in samples
        ],
    })
    return QuarantinedSnapshot(
        schema=SNAPSHOT_SCHEMA,
        samples=samples,
        feature_columns=columns,
        fingerprint_sha256=fingerprint,
    )


def require_training_authority(snapshot: QuarantinedSnapshot) -> None:
    """Intentionally deny release; DA01-DA12 issuer is not implemented here."""
    if not isinstance(snapshot, QuarantinedSnapshot):
        raise TypeError("snapshot must be a QuarantinedSnapshot")
    raise DatasetNotAuthorized(
        "FORMAL_DA08_CERTIFICATION_AND_DA01_DA12_ADMISSION_REQUIRED"
    )
''',
'tests/test_phase4_member_shortening_dataset_boundary.py': '''"""Phase 4 M1A contract tests; synthetic input only, no FEM I/O."""
import copy
import math
import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_v1.dataset_boundary import (
    DatasetBoundaryError,
    DatasetNotAuthorized,
    normalize_candidate,
    prepare_quarantined_snapshot,
    require_training_authority,
)


def candidate(index=1):
    return {
        "case_id": f"SYNTHETIC-{index}",
        "case_hash": f"{index:064x}",
        "case_run_id": f"synthetic_case_{index}",
        "accepted_run_id": f"synthetic_run_{index}",
        "trial_index": 1,
        "thread_designation": "M12x1.75",
        "member_material_id": "synthetic_material",
        "target_value_mm": -0.01 * index,
        "numeric_features": {"preload_n": 10000.0, "grip_mm": 20.0},
        "target_contract_sha256": "a" * 64,
        "source_evidence_sha256": f"{index + 100:064x}",
    }


class TestPhase4DatasetBoundary(unittest.TestCase):
    def test_schema_normalization_and_identity(self):
        row = normalize_candidate(candidate())
        self.assertEqual(row.target_id, "member_shortening_v1")
        self.assertEqual(tuple(n for n, _ in row.numeric_features), ("grip_mm", "preload_n"))
        self.assertEqual(len(row.sample_id), 64)

    def test_order_independent_snapshot(self):
        first = prepare_quarantined_snapshot([candidate(1), candidate(2)])
        second = prepare_quarantined_snapshot([candidate(2), candidate(1)])
        self.assertEqual(first.fingerprint_sha256, second.fingerprint_sha256)
        self.assertEqual(first.samples, second.samples)
        self.assertFalse(first.admitted)
        self.assertFalse(first.training_allowed)
        self.assertFalse(first.partitions_assigned)
        self.assertEqual(first.status, "QUARANTINED_NOT_ADMITTED")

    def test_duplicate_id_denied(self):
        with self.assertRaises(DatasetBoundaryError):
            prepare_quarantined_snapshot([candidate(), candidate()])

    def test_duplicate_case_denied_even_distinct_trial(self):
        other = candidate()
        other["trial_index"] = 2
        with self.assertRaises(DatasetBoundaryError):
            prepare_quarantined_snapshot([candidate(), other])

    def test_schema_mismatch_denied(self):
        other = candidate(2)
        other["numeric_features"] = {"preload_n": 10000.0, "width_mm": 15.0}
        with self.assertRaises(DatasetBoundaryError):
            prepare_quarantined_snapshot([candidate(), other])

    def test_nonfinite_and_zero_targets_denied(self):
        for bad in (0, math.nan, math.inf, -math.inf, True):
            with self.subTest(bad=bad):
                row = candidate()
                row["target_value_mm"] = bad
                with self.assertRaises(DatasetBoundaryError):
                    normalize_candidate(row)

    def test_feature_metadata_and_hashes_denied(self):
        mutations = (
            ("numeric_features", {"preload_n": True}),
            ("numeric_features", {"preload_n": float("nan")}),
            ("case_hash", "FAKE"),
            ("target_contract_sha256", "A" * 64),
            ("trial_index", True),
        )
        for key, value in mutations:
            with self.subTest(key=key, value=str(value)):
                row = candidate()
                row[key] = value
                with self.assertRaises(DatasetBoundaryError):
                    normalize_candidate(row)

    def test_extra_authorization_flags_denied(self):
        row = candidate()
        row["certified"] = True
        row["holdout_cleared"] = True
        with self.assertRaises(DatasetBoundaryError):
            normalize_candidate(row)

    def test_training_authority_always_denied(self):
        snapshot = prepare_quarantined_snapshot([candidate()])
        with self.assertRaisesRegex(DatasetNotAuthorized, "DA08"):
            require_training_authority(snapshot)
        with self.assertRaises(TypeError):
            require_training_authority(None)

    def test_frozen_output_immutable(self):
        snapshot = prepare_quarantined_snapshot([candidate()])
        with self.assertRaises(FrozenInstanceError):
            snapshot.training_allowed = True
        with self.assertRaises(FrozenInstanceError):
            snapshot.samples[0].target_value_mm = 100


if __name__ == "__main__":
    unittest.main()
''',
'docs/phase4/M1A_DATASET_QUARANTINE_CONTRACT.md': '''# ThreadROM Phase 4 — M1A dataset quarantine contract

## Status

**M1A implemented; Phase 4 M1 dataset authority NOT COMPLETE.** The module `threadrom.rom_v1.dataset_boundary` builds immutable, deterministic candidate snapshots from provided in-memory records, but every snapshot is **QUARANTINED_NOT_ADMITTED**. The production training gateway always denies release.

## Input boundary

- Target: `member_shortening_v1`, unit **mm**; finite, nonzero value, sign not assumed.
- Case, accepted execution, trial and immutable source-evidence SHA identities are required.
- Explicit numeric engineering features are finite, boolean-free and have a consistent named feature schema; canonical feature *semantics* and applicability are not yet certified (M2).
- Duplicate sample identity or source-case identity is refused.
- Order-independent content fingerprint, immutable records, no partition assignments.
- Additional user-provided `certified`/`admitted` flags are refused.
- No FEM/holdout files are read. No source evidence extraction, no solver calls, no model training.

## Non-authorizations

**No candidate row is an admitted ROM dataset sample.** Structural validity does not establish the original evidence authenticity, DA08 numerical certification, DA09 provenance, DA10 applicability or DA11 holdout clearance. No caller can grant admission by supplying a boolean, SHA-shaped string, or a complete record. The future governed admission issuer must verify all DA01–DA12 gates against its own trusted authorities and only then expose an independently approved dataset release.

## Immediate next development

M1B must implement an actual governed **admission bridge**, using the frozen admission contract and approved target-specific certificates. The existing two promising M12 cohorts (S10/S13) remain **formal-review candidates**, not training-authorized examples. Unsupported/rejected regions must remain excluded. Independently governed train/validation/test partitioning follows later; none is created by this module.
''',
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError('STOP: ' + message)


def main() -> None:
    print('=' * 90)
    print('THREADROM / PHASE 4 / M1A: DETERMINISTIC DATASET QUARANTINE BOUNDARY')
    print('NO SOLVER - NO FEM EXTRACTION - NO CERTIFICATION - NO ADMISSION - NO TRAINING')
    print('=' * 90)

    for name, (relative, expected) in PINS.items():
        path = ROOT / relative
        require(path.is_file(), f'{name} missing: {relative}')
        content = path.read_bytes()
        require(sha(content) == expected, f'{name} SHA256 drift')
        if relative.endswith('.json'):
            json.loads(content)
        print(f'PASS: {name} pinned')

    print('\n=== PREFLIGHT NO-OVERWRITE CHECK ===')
    for relative, content in FILES.items():
        path = ROOT / relative
        encoded = content.encode('utf-8')
        if path.exists():
            require(path.is_file(), f'{relative} is not a file')
            require(path.read_bytes() == encoded, f'{relative} differs: refusing overwrite')
            print(f'VERIFIED EXISTING: {relative}')
        else:
            print(f'READY TO CREATE: {relative}')

    print('\n=== INSTALL M1A BOUNDARY + TESTS ===')
    for relative, content in FILES.items():
        path = ROOT / relative
        encoded = content.encode('utf-8')
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as out:
                out.write(encoded)
            action = 'CREATED'
        else:
            action = 'VERIFIED EXISTING'
        require(path.read_bytes() == encoded, f'{relative} post-install mismatch')
        print(f'{action}: {relative} | SHA256 {sha(encoded)}')

    for name, (relative, expected) in PINS.items():
        require(sha((ROOT / relative).read_bytes()) == expected,
                f'{name} mutated while installing M1A')
    print('\nM1A boundary installed. Run the isolated synthetic tests next.')


if __name__ == '__main__':
    main()
