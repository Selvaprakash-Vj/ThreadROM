"""M5C strict numeric core and real-FEM training authorization boundary."""
from dataclasses import replace
import math
import unittest

from threadrom.rom_core import grouped_regression_core as g
from threadrom.rom_core import synthetic_training_sandbox as sb
from threadrom.rom_v1 import dataset_boundary as db
from threadrom.rom_v1 import member_shortening_training_gate as gate


def fixture():
    part = sb.partitions(sb.make_internal_fixture())
    def adapt(rows, partition):
        return tuple(g.TrainingRow(r.sample_id, r.group_id, r.features,
                                   r.value, partition) for r in rows)
    return adapt(part['train'], 'train'), adapt(part['validation'], 'validation')


class TestM5C(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.valid = fixture()
        cls.names = sb.FEATURES

    def test_01_counts(self):
        self.assertEqual((len(self.train), len(self.valid)), (64, 16))

    def test_02_synthetic_fit_reproducible(self):
        self.assertEqual(g.fit_select_numeric_core(self.train, self.valid, self.names),
                         g.fit_select_numeric_core(self.train, self.valid, self.names))

    def test_03_disjoint_groups(self):
        self.assertFalse({r.group_id for r in self.train} & {r.group_id for r in self.valid})

    def test_04_training_scaler_only(self):
        res=g.fit_select_numeric_core(self.train,self.valid,self.names)
        self.assertAlmostEqual(res.model.means[0],sum(r.feature_values[0] for r in self.train)/64)

    def test_05_validation_mutation_doesnt_change_training_scaler(self):
        altered=tuple(replace(r,feature_values=(r.feature_values[0]+123,)+r.feature_values[1:]) for r in self.valid)
        a=g.fit_select_numeric_core(self.train,self.valid,self.names)
        b=g.fit_select_numeric_core(self.train,altered,self.names)
        self.assertEqual(a.model.means,b.model.means)
        self.assertEqual(a.model.scales,b.model.scales)

    def test_06_metrics_are_finite(self):
        a=g.fit_select_numeric_core(self.train,self.valid,self.names)
        self.assertTrue(math.isfinite(a.validation_metrics['mae_mm']))

    def test_07_non_deployable(self):
        a=g.fit_select_numeric_core(self.train,self.valid,self.names)
        self.assertFalse(a.model.model_deployable)

    def test_08_wrong_partition_rejected(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,(replace(self.valid[0],partition='blind'),)+self.valid[1:],self.names)

    def test_09_blind_partition_doesnt_exist(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,tuple(replace(r,partition='blind') for r in self.valid),self.names)

    def test_10_duplicate_case_group_rejected(self):
        v=(replace(self.valid[0],group_id=self.train[0].group_id),)+self.valid[1:]
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,v,self.names)

    def test_11_duplicate_row_identity_rejected(self):
        v=(replace(self.valid[0],row_id=self.train[0].row_id),)+self.valid[1:]
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,v,self.names)

    def test_12_nonfinite_train_rejected(self):
        t=(replace(self.train[0],target_mm=float('nan')),)+self.train[1:]
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(t,self.valid,self.names)

    def test_13_nonfinite_feature_rejected(self):
        t=(replace(self.train[0],feature_values=(float('inf'),)+self.train[0].feature_values[1:]),)+self.train[1:]
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(t,self.valid,self.names)

    def test_14_bool_rejected(self):
        t=(replace(self.train[0],target_mm=True),)+self.train[1:]
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(t,self.valid,self.names)

    def test_15_feature_width_rejected(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,self.valid,self.names[:2])

    def test_16_response_feature_rejected(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,self.valid,('target',)+self.names[1:])

    def test_17_ridge_grid_duplicate_rejected(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,self.valid,self.names,ridges=(0.1,0.1))

    def test_18_ridge_grid_nan_rejected(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,self.valid,self.names,ridges=(float('nan'),))

    def test_19_ridge_grid_order_invariance(self):
        a=g.fit_select_numeric_core(self.train,self.valid,self.names,ridges=(0.001,0.01,0.1))
        b=g.fit_select_numeric_core(self.train,self.valid,self.names,ridges=(0.1,0.001,0.01))
        self.assertEqual(a,b)

    def test_20_candidate_snapshot_not_authorized(self):
        snapshot=db.QuarantinedSnapshot(db.SNAPSHOT_SCHEMA,(),(), 'a'*64)
        with self.assertRaises(gate.GovernedTrainingBlocked):
            gate.require_authoritative_release(snapshot)

    def test_21_forged_candidate_flags_rejected(self):
        snapshot=db.QuarantinedSnapshot(db.SNAPSHOT_SCHEMA,(),(), 'a'*64,
                                        status='ADMITTED',admitted=True,training_allowed=True)
        with self.assertRaises(gate.GovernedTrainingBlocked):
            gate.require_authoritative_release(snapshot)

    def test_22_forged_authority_mapping_rejected(self):
        with self.assertRaises(gate.GovernedTrainingBlocked):
            gate.require_authoritative_release({'approved':True,'dataset_admitted':True})

    def test_23_no_partition_assignment_to_blind(self):
        import inspect
        self.assertNotIn('blind', inspect.signature(g.fit_select_numeric_core).parameters)

    def test_24_only_supported_released_via_issuer(self):
        from threadrom.rom_v1 import member_shortening_training_gate as target
        self.assertFalse(hasattr(target,'authorize_training'))

    def test_25_validation_target_doesnt_affect_train_fit_at_fixed_ridge(self):
        a=g.fit_select_numeric_core(self.train,self.valid,self.names,ridges=(1e-8,))
        changed=tuple(replace(r,target_mm=r.target_mm+1.0) for r in self.valid)
        b=g.fit_select_numeric_core(self.train,changed,self.names,ridges=(1e-8,))
        self.assertEqual(a.model,b.model)

    def test_26_prediction_repeatable(self):
        a=g.fit_select_numeric_core(self.train,self.valid,self.names)
        self.assertEqual(a.model.predict_numeric(self.valid[0].feature_values),
                         a.model.predict_numeric(self.valid[0].feature_values))

    def test_27_reject_non_tuple(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(list(self.train),self.valid,self.names)

    def test_28_reject_duplicate_feature_name(self):
        with self.assertRaises(g.RegressionContractError):
            g.fit_select_numeric_core(self.train,self.valid,(self.names[0],)*4)

if __name__ == '__main__':
    unittest.main()
