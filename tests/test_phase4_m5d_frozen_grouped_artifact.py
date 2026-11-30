"""M5D isolated synthetic artifact and impenetrable real-training ingress regressions."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import math
import unittest

from threadrom.rom_core import frozen_grouped_model_v1 as m
from threadrom.rom_core import grouped_regression_core as g
from threadrom.rom_core import synthetic_training_sandbox as sb
from threadrom.rom_v1 import independent_release_ingress_v1 as ingress
from threadrom.rom_v1 import dataset_boundary as db


class TestM5DFrozenArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.artifact=m.build_internal_synthetic_artifact()
        cls.raw=m.canonical(cls.artifact)

    def changed(self, field, value):
        art=deepcopy(self.artifact)
        art[field]=value
        return m.canonical(art)

    def rejects(self, payload):
        with self.assertRaises((m.FrozenArtifactError, ValueError, TypeError)):
            m.verify_replay_from_bytes(payload)

    def test_01_exact_repeatability(self):
        self.assertEqual(self.raw,m.canonical(m.build_internal_synthetic_artifact()))
    def test_02_full_train_validation_replay(self):
        self.assertEqual(m.verify_replay_from_bytes(self.raw)['replayed_prediction_count'],80)
    def test_03_no_precision_delta(self):
        self.assertEqual(m.verify_replay_from_bytes(self.raw)['max_absolute_prediction_delta_mm'],0.0)
    def test_04_reserved_test_unused(self):
        self.assertEqual(m.verify_replay_from_bytes(self.raw)['reserved_test_rows_used_for_selection_or_replay'],0)
    def test_05_group_counts(self):
        self.assertEqual((self.artifact['train_group_count'],self.artifact['validation_group_count']),(16,4))
    def test_06_selection_is_deterministic(self):
        self.assertEqual(self.artifact['selected_ridge'],0.001)
    def test_07_training_only_scaler(self):
        a,b,_,s=m.prepare_fixture()
        self.assertEqual(s.model.means,tuple(self.artifact['means']))
        self.assertFalse(s.model.model_deployable)
    def test_08_model_status(self):
        self.assertEqual(self.artifact['status'],m.STATUS)
        self.assertEqual(self.artifact['real_fem_rows_opened'],0)
    def test_09_hash_stable(self):
        self.assertEqual(m.digest(self.artifact),m.digest(m.build_internal_synthetic_artifact()))
    def test_10_no_case_ids_in_artifact(self):
        self.assertNotIn('D-BND-',self.raw.decode())
        self.assertNotIn('DA11',self.raw.decode())
    def test_11_schema_change_rejected(self):
        self.rejects(self.changed('schema','forged'))
    def test_12_target_change_rejected(self):
        self.rejects(self.changed('target_unit','m'))
    def test_13_source_change_rejected(self):
        self.rejects(self.changed('source','real_fem'))
    def test_14_extra_certification_rejected(self):
        self.rejects(self.changed('da08_certified',True))
    def test_15_model_deployable_rejected(self):
        self.rejects(self.changed('model_deployable',True))
    def test_16_real_rows_change_rejected(self):
        self.rejects(self.changed('real_fem_rows_opened',24))
    def test_17_holdout_claim_rejected(self):
        self.rejects(self.changed('holdout_accessed',True))
    def test_18_fake_issuer_rejected(self):
        self.rejects(self.changed('training_release_issuer_present',True))
    def test_19_feature_order_change_rejected(self):
        self.rejects(self.changed('feature_names',list(reversed(sb.FEATURES))))
    def test_20_ridge_change_rejected(self):
        self.rejects(self.changed('selected_ridge',0.1))
    def test_21_coefficient_change_rejected(self):
        coeffs=list(self.artifact['coefficients']); coeffs[1]+=1e-5
        self.rejects(self.changed('coefficients',coeffs))
    def test_22_train_row_digest_change_rejected(self):
        self.rejects(self.changed('train_input_sha256','0'*64))
    def test_23_prediction_digest_change_rejected(self):
        self.rejects(self.changed('replay_prediction_sha256','0'*64))
    def test_24_train_score_change_rejected(self):
        v=deepcopy(self.artifact['train_metrics']);v['mae_mm']+=0.00001
        self.rejects(self.changed('train_metrics',v))
    def test_25_validation_score_change_rejected(self):
        v=deepcopy(self.artifact['validation_metrics']);v['mae_mm']+=0.00001
        self.rejects(self.changed('validation_metrics',v))
    def test_26_validation_count_change_rejected(self):
        self.rejects(self.changed('validation_count',24))
    def test_27_nan_in_weights_rejected(self):
        v=list(self.artifact['coefficients']);v[1]=float('nan')
        with self.assertRaises(ValueError):
            m.canonical(dict(self.artifact,coefficients=v))
    def test_28_noncanonical_bytes_rejected(self):
        self.rejects(json.dumps(self.artifact).encode())
    def test_29_missing_field_rejected(self):
        a=deepcopy(self.artifact);del a['ridge_validation_mae']
        self.rejects(m.canonical(a))
    def test_30_nonfinite_inference_rejected(self):
        train,_,_,selection=m.prepare_fixture()
        with self.assertRaises(g.RegressionContractError):
            selection.model.predict_numeric((float('inf'),)+train[0].feature_values[1:])
    def test_31_fake_bool_coefficient_rejected(self):
        v=list(self.artifact['coefficients']);v[1]=True
        self.rejects(self.changed('coefficients',v))
    def test_32_nonbyte_rejected(self):
        self.rejects(self.artifact)
    def test_33_corrupted_numeric_json_rejected(self):
        self.rejects(b'{broken json')
    def test_34_group_leak_rejected_by_M5C(self):
        train,validation,_,_=m.prepare_fixture()
        overlapping=replace(validation[0],group_id=train[0].group_id)
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(train,(overlapping,)+validation[1:],sb.FEATURES)
    def test_35_unchanged_core_refuses_blind_partition(self):
        train,validation,parts,_=m.prepare_fixture()
        original=parts['synthetic_test'][0]
        bad=g.TrainingRow(original.sample_id,original.group_id,original.features,original.value,'blind')
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(train,validation+(bad,),sb.FEATURES)


class TestM5DRealIngress(unittest.TestCase):
    def deny(self, *args, **kwargs):
        with self.assertRaisesRegex(ingress.ReleaseNotAuthorized,'INDEPENDENT_APPROVED_DA01_DA12_RELEASE_ISSUER_NOT_INSTALLED'):
            ingress.train_from_real_release(*args, **kwargs)

    def test_36_default_denied(self): self.deny()
    def test_37_approved_flag_denied(self): self.deny({'approved':True})
    def test_38_signed_manifest_denied(self): self.deny({'signature':'test','issuer':'admin'})
    def test_39_override_kwarg_denied(self): self.deny(training_allowed=True,formal_da08_certificate=True)
    def test_40_missing_path_is_not_opened(self): self.deny('Z:/not/existing/release.json')
    def test_41_candidate_snapshot_denied(self):
        candidate=db.QuarantinedSnapshot(db.SNAPSHOT_SCHEMA,(),(),'a'*64,admitted=True,training_allowed=True)
        self.deny(candidate)
    def test_42_opaque_never_inspected(self):
        class Trap:
            def __getattribute__(self, _):
                raise AssertionError('untrusted release was inspected')
        self.deny(Trap())
    def test_43_callback_not_accepted(self):
        self.deny(object(),verifier=lambda _: True)
    def test_44_external_holdout_not_read(self):
        class Trap:
            def __iter__(self):
                raise AssertionError('blind partition inspected')
        self.deny({'blind_rows':Trap()})
    def test_45_no_imported_real_trainer(self):
        self.assertFalse(hasattr(ingress,'load_untrusted_real_training_rows'))


if __name__ == '__main__':
    unittest.main()
