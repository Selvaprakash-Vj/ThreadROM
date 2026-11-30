"""Phase 3 DA08 => universal read-only ROM evidence catalog adapter.

Frozen target-specific authority is isolated here. Other targets can register
other adapters without modifying the shared catalog engine.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import hashlib
import json

from threadrom.rom_core.evidence_catalog import (
    EvidenceCatalogError, make_evidence_catalog,
)

PINS = {
    "protocol": ("docs/phase3_rom_dataset_admission/member_shortening_v1.da08_sentinel_protocol.json", "540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54"),
    "campaign": ("simulations/staging/phase3_da08_numerical_diagnostics/da08_19_sentinel_diagnostic_campaign_v2.json", "9c0decef9dac0f377dfb954fbb104e59500f1c5bfc9415aa47728ef626c4ad7c"),
    "cohorts": ("simulations/staging/phase3_da08_numerical_diagnostics/da08_11_cohort_disposition_review_v1.json", "5593852bdfd64640a5fdbe53244befa2188fc48bc2d99d6cf5ac2d8249364d07"),
    "handoff": ("docs/phase3_rom_dataset_admission/phase3_evidence_boundary_and_phase4_handoff_v1.json", "b8b1bc4c469e703129355702fb33c78d14889a8c6e35501b8b11f2939e5410e4"),
}


def fail(ok: bool, why: str) -> None:
    if not ok:
        raise EvidenceCatalogError("STOP: " + why)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_frozen(root: Path):
    """Fixed known-good SHA pins; not chosen by request payload."""
    data = {}
    for name, (relative, expected) in PINS.items():
        path = root / relative
        fail(path.is_file(), f"missing {name}")
        fail(sha256(path) == expected, f"{name} SHA drift")
        data[name] = json.loads(path.read_text(encoding="utf-8"))
    # Check the handoff's own frozen SHA associations, not just file contents.
    handoff = data["handoff"]
    for name in ("protocol", "campaign", "cohorts"):
        target = handoff["input_authorities"][name]
        fail(target["path"] == PINS[name][0] and
             target["sha256"] == PINS[name][1],
             f"handoff {name} authority mismatch")
    fail(handoff["authority"]["formal_DA08_numerical_certificates_issued"] == 0,
         "handoff is not the pinned uncertified state")
    fail(handoff["authority"]["dataset_rows_admitted_by_this_action"] == 0,
         "unexpected handoff admission")
    fail(handoff["authority"]["ROM_training_authorized_by_this_action"] is False,
         "unexpected training authority")
    return data


def from_frozen_documents(protocol, campaign, cohorts, handoff):
    """Pure adapter, testable with synthetic reports, always non-authorizing."""
    fail(campaign["case_count"] == 19 and len(campaign["cases"]) == 19,
         "unexpected target-specific campaign size")
    fail(cohorts["cohort_count"] == 11 and len(cohorts["cohorts"]) == 11,
         "unexpected target-specific cohort size")
    fail(handoff["authority"]["formal_DA08_numerical_certificates_issued"] == 0 and
         handoff["authority"]["ROM_training_authorized_by_this_action"] is False,
         "handoff must remain non-authorizing")
    fail(len(protocol["cohorts"]) == 11, "protocol cohort count mismatch")
    fail(campaign["numerical_certificates_issued"] == 0 and
         campaign["dataset_admission_performed"] is False,
         "campaign authorization drift")
    fail(cohorts["dispositions"] == {
        "BLOCK_NUMERICAL_REJECTION": 2,
        "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY": 2,
        "DEFER_GOVERNING_EVIDENCE": 7,
    }, "cohort dispositions drift")
    campaign_by_hash = {r["case_hash"]: r for r in campaign["cases"]}
    fail(len(campaign_by_hash) == 19, "duplicate campaign source case")
    seen = set()
    records = []
    for ordinal, (frozen, reviewed, handed) in enumerate(zip(
        protocol["cohorts"], cohorts["cohorts"], handoff["cohort_decisions"]
    ), start=1):
        fail(reviewed["cohort_number"] == ordinal and
             handed["cohort_number"] == ordinal,
             "cohort identity/order mismatch")
        for key in ("thread_designation", "member_material_id", "radial_regime"):
            fail(frozen[key] == reviewed[key] == handed[key],
                 f"C{ordinal:02d} {key} mismatch")
        fail(reviewed["review_disposition"] == handed["review_disposition"],
             "handoff review drift")
        for flag in ("formal_certification_issued", "transfer_authorized", "admission_authorized"):
            fail(reviewed[flag] is False, "review authorization unexpected")
        fail(handed["formal_certification_issued"] is False and
             handed["cohort_transfer_authorized"] is False and
             handed["dataset_admission_authorized"] is False,
             "handoff authorization unexpected")
        selected = [x["case_hash"] for x in frozen["sentinels"]]
        actual = [campaign_by_hash[h]["ordinal"] for h in selected]
        fail(actual == reviewed["sentinel_ordinals"] == handed["sentinel_ordinals"],
             "sentinel binding mismatch")
        fail(len(selected) == len(set(selected)), "duplicate selected cases")
        for source_hash in selected:
            fail(source_hash not in seen, "source case in multiple cohorts")
            seen.add(source_hash)
            c = campaign_by_hash[source_hash]
            records.append({
                "source_case_id": c["case_id"],
                "source_case_hash": source_hash,
                "source_evidence_sha256": c["diagnostic_sha256"],
                "cohort_id": f"C{ordinal:02d}",
                "disposition": reviewed["review_disposition"],
                "context": {
                    "thread_designation": frozen["thread_designation"],
                    "member_material_id": frozen["member_material_id"],
                    "radial_regime": frozen["radial_regime"],
                    "source_mesh_sha256": c["source_mesh_sha256"],
                },
            })
    fail(seen == set(campaign_by_hash), "selected case population mismatch")
    # No target-values, model features, holdout identities or partitions are opened.
    catalog = make_evidence_catalog("member_shortening_v1", records)
    return catalog


def load_member_shortening_catalog(root: Path):
    docs = load_frozen(root)
    campaign = docs["campaign"]
    diag = root / "simulations/staging/phase3_da08_numerical_diagnostics"
    for row in campaign["cases"]:
        ordinal = row["ordinal"]
        path = diag / f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json"
        sidecar = path.with_suffix(".json.sha256")
        fail(path.is_file() and sidecar.is_file(), f"S{ordinal:02d} diagnostic missing")
        digest = sha256(path)
        fail(digest == row["diagnostic_sha256"], f"S{ordinal:02d} diagnostic SHA drift")
        fail(sidecar.read_text(encoding="ascii").strip() == f"{digest}  {path.name}",
             f"S{ordinal:02d} diagnostic sidecar mismatch")
        obj = json.loads(path.read_text(encoding="utf-8"))
        fail(obj["case_hash"] == row["case_hash"] and obj["case_id"] == row["case_id"] and
             obj["governing_diagnostic_disposition"] == row["disposition"] and
             obj["certification_issued"] is False and
             obj["status"] == "FINAL_DIAGNOSTIC_ONLY",
             f"S{ordinal:02d} diagnostic identity or authority drift")
    return from_frozen_documents(
        docs["protocol"], docs["campaign"], docs["cohorts"], docs["handoff"]
    )
