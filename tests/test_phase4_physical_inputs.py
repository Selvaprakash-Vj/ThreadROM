"""M2D candidate design inputs; synthetic contract checks only."""
import copy
import unittest
from types import SimpleNamespace

from threadrom.rom_core.source_lineage import SourceLineageError
from threadrom.rom_v1.member_shortening_physical_inputs import (
    bind_proposal_case, provisional_feature_projection,
)


def fixture(case_hash="a" * 64, material="alloy_a", preload=12000.0):
    cid = "case-" + case_hash[:6]
    base = "trm_fem_" + case_hash[:12]
    b = SimpleNamespace(case_hash=case_hash, case_id=cid,
        source_run_id=base + "_cal_02", admitted=False,
        training_authorized=False, source_mesh_verified=True)
    p = {"cases": [{"case_hash": case_hash, "proposal_id": cid,
        "preparation_run_id": base, "dataset_admission_status": "NOT_EVALUATED",
        "fem_execution_authorized": False, "thread_designation": "M14x2",
        "member_material_id": material, "product_case": {
            "schema_version": 1,
            "fastener": {"bolt_length_mm": 60.0, "bolt_material_id": "fastener_a",
                         "nut_material_id": "fastener_a", "thread_designation": "M14x2"},
            "loading": {"target_preload_n": preload, "external_axial_load_n": 0.0},
            "interfaces": {k + "_friction_coefficient": 0.2 for k in
                           ("head_bearing", "nut_bearing", "thread", "member_interface")},
            "members": {"layers": [
                {"layer_id": k, "material_id": material, "thickness_mm": 16.0,
                 "outer_diameter_mm": 46.0, "clearance_hole_diameter_mm": 15.0}
                for k in ("head_side_member", "nut_side_member")
            ]},
        }}]}
    return p, b


class M2DPhysicalInputsTests(unittest.TestCase):
    def bind(self, p=None, b=None):
        if p is None or b is None:
            p, b = fixture()
        return bind_proposal_case(p, b, "1" * 64)

    def test_real_physical_values_extracted(self):
        c = self.bind()
        d = {n: (v, u) for n, v, u in c.engineering_inputs}
        self.assertEqual(d["target_preload_n"], (12000.0, "N"))
        self.assertEqual(d["head_thickness_mm"], (16.0, "mm"))
        self.assertEqual(d["nut_member_material_id"], ("alloy_a", "1"))

    def test_different_materials_same_code(self):
        p1, b1 = fixture()
        p2, b2 = fixture("b" * 64, "steel_b", 15000.0)
        c1, c2 = self.bind(p1, b1), self.bind(p2, b2)
        _, _, batch = provisional_feature_projection((c2, c1))
        self.assertEqual(len(batch.feature_matrix.values), 2)
        self.assertEqual(set(batch.feature_matrix.row_ids), {"a" * 64, "b" * 64})
        self.assertFalse(batch.training_authorized)
        self.assertFalse(batch.admission_performed)

    def test_order_independent_projection(self):
        c1 = self.bind(*fixture())
        c2 = self.bind(*fixture("b" * 64, "steel_b"))
        x = provisional_feature_projection((c1, c2))[2]
        y = provisional_feature_projection((c2, c1))[2]
        self.assertEqual(x.fingerprint_sha256, y.fingerprint_sha256)

    def test_proposal_id_mismatch_rejected(self):
        p, b = fixture()
        p["cases"][0]["proposal_id"] = "forged"
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_source_run_mismatch_rejected(self):
        p, b = fixture()
        b.source_run_id += "_notaccepted"
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_material_mismatch_rejected(self):
        p, b = fixture()
        p["cases"][0]["product_case"]["members"]["layers"][0]["material_id"] = "other"
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_unsupported_case_schema_rejected(self):
        p, b = fixture()
        p["cases"][0]["product_case"]["schema_version"] = 999
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_negative_or_nonfinite_preload_rejected(self):
        for bad in (float("nan"), float("inf"), -1, 0, True):
            with self.subTest(bad=bad):
                p, b = fixture(preload=bad)
                with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_non_authorizing_source_required(self):
        p, b = fixture()
        p["cases"][0]["fem_execution_authorized"] = True
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_duplicates_rejected(self):
        p, b = fixture()
        p["cases"].append(copy.deepcopy(p["cases"][0]))
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_mesh_binding_required(self):
        p, b = fixture()
        b.source_mesh_verified = False
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_no_target_or_calibration_label(self):
        p, b = fixture()
        c = self.bind(p, b)
        names = [x[0] for x in c.engineering_inputs]
        self.assertNotIn("member_shortening", names)
        self.assertFalse(c.solver_deck_parity_verified)
        self.assertFalse(c.dataset_admitted)
        self.assertFalse(c.training_authorized)
        self.assertFalse(c.numerical_certification_issued)

    def test_layer_order_independence(self):
        p, b = fixture()
        before = self.bind(p, b)
        p["cases"][0]["product_case"]["members"]["layers"].reverse()
        after = self.bind(p, b)
        self.assertEqual(before.input_snapshot_sha256, after.input_snapshot_sha256)

    def test_wrong_friction_denied(self):
        p, b = fixture()
        p["cases"][0]["product_case"]["interfaces"]["thread_friction_coefficient"] = 1.1
        with self.assertRaises(SourceLineageError): self.bind(p, b)

    def test_provisional_encoder_refuses_training(self):
        from threadrom.rom_core.feature_projection import require_projection_training_authority
        from threadrom.rom_core.features import TrainingNotAuthorized
        c = self.bind()
        _, _, batch = provisional_feature_projection((c,))
        with self.assertRaises(TrainingNotAuthorized):
            require_projection_training_authority(batch)

if __name__ == "__main__":
    unittest.main()
