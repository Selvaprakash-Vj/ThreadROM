"""Synthetic-only tests; no FEM files, holdouts or data admission."""
import copy
import math
import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_core.features import (
    FeatureContractError, TrainingNotAuthorized,
    compile_feature_contract, encode_quarantined_features,
    require_feature_training_authority,
)


def spec(target="member_shortening_v1"):
    return {
        "schema": "threadrom.rom.feature_contract.v1", "target_id": target,
        "version": "1.0", "features": [
            {"name": "diameter", "kind": "numeric", "unit": "mm", "minimum": 0.01},
            {"name": "preload", "kind": "numeric", "unit": "N", "minimum": 0},
            {"name": "joint_material", "kind": "categorical", "unit": "1",
             "vocabulary": ["custom_alloy_1", "custom_alloy_2", "titanium"]},
        ],
    }


def record(ident="trial-A", diameter=16.0, mat="titanium"):
    return {"row_id": ident, "values": {
        "diameter": {"value": diameter, "unit": "mm"},
        "preload": {"value": 12000.0, "unit": "N"},
        "joint_material": {"value": mat, "unit": "1"},
    }}


class UniversalFeatureM2ATests(unittest.TestCase):
    def test_two_response_targets_same_code(self):
        for target in ("member_shortening_v1", "bolt_stress_v8"):
            c = compile_feature_contract(spec(target))
            matrix = encode_quarantined_features(c, [record()])
            self.assertEqual(matrix.target_id, target)
            self.assertFalse(matrix.training_authorized)

    def test_no_hardcoded_size_or_material(self):
        matrix = encode_quarantined_features(compile_feature_contract(spec()), [
            record("A", 37, "custom_alloy_1"),
            record("B", 4.5, "custom_alloy_2"),
        ])
        self.assertEqual(matrix.row_ids, ("A", "B"))
        self.assertEqual(matrix.values[0][0], 37.0)
        self.assertEqual(matrix.values[1][0], 4.5)

    def test_exact_numeric_and_onehot_columns(self):
        matrix = encode_quarantined_features(compile_feature_contract(spec()), [record()])
        self.assertEqual(matrix.column_names, (
            "diameter[mm]", "preload[N]", "joint_material=custom_alloy_1",
            "joint_material=custom_alloy_2", "joint_material=titanium"))
        self.assertEqual(matrix.values[0], (16.0, 12000.0, 0.0, 0.0, 1.0))

    def test_source_order_irrelevant(self):
        c = compile_feature_contract(spec())
        a = record("A"); b = record("B")
        first = encode_quarantined_features(c, [a, b])
        second = encode_quarantined_features(c, [b, a])
        self.assertEqual(first.sha256, second.sha256)

    def test_feature_contract_fingerprint_deterministic(self):
        a = spec(); b = copy.deepcopy(a)
        b["features"][0] = dict(reversed(list(b["features"][0].items())))
        self.assertEqual(compile_feature_contract(a).sha256,
                         compile_feature_contract(b).sha256)

    def test_duplicate_row_denied(self):
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(compile_feature_contract(spec()), [record(), record()])

    def test_wrong_unit_denied_no_silent_conversion(self):
        row = record(); row["values"]["preload"]["unit"] = "kN"
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(compile_feature_contract(spec()), [row])

    def test_unknown_category_denied(self):
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(compile_feature_contract(spec()), [record(mat="unseen")])

    def test_nonfinite_and_bool_denied(self):
        c = compile_feature_contract(spec())
        for bad in (float("nan"), float("inf"), False):
            with self.subTest(value=str(bad)):
                with self.assertRaises(FeatureContractError):
                    encode_quarantined_features(c, [record(diameter=bad)])

    def test_physical_bounds_denied(self):
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(compile_feature_contract(spec()), [record(diameter=-2)])

    def test_unauthorized_metadata_and_extra_features_denied(self):
        c = compile_feature_contract(spec())
        r = record(); r["admitted"] = True
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(c, [r])
        r = record(); r["values"]["holdout_membership"] = {"value": "secret", "unit": "1"}
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(c, [r])
        s = spec(); s["training_authorized"] = True
        with self.assertRaises(FeatureContractError):
            compile_feature_contract(s)

    def test_frozen_outputs(self):
        c = compile_feature_contract(spec())
        matrix = encode_quarantined_features(c, [record()])
        with self.assertRaises(FrozenInstanceError):
            matrix.training_authorized = True
        with self.assertRaises(FrozenInstanceError):
            c.version = "2.0"

    def test_release_refused(self):
        matrix = encode_quarantined_features(compile_feature_contract(spec()), [record()])
        with self.assertRaises(TrainingNotAuthorized):
            require_feature_training_authority(matrix)

    def test_empty_and_duplicate_fields_denied(self):
        s = spec(); s["features"] = []
        with self.assertRaises(FeatureContractError):
            compile_feature_contract(s)
        s = spec(); s["features"].append(copy.deepcopy(s["features"][0]))
        with self.assertRaises(FeatureContractError):
            compile_feature_contract(s)

    def test_target_value_never_encoded(self):
        c = compile_feature_contract(spec())
        r = record(); r["values"]["member_shortening_mm"] = {"value": 1.0, "unit": "mm"}
        with self.assertRaises(FeatureContractError):
            encode_quarantined_features(c, [r])


if __name__ == "__main__":
    unittest.main()
