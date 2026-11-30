"""M2B synthetic-only tests. Neither FEM artifacts nor holdouts are touched."""
import copy
import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_core.features import (
    FeatureContractError, TrainingNotAuthorized, compile_feature_contract,
)
from threadrom.rom_core.feature_projection import (
    FeatureProjectionError, compile_projection_contract,
    project_canonical_engineering_inputs, require_projection_training_authority,
)


def feature_schema(target="member_shortening_v1"):
    return {"schema": "threadrom.rom.feature_contract.v1", "target_id": target,
            "version": "3.0", "features": [
                {"name": "nominal_diameter", "kind": "numeric", "unit": "mm", "minimum": 0.1},
                {"name": "clamp_preload", "kind": "numeric", "unit": "N", "minimum": 0.0},
                {"name": "member_material", "kind": "categorical", "unit": "1",
                 "vocabulary": ["new_custom_alloy", "steel_variant", "nonmetal"]},
            ]}


def projection_schema(c):
    return {"schema": "threadrom.rom.feature_projection.v1",
            "target_id": c.target_id, "version": "2.1",
            "feature_contract_sha256": c.sha256,
            "bindings": [
                {"feature_name": "nominal_diameter", "source_path": ["bolt", "diameter"]},
                {"feature_name": "clamp_preload", "source_path": ["loading", "preload"]},
                {"feature_name": "member_material", "source_path": ["members", "material"]},
            ]}


def entry(row_id="A", diameter=16.0, material="new_custom_alloy"):
    return {"row_id": row_id, "engineering_inputs": {
        "bolt": {"diameter": {"value": diameter, "unit": "mm"}},
        "loading": {"preload": {"value": 17500.0, "unit": "N"}},
        "members": {"material": {"value": material, "unit": "1"}},
        "joint": {"grip_length": {"value": 32.0, "unit": "mm"}},
    }}


class UniversalProjectionM2BTests(unittest.TestCase):
    def setUp(self):
        self.c = compile_feature_contract(feature_schema())
        self.p = compile_projection_contract(self.c, projection_schema(self.c))

    def test_new_target_uses_identical_implementation(self):
        for target in ("member_shortening_v1", "other_response_v2"):
            c = compile_feature_contract(feature_schema(target))
            p = compile_projection_contract(c, projection_schema(c))
            matrix = project_canonical_engineering_inputs(c, p, [entry()]).feature_matrix
            self.assertEqual(matrix.target_id, target)
            self.assertFalse(matrix.training_authorized)

    def test_multiple_sizes_materials_projection(self):
        rows = [entry("case1", 4.5, "nonmetal"), entry("case2", 42.0, "steel_variant")]
        batch = project_canonical_engineering_inputs(self.c, self.p, rows)
        self.assertEqual(batch.feature_matrix.row_ids, ("case1", "case2"))
        self.assertEqual(batch.feature_matrix.values[0][0], 4.5)
        self.assertEqual(batch.feature_matrix.values[1][0], 42.0)
        self.assertFalse(batch.admission_performed)

    def test_order_independence(self):
        a, b = entry("A"), entry("B", 13.0, "steel_variant")
        first = project_canonical_engineering_inputs(self.c, self.p, [a, b])
        second = project_canonical_engineering_inputs(self.c, self.p, [b, a])
        self.assertEqual(first.fingerprint_sha256, second.fingerprint_sha256)
        self.assertEqual(first.feature_matrix.sha256, second.feature_matrix.sha256)

    def test_projection_binding_order_is_canonical(self):
        raw = projection_schema(self.c)
        swapped = copy.deepcopy(raw)
        swapped["bindings"].reverse()
        self.assertEqual(self.p.sha256, compile_projection_contract(self.c, swapped).sha256)

    def test_wrong_source_unit_denied(self):
        r = entry(); r["engineering_inputs"]["loading"]["preload"]["unit"] = "kN"
        with self.assertRaises(FeatureContractError):
            project_canonical_engineering_inputs(self.c, self.p, [r])

    def test_unbound_source_inputs_permitted_but_not_encoded(self):
        r = entry(); r["engineering_inputs"]["joint"]["extra"] = {"value": 10.0, "unit": "mm"}
        b = project_canonical_engineering_inputs(self.c, self.p, [r])
        self.assertEqual(len(b.feature_matrix.column_names), 5)

    def test_untrusted_source_flags_denied(self):
        r = entry(); r["dataset_admitted"] = True
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])
        r = entry(); r["engineering_inputs"]["authorization"] = {"value": "YES", "unit": "1"}
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])

    def test_target_values_can_never_be_in_source_input_tree(self):
        r = entry(); r["engineering_inputs"]["result"] = {"value": 0.4, "unit": "mm"}
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])
        raw = projection_schema(self.c)
        raw["bindings"][0]["source_path"] = ["target_value"]
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)

    def test_missing_or_nested_value_denied(self):
        r = entry(); del r["engineering_inputs"]["bolt"]["diameter"]
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])
        r = entry(); r["engineering_inputs"]["bolt"]["diameter"] = 11.0
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])

    def test_duplicated_paths_and_features_denied(self):
        raw = projection_schema(self.c)
        raw["bindings"][1]["source_path"] = ["bolt", "diameter"]
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)
        raw = projection_schema(self.c)
        raw["bindings"][1]["feature_name"] = "nominal_diameter"
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)

    def test_schema_and_target_mismatch_denied(self):
        raw = projection_schema(self.c)
        raw["feature_contract_sha256"] = "f" * 64
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)
        raw = projection_schema(self.c)
        raw["target_id"] = "other_response_v2"
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)

    def test_no_extra_bindings_or_approval_fields(self):
        raw = projection_schema(self.c)
        raw["training_allowed"] = True
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)
        raw = projection_schema(self.c)
        raw["bindings"].append({"feature_name": "spurious", "source_path": ["joint", "grip_length"]})
        with self.assertRaises(FeatureProjectionError):
            compile_projection_contract(self.c, raw)

    def test_numeric_integrity_and_duplicate_rows(self):
        r = entry(); r["engineering_inputs"]["bolt"]["diameter"]["value"] = False
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [r])
        with self.assertRaises(FeatureProjectionError):
            project_canonical_engineering_inputs(self.c, self.p, [entry(), entry()])

    def test_failed_training_release(self):
        b = project_canonical_engineering_inputs(self.c, self.p, [entry()])
        with self.assertRaises(TrainingNotAuthorized):
            require_projection_training_authority(b)

    def test_outputs_immutable_and_source_not_mutated(self):
        r = entry(); before = copy.deepcopy(r)
        b = project_canonical_engineering_inputs(self.c, self.p, [r])
        self.assertEqual(r, before)
        with self.assertRaises(FrozenInstanceError):
            b.training_authorized = True
        with self.assertRaises(FrozenInstanceError):
            self.p.version = "modified"

    def test_nonfinite_and_unknown_category_denied(self):
        r = entry(); r["engineering_inputs"]["bolt"]["diameter"]["value"] = float("nan")
        with self.assertRaises(FeatureContractError):
            project_canonical_engineering_inputs(self.c, self.p, [r])
        with self.assertRaises(FeatureContractError):
            project_canonical_engineering_inputs(self.c, self.p, [entry(material="unknown")])

if __name__ == "__main__":
    unittest.main()
