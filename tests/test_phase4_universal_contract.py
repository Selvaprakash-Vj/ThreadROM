"""Synthetic-only tests for target-neutral Phase 4 contracts."""
import math
import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_core import (
    ContractShapeError, FeatureDefinition, TargetRegistry, TargetShape,
    TrainingAuthorityMissing, make_quarantined_dataset,
    normalize_candidate, require_training_release,
)


def shape(target="member_shortening_v1"):
    if target == "member_shortening_v1":
        return TargetShape(
            target, "a" * 64, "mm",
            (FeatureDefinition("preload", "N"), FeatureDefinition("grip", "mm")),
            require_nonzero_target=True,
        )
    return TargetShape(
        "synthetic_temperature_response_v1", "b" * 64, "K",
        (FeatureDefinition("ambient", "K"), FeatureDefinition("pressure", "Pa")),
    )


def row(index=1, spec=None):
    spec = spec or shape()
    feature_units = {x.name: x.unit for x in spec.features}
    return {
        "target_id": spec.target_id,
        "output_unit": spec.output_unit,
        "target_value": 0.0 if spec.target_id.startswith("synthetic") else -0.01 * index,
        "target_contract_sha256": spec.contract_sha256,
        "case_id": f"SYNTHETIC-{index}", "case_hash": f"{index:064x}",
        "case_run_id": f"synth_case_{index}",
        "accepted_run_id": f"synth_run_{index}", "trial_index": 1,
        "context": {"joint_family": "bolted", "thread": "M24x3", "material": "future_alloy"},
        "features": {
            name: {"value": (10.5 + index), "unit": unit}
            for name, unit in feature_units.items()
        },
        "source_evidence_sha256": f"{index + 100:064x}",
    }


class TestUniversalRomContract(unittest.TestCase):
    def test_multiple_targets_no_fixed_material_or_size(self):
        a, b = shape(), shape("synthetic")
        registry = TargetRegistry((a, b))
        self.assertEqual(registry.resolve(a.target_id, a.contract_sha256), a)
        self.assertEqual(registry.resolve(b.target_id, b.contract_sha256), b)
        self.assertEqual(make_quarantined_dataset([row(1, a)], a).output_unit, "mm")
        zero_allowed = make_quarantined_dataset([row(2, b)], b)
        self.assertEqual(zero_allowed.output_unit, "K")
        self.assertEqual(zero_allowed.samples[0].target_value, 0.0)

    def test_order_independent_fingerprint(self):
        spec = shape()
        first = make_quarantined_dataset([row(1, spec), row(2, spec)], spec)
        reverse = make_quarantined_dataset([row(2, spec), row(1, spec)], spec)
        self.assertEqual(first.fingerprint_sha256, reverse.fingerprint_sha256)
        changed = row(1, spec)
        changed["features"]["grip"]["value"] = 999
        self.assertNotEqual(
            first.fingerprint_sha256,
            make_quarantined_dataset([changed, row(2, spec)], spec).fingerprint_sha256,
        )

    def test_duplicate_case_denied(self):
        other = row(1)
        other["trial_index"] = 2
        with self.assertRaises(ContractShapeError):
            make_quarantined_dataset([row(1), other], shape())

    def test_target_identity_and_units_must_match(self):
        spec = shape()
        for key, bad in [("target_id", "other"), ("output_unit", "m"),
                         ("target_contract_sha256", "b" * 64)]:
            with self.subTest(key=key):
                candidate = row()
                candidate[key] = bad
                with self.assertRaises(ContractShapeError):
                    normalize_candidate(candidate, spec)
        mismatch = row()
        mismatch["features"]["grip"]["unit"] = "m"
        with self.assertRaises(ContractShapeError):
            normalize_candidate(mismatch, spec)

    def test_nonfinite_booleans_and_missing_features_denied(self):
        for bad in (math.nan, math.inf, -math.inf, True):
            with self.subTest(bad=bad):
                candidate = row()
                candidate["target_value"] = bad
                with self.assertRaises(ContractShapeError):
                    normalize_candidate(candidate, shape())
        candidate = row()
        candidate["features"].pop("grip")
        with self.assertRaises(ContractShapeError):
            normalize_candidate(candidate, shape())

    def test_target_specific_zero_policy(self):
        candidate = row()
        candidate["target_value"] = 0.0
        with self.assertRaises(ContractShapeError):
            normalize_candidate(candidate, shape())

    def test_authorization_flags_forbidden(self):
        candidate = row()
        candidate["training_allowed"] = True
        with self.assertRaises(ContractShapeError):
            normalize_candidate(candidate, shape())
        candidate = row()
        candidate["context"]["admitted"] = "true"
        with self.assertRaises(ContractShapeError):
            normalize_candidate(candidate, shape())

    def test_registry_rejects_mismatch_and_duplicates(self):
        spec = shape()
        with self.assertRaises(ContractShapeError):
            TargetRegistry((spec, spec))
        with self.assertRaises(ContractShapeError):
            TargetRegistry((spec,)).resolve(spec.target_id, "b" * 64)
        with self.assertRaises(ContractShapeError):
            TargetShape("x", "b" * 64, "mm", (
                FeatureDefinition("a", "N"), FeatureDefinition("a", "N")))

    def test_no_training_possible(self):
        dataset = make_quarantined_dataset([row()], shape())
        self.assertFalse(dataset.admitted)
        self.assertFalse(dataset.training_allowed)
        self.assertFalse(dataset.partitions_assigned)
        with self.assertRaises(TrainingAuthorityMissing):
            require_training_release(dataset)
        with self.assertRaises(TypeError):
            require_training_release(None)

    def test_frozen_records(self):
        dataset = make_quarantined_dataset([row()], shape())
        with self.assertRaises(FrozenInstanceError):
            dataset.training_allowed = True
        with self.assertRaises(FrozenInstanceError):
            dataset.samples[0].target_value = 42.0


if __name__ == "__main__":
    unittest.main()
