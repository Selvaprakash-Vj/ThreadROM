"""Phase 4 M1A contract tests; synthetic input only, no FEM I/O."""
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
