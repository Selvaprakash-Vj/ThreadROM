"""Phase 4 M5B synthetic model freeze tests; no real FEM data accessed."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from threadrom.rom_core import synthetic_model_artifact as m
from threadrom.rom_core import synthetic_training_sandbox as sb


class TestM5B(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sb.make_internal_fixture()
        cls.train = sb.partitions(cls.data)['train']
        cls.baseline = sb.fit_internal_synthetic(cls.train)
        cls.original = sb.run_internal_synthetic_demo()
        cls.artifact = {
            'schema': m.SCHEMA,
            'status': sb.STATUS,
            'source': 'internal_m5a_deterministic_synthetic_fixture_only',
            'target_id': sb.TARGET,
            'feature_columns': list(sb.FEATURES),
            'preprocessing': {
                'means': list(cls.baseline.means),
                'scales': list(cls.baseline.scales),
                'fit_partition': 'synthetic_train_only',
            },
            'model': {
                'algorithm': 'pure_python_synthetic_ridge_linear_regression',
                'intercept_and_coefficients': list(cls.baseline.weights),
                'ridge_strength': 1e-8,
            },
            'source_evidence': {
                'm5a_source_sha256': m.M5A_SOURCE_SHA256,
                'm5a_report_sha256': m.M5A_REPORT_SHA256,
                'synthetic_training_rows_sha256': cls.original['training_rows_sha256'],
                'partition_sample_ids_sha256': sb.sha256(cls.original['partition_sample_ids']),
            },
            'governance': {
                'model_deployable': False,
                'training_authorized': False,
                'dataset_admitted': False,
                'real_fem_rows_used': 0,
                'formal_da08_certificates_issued': 0,
                'real_holdouts_accessed': False,
                'fixture_only_prediction': True,
            },
        }
        cls.raw = m.canonical(cls.artifact)
        cls.sha = m.digest(cls.raw)
        cls.loaded = m.load_artifact(cls.raw, cls.sha)

    def forged(self, change):
        value = copy.deepcopy(self.artifact)
        change(value)
        raw = m.canonical(value)
        with self.assertRaises(ValueError):
            m.load_artifact(raw, m.digest(raw))

    def test_01_model_sha_is_repeatable(self):
        self.assertEqual(self.sha, m.digest(m.canonical(self.artifact)))

    def test_02_model_replay_all_96(self):
        for row in self.data:
            self.assertEqual(self.loaded.predict_fixture_id(row.sample_id),
                             self.baseline.predict_synthetic(row.features))

    def test_03_model_predictions_finite(self):
        import math
        self.assertTrue(all(math.isfinite(self.loaded.predict_fixture_id(s.sample_id))
                            for s in self.data))

    def test_04_mismatched_digest(self):
        with self.assertRaises(ValueError):
            m.load_artifact(self.raw, '0' * 64)

    def test_05_real_case_id_rejected(self):
        with self.assertRaises(ValueError):
            self.loaded.predict_fixture_id('TRM-DDOE-S10')

    def test_06_unknown_synthetic_id_rejected(self):
        with self.assertRaises(ValueError):
            self.loaded.predict_fixture_id('SYN_ABC')

    def test_07_direct_numeric_input_forbidden(self):
        with self.assertRaises(ValueError):
            self.loaded.predict_fixture_id((12., 20., 12., 210.))

    def test_08_release_flag_rejected(self):
        self.forged(lambda a: a['governance'].__setitem__('model_deployable', True))

    def test_09_fake_training_authorization_rejected(self):
        self.forged(lambda a: a['governance'].__setitem__('training_authorized', True))

    def test_10_fake_certification_rejected(self):
        self.forged(lambda a: a['governance'].__setitem__('formal_da08_certificates_issued', 1))

    def test_11_real_data_rows_rejected(self):
        self.forged(lambda a: a['governance'].__setitem__('real_fem_rows_used', 1))

    def test_12_forged_target_rejected(self):
        self.forged(lambda a: a.__setitem__('target_id', 'member_shortening_mm'))

    def test_13_forged_feature_name_rejected(self):
        self.forged(lambda a: a['feature_columns'].__setitem__(0, 'actual_diameter_mm'))

    def test_14_wrong_coefficient_width_rejected(self):
        self.forged(lambda a: a['model'].__setitem__('intercept_and_coefficients', [1.0]))

    def test_15_nonfinite_data_rejected(self):
        self.forged(lambda a: a['preprocessing'].__setitem__('scales', [0.0] * 4))

    def test_16_changed_status_rejected(self):
        self.forged(lambda a: a.__setitem__('status', 'DEPLOYABLE'))

    def test_17_extra_key_rejected(self):
        self.forged(lambda a: a.__setitem__('certificate', 'TRUE'))

    def test_18_noncanonical_rejected(self):
        with self.assertRaises(ValueError):
            m.load_artifact(self.raw + b' ', m.digest(self.raw + b' '))

    def test_19_training_hash_size(self):
        self.assertEqual(len(self.loaded.training_rows_sha256), 64)

    def test_20_source_sha_pin(self):
        self.assertEqual(m.M5A_SOURCE_SHA256,
                         'f92ddd5dff972a4abe2d5a9acf5024b2863dc85cf3acca46bfcbabd9ef3e8f1f')

    def test_21_holdout_claim_rejected(self):
        self.forged(lambda a: a['governance'].__setitem__('real_holdouts_accessed', True))

    def test_22_no_generic_fem_entry_point(self):
        self.assertFalse(hasattr(m, 'train_on_fem_data'))


if __name__ == '__main__':
    unittest.main()
