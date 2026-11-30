"""M5E tests. All records are invented fixtures; no FEM, DA11 or source repo."""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import unittest

from threadrom.rom_v1.research_input_catalog_v1 import (
    ResearchInputError, build_catalog, sha,
)

FIELDS=(
    ('bolt_length_mm', ('fastener','bolt_length_mm'), 'mm','numeric'),
    ('thread_designation', ('fastener','thread_designation'), '1','categorical'),
    ('bolt_material_id', ('fastener','bolt_material_id'), '1','categorical'),
    ('target_preload_n', ('loading','target_preload_n'), 'N','numeric'),
)
P='a'*64

@dataclass(frozen=True)
class FakeQuarantinedInputs:
    case_id: str
    case_hash: str
    source_run_id: str
    proposal_sha256: str
    input_snapshot_sha256: str
    engineering_inputs: tuple
    status: str = 'QUARANTINED_DESIGN_PROPOSAL_INPUTS_ONLY'
    solver_deck_parity_verified: bool = False
    numerical_certification_issued: bool = False
    dataset_admitted: bool = False
    training_authorized: bool = False

def row(i: int, *, thread='M8x1.25', material='STEEL', length=None):
    values=(float(length if length is not None else (20+i)),thread,material,float(5000+i*500))
    cells=tuple((name,val,unit) for (name,_,unit,_),val in zip(FIELDS,values))
    return FakeQuarantinedInputs('CASE-'+str(i), format(i+1,'064x'), 'RUN-'+str(i),
                                 P, sha(list(cells)), cells)

class M5ETest(unittest.TestCase):
    def setUp(self):
        self.rows=(row(1),row(2,material='ALU'),row(3,thread='M10x1.5'))
    def make(self, rows=None, fields=FIELDS, n=24):
        return build_catalog(self.rows if rows is None else rows,fields,
                             target_id='member_shortening_v1', minimum_training_cases=n)
    def assert_reject(self, rows=None, fields=FIELDS, n=24):
        with self.assertRaises((ResearchInputError,ValueError)):
            self.make(rows,fields,n)

    def test_01_basic(self):
        c=self.make()
        self.assertEqual((c.case_count,c.declared_feature_count,c.encoded_column_count),(3,4,6))
        self.assertFalse(c.training_authorized)
    def test_02_finite(self):
        self.assertEqual(len(self.make().feature_matrix_sha256),64)
    def test_03_order_invariant(self):
        a=self.make();b=self.make(tuple(reversed(self.rows)))
        self.assertEqual(a,b)
    def test_04_distinct_future_material_changes_schema(self):
        new=self.make(self.rows+(row(4,material='TITANIUM'),))
        self.assertNotEqual(self.make().input_feature_contract_sha256,new.input_feature_contract_sha256)
        self.assertEqual(new.encoded_column_count,7)
    def test_05_future_size_not_hardcoded(self):
        new=self.make(self.rows+(row(5,thread='M30x3.5'),))
        self.assertNotEqual(self.make().input_feature_contract_sha256,new.input_feature_contract_sha256)
    def test_06_capacity_fails_closed(self):
        self.assertFalse(self.make(n=7).frozen_sample_budget_compatible)
        self.assertTrue(self.make(n=24).frozen_sample_budget_compatible)
    def test_07_duplicate_case(self): self.assert_reject(self.rows+(self.rows[0],))
    def test_08_duplicate_run(self): self.assert_reject(self.rows+(replace(row(4),source_run_id='RUN-1'),))
    def test_09_empty(self): self.assert_reject(())
    def test_10_boolean_authority(self): self.assert_reject((replace(self.rows[0],training_authorized=True),)+self.rows[1:])
    def test_11_forged_physics_authority(self): self.assert_reject((replace(self.rows[0],solver_deck_parity_verified=True),)+self.rows[1:])
    def test_12_forged_certification(self): self.assert_reject((replace(self.rows[0],numerical_certification_issued=True),)+self.rows[1:])
    def test_13_forged_admission(self): self.assert_reject((replace(self.rows[0],dataset_admitted=True),)+self.rows[1:])
    def test_14_input_digest_tamper(self): self.assert_reject((replace(self.rows[0],input_snapshot_sha256='0'*64),)+self.rows[1:])
    def test_15_proposal_drift(self): self.assert_reject((replace(self.rows[0],proposal_sha256='0'*64),)+self.rows[1:])
    def test_16_case_hash_invalid(self): self.assert_reject((replace(self.rows[0],case_hash='fake'),)+self.rows[1:])
    def test_17_case_name_blank(self): self.assert_reject((replace(self.rows[0],case_id=' '),)+self.rows[1:])
    def test_18_missing_input(self):
        r=self.rows[0];cells=r.engineering_inputs[:-1]
        self.assert_reject((replace(r,engineering_inputs=cells,input_snapshot_sha256=sha(list(cells))),)+self.rows[1:])
    def test_19_mixed_units(self):
        r=self.rows[0];cells=r.engineering_inputs[:1]+(('thread_designation','M8x1.25','mm'),)+r.engineering_inputs[2:]
        self.assert_reject((replace(r,engineering_inputs=cells,input_snapshot_sha256=sha(list(cells))),)+self.rows[1:])
    def test_20_feature_order(self):
        r=self.rows[0];cells=tuple(reversed(r.engineering_inputs))
        self.assert_reject((replace(r,engineering_inputs=cells,input_snapshot_sha256=sha(list(cells))),)+self.rows[1:])
    def test_21_numeric_nan(self):
        r=self.rows[0];cells=(('bolt_length_mm',float('nan'),'mm'),)+r.engineering_inputs[1:]
        self.assert_reject((replace(r,engineering_inputs=cells,input_snapshot_sha256='0'*64),)+self.rows[1:])
    def test_22_numeric_bool(self):
        r=self.rows[0];cells=(('bolt_length_mm',True,'mm'),)+r.engineering_inputs[1:]
        self.assert_reject((replace(r,engineering_inputs=cells,input_snapshot_sha256=sha(list(cells))),)+self.rows[1:])
    def test_23_kind_drift(self):
        new=FIELDS[:1]+(('thread_designation',('fastener','thread_designation'),'1','numeric'),)+FIELDS[2:]
        self.assert_reject(fields=new)
    def test_24_recipe_duplicate(self): self.assert_reject(fields=FIELDS+(FIELDS[0],))
    def test_25_wrong_minimum(self): self.assert_reject(n=0)
    def test_26_no_target_leak(self):
        c=self.make()
        self.assertFalse(c.target_labels_accessed or c.holdout_membership_accessed)
        self.assertFalse(c.dataset_admitted or c.model_deployable)
    def test_27_reject_target_field(self):
        r=self.rows[0]
        new=FIELDS+(('target',('response','target'),'mm','numeric'),)
        self.assert_reject(fields=new)
    def test_28_constant_numeric(self):
        v=self.make(tuple(row(i,length=21) for i in range(1,4)))
        self.assertGreater(v.constant_column_count,0)
    def test_29_provenance_change_updates_commitment(self):
        other=(replace(self.rows[0],source_run_id='RUN-ALTERNATE'),)+self.rows[1:]
        self.assertNotEqual(self.make().source_case_commitment_sha256,
                            self.make(other).source_case_commitment_sha256)
    def test_30_real_feature_columns_unit_named(self):
        self.assertIn('target_preload_n[N]',self.make().canonical_column_names)

if __name__ == '__main__':
    unittest.main()
