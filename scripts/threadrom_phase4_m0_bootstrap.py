from pathlib import Path
import hashlib, json, os

ROOT = Path(os.environ.get('THREADROM_ROOT', r'D:\ThreadROM'))
PINS = {
    'Phase 3 handoff': ('docs/phase3_rom_dataset_admission/phase3_evidence_boundary_and_phase4_handoff_v1.json', 'b8b1bc4c469e703129355702fb33c78d14889a8c6e35501b8b11f2939e5410e4'),
    'Frozen DA08 cohort review': ('simulations/staging/phase3_da08_numerical_diagnostics/da08_11_cohort_disposition_review_v1.json', '5593852bdfd64640a5fdbe53244befa2188fc48bc2d99d6cf5ac2d8249364d07'),
    'Frozen ROM admission contract': ('docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json', '5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11'),
}

def require(ok: bool, why: str) -> None:
    if not ok:
        raise RuntimeError('STOP: ' + why)

def sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()

print('=' * 76)
print('THREADROM / PHASE 4 / M0: UNTRAINED FAIL-CLOSED ROM GATEWAY')
print('NO TRAINING - NO SOLVER - NO ADMISSION - NO CERTIFICATION')
print('=' * 76)
require((ROOT / 'src/threadrom').is_dir(), 'Source package missing')
for name, (relative, expected) in PINS.items():
    path = ROOT / relative
    require(path.is_file(), f'{name} missing')
    content = path.read_bytes()
    require(sha(content) == expected, f'{name} SHA256 drift')
    json.loads(content)
    print(f'PASS: {name} pinned')

files = {
'src/threadrom/rom_v1/__init__.py': '''"""ThreadROM v1 ROM gateway; untrained by default."""

from .gateway import (
    MemberShorteningRequest,
    MemberShorteningResponse,
    PredictionStatus,
    predict_member_shortening,
)

__all__ = [
    "MemberShorteningRequest",
    "MemberShorteningResponse",
    "PredictionStatus",
    "predict_member_shortening",
]
''',
'src/threadrom/rom_v1/gateway.py': '''"""Phase 4 inference gateway, fail-closed until formal dataset/model authority.

This module deliberately has no model loader, training path, or FEM dispatcher.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Mapping


class PredictionStatus(str, Enum):
    BLOCKED_NO_AUTHORIZED_MODEL = "BLOCKED_NO_AUTHORIZED_MODEL"


@dataclass(frozen=True, slots=True)
class MemberShorteningRequest:
    thread_designation: str
    member_material_id: str
    engineering_inputs: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class MemberShorteningResponse:
    status: PredictionStatus
    member_shortening_mm: float | None
    relative_error_bound: float | None
    model_sha256: str | None
    reason: str
    fem_executed: bool


def predict_member_shortening(
    request: MemberShorteningRequest,
) -> MemberShorteningResponse:
    """Deny every prediction until separately certified ROM infrastructure exists.

    No user-supplied flag can grant authority. Never starts a FEM solve.
    """
    if not isinstance(request, MemberShorteningRequest):
        raise TypeError("request must be a MemberShorteningRequest")
    return MemberShorteningResponse(
        status=PredictionStatus.BLOCKED_NO_AUTHORIZED_MODEL,
        member_shortening_mm=None,
        relative_error_bound=None,
        model_sha256=None,
        reason="DA08_FORMAL_CERTIFICATION_AND_ROM_DATASET_ADMISSION_PENDING",
        fem_executed=False,
    )
''',
'tests/test_phase4_member_shortening_gateway.py': '''"""Phase 4 M0 fail-closed runtime tests (no FEM, no dataset I/O)."""

import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_v1 import (
    MemberShorteningRequest,
    PredictionStatus,
    predict_member_shortening,
)


class TestPhase4RomGateway(unittest.TestCase):
    def test_no_prediction_for_untrained_gateway(self):
        for designation, material in [
            ("M12x1.75", "member_aluminium_en_aw_6082_t6"),
            ("M12x1.75", "steel_member"),
            ("M8x1.25", "steel_member"),
        ]:
            with self.subTest(designation=designation, material=material):
                response = predict_member_shortening(
                    MemberShorteningRequest(
                        thread_designation=designation,
                        member_material_id=material,
                        engineering_inputs={"dummy_untrusted_input": 1},
                    )
                )
                self.assertEqual(
                    response.status, PredictionStatus.BLOCKED_NO_AUTHORIZED_MODEL
                )
                self.assertIsNone(response.member_shortening_mm)
                self.assertIsNone(response.relative_error_bound)
                self.assertIsNone(response.model_sha256)
                self.assertFalse(response.fem_executed)

    def test_inputs_cannot_override_authorization(self):
        response = predict_member_shortening(
            MemberShorteningRequest(
                "M12x1.75",
                "steel_member",
                {"certified": True, "admitted": True, "force_fem": True},
            )
        )
        self.assertEqual(
            response.reason,
            "DA08_FORMAL_CERTIFICATION_AND_ROM_DATASET_ADMISSION_PENDING",
        )
        self.assertIsNone(response.member_shortening_mm)
        self.assertFalse(response.fem_executed)

    def test_invalid_request_rejected(self):
        with self.assertRaises(TypeError):
            predict_member_shortening(None)

    def test_response_is_immutable(self):
        response = predict_member_shortening(
            MemberShorteningRequest("M12x1.75", "steel_member", {})
        )
        with self.assertRaises(FrozenInstanceError):
            response.member_shortening_mm = 42.0


if __name__ == "__main__":
    unittest.main()
''',
'docs/phase4/PHASE4_KICKOFF.md': '''# ThreadROM — Phase 4 / M0: Governed ROM gateway

## Phase 3 input boundary

The Phase 3 **execution, diagnostics, cohort review, and evidence handoff are complete**. This is **not** full contractual ROM dataset admission. Frozen DA08 evidence: 19/19 diagnostics; 11/11 cohorts; two formal-certification candidates (C05/S10 and C07/S13), two rejected cohorts and seven deferred cohorts. There are **zero** newly authorized training admissions.

## Phase 4 objective

Deliver the first **bounded** `member_shortening_v1` surrogate. Predict only inside a separately certified applicability domain, expose calibrated uncertainty/error, and route unsupported requests to a governed FEM-authorization boundary rather than making up a prediction. Do not claim universal industrial applicability.

## Phase 4 milestones

- **M0 — this change:** typed fail-closed prediction gateway with unit tests; no model/training/solver access.
- **M1 — data authority:** resolve formal DA08 target-specific certification, DA09 lineage, DA10 applicability, DA11 holdout protection and DA12 independent partition boundaries. Create the first admitted sample population using existing governance. This milestone is **not** completed by M0.
- **M2 — training contract:** lock canonical features, target units, preprocessing, leakage-free grouped splits and versioned dataset lineage.
- **M3 — baseline ROM:** build and compare at least a simple interpretable baseline and a nonlinear candidate, with reproducible model manifests.
- **M4 — engineering acceptance:** independent held-out performance, error/uncertainty calibration, coverage and conservative reject-to-FEM policy.
- **M5 — guarded factory integration:** route to the already implemented adaptive FEM factory only through its existing explicit authorization workflow; no implicit solver launch.
- **M6 — v1 demonstration:** deterministic predictions, provenance and traceable acceptance/rejection over the documented bounded domain.

**Non-negotiables:** Existing Phase 3 source evidence is immutable. No new FEM solves for M0. No training on unadmitted data or blind holdouts. No numerical certification inferred from diagnostic SUPPORT. No hidden extrapolation, auto solver or unauthorized data release.
''',
}

print('\n=== PRE-FLIGHT ALL DESTINATIONS (NO OVERWRITE) ===')
for rel, contents in files.items():
    path = ROOT / rel
    expected_bytes = contents.encode('utf-8')
    if path.exists():
        require(path.is_file(), f'{rel} exists and is not a file')
        require(path.read_bytes() == expected_bytes, f'{rel} exists with different content; refusing overwrite')
        print('VERIFIED EXISTING:', rel)
    else:
        print('READY TO CREATE:', rel)

print('\n=== WRITE PHASE 4 M0 FOUNDATION ===')
for rel, contents in files.items():
    path = ROOT / rel
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(contents.encode('utf-8'))
        action = 'CREATED'
    else:
        action = 'VERIFIED EXISTING'
    require(path.read_bytes() == contents.encode('utf-8'), f'{rel} post-write mismatch')
    print(f'{action}: {rel} | SHA256 {sha(path.read_bytes())}')

for name, (rel, expected) in PINS.items():
    require(sha((ROOT / rel).read_bytes()) == expected, f'{name} modified')

print('\nPHASE 4 M0 FILES READY; run the isolated unit tests next.')
