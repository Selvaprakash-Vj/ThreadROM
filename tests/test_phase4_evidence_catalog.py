"""Synthetic-only safety tests for target-neutral evidence catalog + DA08 adapter."""
import unittest
from dataclasses import FrozenInstanceError
from copy import deepcopy
from threadrom.rom_core.evidence_catalog import (
    make_evidence_catalog, EvidenceCatalogError, EvidenceNotAdmitted,
    require_admission,
)
from threadrom.rom_v1.member_shortening_evidence import from_frozen_documents


def record(i=1):
    return {
        "source_case_id": f"C{i}", "source_case_hash": f"{i:064x}",
        "source_evidence_sha256": f"{i+2:064x}",
        "cohort_id": "cohort-A", "disposition": "DEFERRED",
        "context": {"material": "custom-alloy", "thread_designation": "M37x3"},
    }


class UniversalEvidenceCatalogTests(unittest.TestCase):
    def test_two_target_families_same_core(self):
        for target in ("member_shortening_v1", "custom_stress_response_v3"):
            c = make_evidence_catalog(target, [record()])
            self.assertEqual(c.target_id, target)
            self.assertFalse(c.training_authorized)

    def test_order_independence(self):
        self.assertEqual(
            make_evidence_catalog("t", [record(1), record(2)]).fingerprint_sha256,
            make_evidence_catalog("t", [record(2), record(1)]).fingerprint_sha256,
        )

    def test_duplicate_source_denied(self):
        with self.assertRaises(EvidenceCatalogError):
            make_evidence_catalog("t", [record(1), record(1)])

    def test_unexpected_authorization_flag_denied(self):
        r = record()
        r["training_authorized"] = True
        with self.assertRaises(EvidenceCatalogError):
            make_evidence_catalog("t", [r])

    def test_authorization_context_denied(self):
        r = record()
        r["context"]["certified"] = "yes"
        with self.assertRaises(EvidenceCatalogError):
            make_evidence_catalog("t", [r])

    def test_immutable(self):
        c = make_evidence_catalog("t", [record()])
        with self.assertRaises(FrozenInstanceError):
            c.training_authorized = True
        with self.assertRaises(FrozenInstanceError):
            c.entries[0].disposition = "ADMITTED"

    def test_release_always_denied(self):
        with self.assertRaises(EvidenceNotAdmitted):
            require_admission(make_evidence_catalog("t", [record()]))

    def test_schema_validation(self):
        r = record()
        r["source_case_hash"] = "not-a-sha"
        with self.assertRaises(EvidenceCatalogError):
            make_evidence_catalog("t", [r])

    def test_member_shortening_binding_and_rejections(self):
        protocol, campaign, cohorts, handoff = fake_documents()
        c = from_frozen_documents(protocol, campaign, cohorts, handoff)
        self.assertEqual(len(c.entries), 19)
        self.assertFalse(c.dataset_admitted)
        self.assertEqual(len({r.cohort_id for r in c.entries}), 11)
        self.assertEqual(sum(r.disposition == "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY" for r in c.entries), 2)

    def test_broken_material_identity_denied(self):
        docs = list(fake_documents())
        docs[3]["cohort_decisions"][4]["member_material_id"] = "swapped_material"
        with self.assertRaises(EvidenceCatalogError):
            from_frozen_documents(*docs)

    def test_false_authorization_denied(self):
        docs = list(fake_documents())
        docs[3]["authority"]["ROM_training_authorized_by_this_action"] = True
        with self.assertRaises(EvidenceCatalogError):
            from_frozen_documents(*docs)

    def test_mismatched_sentinel_denied(self):
        docs = list(fake_documents())
        docs[2]["cohorts"][1]["sentinel_ordinals"] = [10]
        with self.assertRaises(EvidenceCatalogError):
            from_frozen_documents(*docs)


def fake_documents():
    sizes = [2,3,1,3,1,2,1,2,2,1,1]
    categories = {
        5: "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY",
        7: "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY",
        6: "BLOCK_NUMERICAL_REJECTION",
        8: "BLOCK_NUMERICAL_REJECTION",
    }
    proto, judged, hand, cases = [], [], [], []
    serial = 0
    for cidx, n in enumerate(sizes, start=1):
        members, indices = [], []
        for _ in range(n):
            serial += 1
            h = f"{serial:064x}"
            members.append({"case_hash": h})
            indices.append(serial)
            cases.append({
                "case_hash": h, "case_id": f"S{serial:02d}",
                "diagnostic_sha256": f"{serial+100:064x}",
                "source_mesh_sha256": f"{serial+200:064x}",
                "ordinal": serial,
            })
        label = categories.get(cidx, "DEFER_GOVERNING_EVIDENCE")
        baseline = {"thread_designation": "M11x1.5", "member_material_id": "new_material",
                    "radial_regime": "OTHER_RADIAL"}
        proto.append({**baseline, "sentinels": members})
        judged.append({**baseline, "cohort_number": cidx, "sentinel_ordinals": indices,
                       "review_disposition": label, "formal_certification_issued": False,
                       "transfer_authorized": False, "admission_authorized": False})
        hand.append({**baseline, "cohort_number": cidx, "sentinel_ordinals": indices,
                     "review_disposition": label, "formal_certification_issued": False,
                     "cohort_transfer_authorized": False, "dataset_admission_authorized": False})
    return (
        {"cohorts": proto},
        {"case_count": 19, "cases": cases, "numerical_certificates_issued": 0,
         "dataset_admission_performed": False},
        {"cohort_count": 11, "cohorts": judged, "dispositions": {
            "BLOCK_NUMERICAL_REJECTION": 2,
            "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY": 2,
            "DEFER_GOVERNING_EVIDENCE": 7,
        }},
        {"authority": {"formal_DA08_numerical_certificates_issued": 0,
         "ROM_training_authorized_by_this_action": False},
         "cohort_decisions": hand},
    )


if __name__ == "__main__":
    unittest.main()
