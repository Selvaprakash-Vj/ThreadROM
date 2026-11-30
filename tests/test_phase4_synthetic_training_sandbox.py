"""ThreadROM Phase4 M5A: synthetic-only training core regression."""
import dataclasses
import json
import math
import unittest
from threadrom.rom_core import synthetic_training_sandbox as sb


class TestM5ASyntheticTraining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sb.make_internal_fixture()
        cls.parts = sb.partitions(cls.data)
        cls.model = sb.fit_internal_synthetic(cls.parts["train"])
        cls.report = sb.run_internal_synthetic_demo()

    def test_01_fixture_population(self):
        self.assertEqual(len(self.data), 96)
        self.assertEqual(len({s.sample_id for s in self.data}), 96)

    def test_02_grouped_partition_counts(self):
        self.assertEqual({k: len(v) for k,v in self.parts.items()},
                         {"train": 64, "validation": 16, "synthetic_test": 16})

    def test_03_no_group_leakage(self):
        groups=[{s.group_id for s in rows} for rows in self.parts.values()]
        self.assertTrue(all(not (groups[i] & groups[j]) for i in range(3) for j in range(i+1,3)))

    def test_04_synthetic_identity(self):
        self.assertEqual(self.report["status"], sb.STATUS)
        self.assertTrue(self.report["target_id"].startswith("synthetic_fixture_"))

    def test_05_no_fem_or_admission(self):
        for key in ("training_authorized", "dataset_admitted", "model_deployable", "real_holdouts_accessed"):
            self.assertIs(self.report[key], False)
        self.assertEqual(self.report["governed_fem_rows"], 0)
        self.assertEqual(self.report["formal_da08_certificates_issued"], 0)

    def test_06_deterministic_report_bytes(self):
        self.assertEqual(sb.canonical(self.report), sb.canonical(sb.run_internal_synthetic_demo()))

    def test_07_training_scaler_mean(self):
        for j, mean in enumerate(self.model.means):
            self.assertAlmostEqual(mean, sum(s.features[j] for s in self.parts["train"]) / 64)

    def test_08_scaler_does_not_use_validation(self):
        for j, mean in enumerate(self.model.means):
            all_mean = sum(s.features[j] for s in self.data)/96
            if j == 1:
                self.assertNotAlmostEqual(mean, all_mean)

    def test_09_predictions_finite(self):
        for s in self.data:
            self.assertTrue(math.isfinite(self.model.predict_synthetic(s.features)))

    def test_10_test_mae_reasonable(self):
        self.assertLess(self.report["metrics"]["synthetic_test"]["mae_mm"], 0.0005)

    def test_11_manifest_fingerprint(self):
        self.assertEqual(len(sb.sha256(self.report)), 64)

    def test_12_nonfinite_inputs_rejected(self):
        with self.assertRaises(ValueError):
            self.model.predict_synthetic((float("nan"), 1., 2., 3.))

    def test_13_wrong_width_rejected(self):
        with self.assertRaises(ValueError):
            self.model.predict_synthetic((1., 2.))

    def test_14_external_rows_rejected(self):
        fake = dataclasses.replace(self.data[0], sample_id="REAL_FEM_ROW")
        with self.assertRaises(ValueError):
            sb.fit_internal_synthetic((fake,) + self.parts["train"])

    def test_15_duplicate_id_rejected(self):
        with self.assertRaises(ValueError):
            sb.partitions(self.data + (self.data[0],))

    def test_16_label_deployable_rejected(self):
        forged = dataclasses.replace(self.model, status="PRODUCTION_ROM")
        with self.assertRaises(ValueError):
            forged.predict_synthetic(self.data[0].features)

    def test_17_singular_solver_rejected(self):
        with self.assertRaises(ValueError):
            sb._linear_solve([[0.,0.],[0.,0.]], [0., 1.])

    def test_18_no_training_authority_inputs(self):
        with self.assertRaises(TypeError):
            sb.run_internal_synthetic_demo(dataset=self.data)

    def test_19_evaluation_no_mutation(self):
        self.assertEqual(sb.evaluate(self.model, self.parts["train"])["count"], 64)

    def test_20_training_rows_hash_consistent(self):
        self.assertEqual(self.report["training_rows_sha256"], sb.run_internal_synthetic_demo()["training_rows_sha256"])


if __name__ == "__main__":
    unittest.main()
