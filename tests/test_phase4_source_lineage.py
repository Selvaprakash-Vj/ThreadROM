from __future__ import annotations
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from threadrom.rom_core.source_lineage import (
    SourceLineageError, file_sha256, confined, pinned_json, identify_case,
    explicit_unit_cell, explicit_unit_paths, mesh_relative_paths,
    bind_provenance_documents,
)
from threadrom.rom_v1.member_shortening_source_lineage import (
    find_source_files, load_case,
)

H1 = "a" * 64
H2 = "b" * 64


def save(root, relative, obj):
    p = root / relative
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return p, file_sha256(p)


class SourceLineageM2CTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mesh_rel = "simulations/staging/campaign/prepared/mesh.msh"
        mesh = self.root / self.mesh_rel
        mesh.parent.mkdir(parents=True, exist_ok=True)
        mesh.write_bytes(b"MESH-CASE-REV1")
        self.mesh_sha = file_sha256(mesh)
        self.manifest_rel = "simulations/staging/campaign/solves/runA/fem_run_manifest.json"
        self.prep_rel = "simulations/staging/campaign/solves/runA/solver_preparation_record.json"
        self.manifest_path, self.manifest_sha = save(self.root, self.manifest_rel, {
            "run_id":"runA", "case_hash":H1,
        })
        self.prep_path, self.prep_sha = save(self.root, self.prep_rel, {
            "case":{"case_hash":H1,"member_material_id":"alloy_alpha"},
            "mesh":{"sha256":self.mesh_sha,"relative_path":self.mesh_rel},
            "engineering_inputs":{"preload":{"value":15000.0,"unit":"N"}},
        })

    def test_exact_sha_pinned(self):
        r = pinned_json(self.root, self.prep_rel, self.prep_sha)
        self.assertEqual(r.sha256, self.prep_sha)
        self.assertEqual(r.object["case"]["case_hash"],H1)

    def test_tampered_source_refused(self):
        self.prep_path.write_text(self.prep_path.read_text()+" ")
        with self.assertRaises(SourceLineageError):
            pinned_json(self.root, self.prep_rel, self.prep_sha)

    def test_traversal_refused(self):
        for p in ("../secrets", "/etc/passwd", "../..", "foo\\bar"):
            with self.assertRaises(SourceLineageError):
                confined(self.root,p)

    def test_case_identity_match(self):
        doc=pinned_json(self.root,self.prep_rel,self.prep_sha)
        identify_case(doc,H1)
        with self.assertRaises(SourceLineageError): identify_case(doc,H2)

    def test_explicit_unit_only(self):
        doc=pinned_json(self.root,self.prep_rel,self.prep_sha)
        self.assertEqual(explicit_unit_cell(doc,("engineering_inputs","preload")),
                         {"value":15000.0,"unit":"N"})
        self.assertIn(("engineering_inputs","preload"),explicit_unit_paths(doc.object))
        with self.assertRaises(SourceLineageError):
            explicit_unit_cell(doc,("case","member_material_id"))

    def test_manifest_preparation_source_binding(self):
        a,b=bind_provenance_documents(
            self.root,case_hash=H1,source_run_id="runA",
            manifest_relative_path=self.manifest_rel,manifest_sha256=self.manifest_sha,
            preparation_relative_path=self.prep_rel,preparation_sha256=self.prep_sha)
        self.assertEqual(a.object["run_id"],"runA")
        self.assertEqual(mesh_relative_paths(b,self.mesh_sha),(self.mesh_rel,))

    def test_forged_run_denied(self):
        with self.assertRaises(SourceLineageError):
            bind_provenance_documents(
                self.root,case_hash=H1,source_run_id="runB",
                manifest_relative_path=self.manifest_rel,manifest_sha256=self.manifest_sha,
                preparation_relative_path=self.prep_rel,preparation_sha256=self.prep_sha)

    def row(self,ordinal,material):
        return {
            "ordinal":ordinal,"case_id":"case-"+material,"case_hash":H1,
            "source_mesh_sha256":self.mesh_sha,
            "diagnostic_sha256":None,
        }

    def diag(self, row):
        d={"case_hash":H1,"case_id":row["case_id"],
           "source_mesh_sha256":self.mesh_sha,"status":"FINAL_DIAGNOSTIC_ONLY",
           "certification_issued":False,"source_run_id":"runA",
           "source_manifest_sha256":self.manifest_sha,
           "source_preparation_sha256":self.prep_sha}
        p, sha = save(self.root,
            "simulations/staging/phase3_da08_numerical_diagnostics/"
            f"da08_s{row['ordinal']:02d}_three_metric_diagnostic_v1.json",d)
        row["diagnostic_sha256"]=sha
        return row

    def test_find_original_provenance(self):
        self.assertEqual(find_source_files(self.root,run_id="runA",
            manifest_sha=self.manifest_sha,preparation_sha=self.prep_sha),
            (self.manifest_rel,self.prep_rel))

    def test_read_only_bundle_quarantined(self):
        row=self.diag(self.row(10,"alloy_alpha"))
        result=load_case(self.root,row,10)
        self.assertTrue(result.source_mesh_verified)
        self.assertFalse(result.admitted or result.training_authorized)
        self.assertEqual(result.source_mesh_sha256,self.mesh_sha)
        self.assertEqual(result.unit_source_paths,(("engineering_inputs","preload"),))

    def test_wrong_mesh_denied(self):
        row=self.diag(self.row(10,"alloy_alpha"))
        mesh=self.root/self.mesh_rel
        mesh.write_bytes(b"TAMPER")
        with self.assertRaises(SourceLineageError):
            load_case(self.root,row,10)

    def test_uncertified_source_cannot_inject_authority(self):
        row=self.diag(self.row(10,"alloy_alpha"))
        result=load_case(self.root,row,10)
        with self.assertRaises((AttributeError, TypeError)):
            result.training_authorized = True

    def test_distinct_runs_can_share_mesh_if_independently_bound(self):
        row1=self.diag(self.row(10,"alloy_alpha"))
        result1=load_case(self.root,row1,10)
        second="simulations/staging/campaign/solves/runB"
        mpath,msha=save(self.root,second+"/fem_run_manifest.json",{
            "run_id":"runB","case_hash":H2})
        ppath,psha=save(self.root,second+"/solver_preparation_record.json",{
            "case":{"case_hash":H2,"member_material_id":"steel_beta"},
            "mesh":{"sha256":self.mesh_sha,"relative_path":self.mesh_rel},
        })
        row2={"ordinal":13,"case_hash":H2,"case_id":"case-steel_beta",
              "source_mesh_sha256":self.mesh_sha}
        diagnostic={"case_hash":H2,"case_id":row2["case_id"],
            "source_mesh_sha256":self.mesh_sha,"status":"FINAL_DIAGNOSTIC_ONLY",
            "certification_issued":False,"source_run_id":"runB",
            "source_manifest_sha256":msha,"source_preparation_sha256":psha}
        path,dhash=save(self.root,
            "simulations/staging/phase3_da08_numerical_diagnostics/"
            "da08_s13_three_metric_diagnostic_v1.json",diagnostic)
        row2["diagnostic_sha256"]=dhash
        result2=load_case(self.root,row2,13)
        self.assertEqual(result1.source_mesh_sha256,result2.source_mesh_sha256)
        self.assertNotEqual(result1.source_preparation_sha256,result2.source_preparation_sha256)
        self.assertNotEqual(result1.source_run_id,result2.source_run_id)

if __name__ == "__main__": unittest.main()
