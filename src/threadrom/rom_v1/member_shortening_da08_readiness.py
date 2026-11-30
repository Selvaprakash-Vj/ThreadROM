"""M3A: pinned member_shortening DA08 certification-readiness review (not an issuer).

Historical diagnostics remain NON-AUTHORITATIVE. The output is an audit packet,
not a DA08 numerical certificate, cohort transfer, admission, or model release.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from threadrom.rom_core.numerical_decisions import need, review_comparisons

PINS = {
    "protocol": (
        "docs/phase3_rom_dataset_admission/member_shortening_v1.da08_sentinel_protocol.json",
        "540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54",
    ),
    "campaign": (
        "simulations/staging/phase3_da08_numerical_diagnostics/da08_19_sentinel_diagnostic_campaign_v2.json",
        "9c0decef9dac0f377dfb954fbb104e59500f1c5bfc9415aa47728ef626c4ad7c",
    ),
    "cohort_review": (
        "simulations/staging/phase3_da08_numerical_diagnostics/da08_11_cohort_disposition_review_v1.json",
        "5593852bdfd64640a5fdbe53244befa2188fc48bc2d99d6cf5ac2d8249364d07",
    ),
    "admission_contract": (
        "docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json",
        "5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11",
    ),
    "execution": (
        "docs/phase3_rom_dataset_admission/member_shortening_v1.da08_execution_reconciliation.json",
        "ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b",
    ),
}

METRIC_TOLS = {
    "member_shortening_mm": 0.02,
    "bolt_free_span_mean_szz_mpa": 0.03,
    "thread_normal_force_n": 0.03,
}
FORCES_KN = (5., 10., 15., 18., 19., 19.5)
GOVERNING_KN = (18., 19., 19.5)
VALID_REVIEW_DISPOSITIONS = {
    "BLOCK_NUMERICAL_REJECTION",
    "DEFER_GOVERNING_EVIDENCE",
    "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _verified_json(path: Path, expected: str, sidecar: bool = False) -> dict:
    need(path.is_file(), f"Missing pinned source: {path}")
    need(sha256(path) == expected, f"Pinned SHA256 drift: {path}")
    if sidecar:
        side = path.with_suffix(".json.sha256")
        need(side.is_file() and side.read_text(encoding="ascii").strip() == f"{expected}  {path.name}",
             f"SHA sidecar invalid: {path}")
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    need(type(value) is dict, f"Invalid pinned JSON: {path}")
    return value


def _history_complete(value: object, ordinal: int, name: str) -> None:
    need(type(value) is list and len(value) == 20, f"S{ordinal:02d}: {name} must have 20 accepted states")
    times: list[float] = []
    forces: list[float] = []
    for row in value:
        need(type(row) is dict, f"S{ordinal:02d}: malformed {name} history")
        t = float(row["time"])
        force = float(row["mean_clamp_force_n"])
        need(math.isfinite(t) and math.isfinite(force), f"S{ordinal:02d}: nonfinite {name} history")
        times.append(t)
        forces.append(force)
    need(all(a < b for a, b in zip(times, times[1:])), f"S{ordinal:02d}: nonmonotonic {name} time")
    need(all(a < b for a, b in zip(forces, forces[1:])), f"S{ordinal:02d}: nonmonotonic {name} clamp force")


def _flanks_complete(doc: dict, ordinal: int) -> bool:
    diagnostics = doc.get("direct_flank_diagnostics")
    need(type(diagnostics) is dict, f"S{ordinal:02d}: missing flank diagnostics")
    complete = True
    for label in ("production", "global_fine"):
        rows = diagnostics.get(label)
        need(type(rows) is list and len(rows) == 2, f"S{ordinal:02d}: {label} flank count invalid")
        for position, item in zip((19, 20), rows, strict=True):
            need(item["accepted_state_position"] == position, f"S{ordinal:02d}: flank position drift")
            ratio = float(item["dominance_ratio"])
            meets = math.isfinite(ratio) and ratio >= 1 and item["dominant_flank"] == "-Z-normal flank"
            recorded = item["meets_diagnostic_gate"] if "meets_diagnostic_gate" in item else item.get("diagnostic_gate") == "MEETS"
            need(type(recorded) is bool and recorded == meets, f"S{ordinal:02d}: inconsistent flank diagnostic")
            complete &= meets
    return complete


def build_readiness(root: Path) -> dict:
    """Check all 19 sentinel diagnostic sources; return immutable-in-practice JSON data.

    The returned plain dict is a report candidate; it grants no privilege.
    """
    documents = {k: _verified_json(root / rel, pin) for k, (rel, pin) in PINS.items()}
    protocol = documents["protocol"]
    campaign = documents["campaign"]
    review = documents["cohort_review"]
    contract = documents["admission_contract"]
    execution = documents["execution"]

    need(protocol.get("relative_limit") == 0.02, "DA08 target relative limit drift")
    rule = protocol["future_direct_comparison_protocol"]
    need(rule.get("all_selected_sentinels_must_pass") is True, "all-sentinel gate drift")
    need(rule.get("any_failed_sentinel_blocks_cohort_transfer") is True, "failed-sentinel rule drift")
    need(rule.get("any_indeterminate_sentinel_defers_cohort_transfer") is True, "indeterminate-sentinel rule drift")
    need(rule.get("fine_reference_solve_reuse_required") is True, "fine reuse rule drift")
    need(rule.get("duplicate_fine_solve_forbidden") is True, "duplicate fine solve rule drift")
    need(rule.get("relative_limit") == 0.02, "DA08 comparison tolerance drift")
    need(protocol["future_region_transfer_rule"].get("extrapolation_forbidden") is True,
         "extrapolation prohibition drift")
    need(protocol["future_region_transfer_rule"].get("cross_material_transfer_forbidden") is True,
         "material transfer prohibition drift")
    need(protocol.get("target_field") == "member_shortening_mm", "target name drift")
    need(contract["canonical_sample_schema"]["validation"]["target_specific_numerical_certification_required"] is True,
         "DA08 admission requirement drift")
    need(contract["canonical_sample_schema"]["validation"]["numerical_certification_relative_limit"] == 0.02,
         "DA08 admission tolerance drift")

    need(campaign.get("case_count") == 19 and len(campaign.get("cases", [])) == 19,
         "Campaign sentinel count drift")
    need(campaign.get("numerical_certificates_issued") == 0, "Campaign already claims certificate")
    need(campaign.get("dataset_admission_performed") is False, "Campaign claims admission")
    need(len(execution.get("cases", [])) == 19, "DA08 execution population drift")
    need(len(protocol.get("cohorts", [])) == len(review.get("cohorts", [])) == 11,
         "DA08 cohort population drift")
    need(review.get("formal_certification_issued") is not True, "Review claims formal certificate")
    need(review["governance"]["formal_case_certificates_issued"] == 0,
         "Review formal certificate counter changed")
    need(review["governance"]["dataset_admissions_authorized"] == 0,
         "Review admission counter changed")

    rows = {int(item["ordinal"]): item for item in campaign["cases"]}
    executions = {int(item["ordinal"]): item for item in execution["cases"]}
    need(len(rows) == len(executions) == 19 and
         set(rows) == set(executions) == set(range(1, 20)), "Duplicate/missing sentinel identity")

    sentinel_rows: list[dict[str, Any]] = []
    by_hash: dict[str, dict] = {}
    for ordinal in range(1, 20):
        meta, exe = rows[ordinal], executions[ordinal]
        need(meta["case_id"] == exe["case_id"] and meta["case_hash"] == exe["case_hash"],
             f"S{ordinal:02d}: campaign/execution identity conflict")
        src = root / "simulations/staging/phase3_da08_numerical_diagnostics" / f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json"
        doc = _verified_json(src, meta["diagnostic_sha256"], sidecar=True)
        need(doc.get("case_id") == meta["case_id"] and doc.get("case_hash") == meta["case_hash"],
             f"S{ordinal:02d}: diagnostic case drift")
        need(doc.get("status") == "FINAL_DIAGNOSTIC_ONLY" and doc.get("certification_issued") is False,
             f"S{ordinal:02d}: invalid diagnostic authority")
        need(doc.get("source_mesh_sha256") == meta["source_mesh_sha256"] and
             doc.get("fine_mesh_sha256") == meta["fine_mesh_sha256"],
             f"S{ordinal:02d}: source/fine mesh identity drift")
        need(doc.get("governing_diagnostic_disposition") == meta["disposition"],
             f"S{ordinal:02d}: campaign disposition mismatch")
        _history_complete(doc["production_history"], ordinal, "production")
        _history_complete(doc["global_fine_history"], ordinal, "global-fine")
        flank_pass = _flanks_complete(doc, ordinal)
        numerical = review_comparisons(doc["metrics"], tolerances=METRIC_TOLS,
                                       target="member_shortening_mm", forces_kn=FORCES_KN,
                                       governing_forces_kn=GOVERNING_KN)
        # A diagnostic flank failure blocks formal review even if point bands support.
        status = (numerical.status if flank_pass else
                  "BLOCK_DIRECT_FLANK_GATE" if numerical.all_points_supported else numerical.status)
        if meta["disposition"] == "S1_SUPPORTS_CONFIRMATION":
            need(numerical.governing_supported and flank_pass,
                 f"S{ordinal:02d}: supporting campaign status contradicts computed governing evidence")
        if meta.get("v2_provenance_sha256") is not None:
            companion = root / "simulations/staging/phase3_da08_numerical_diagnostics" / f"da08_s{ordinal:02d}_source_mesh_provenance_v2.json"
            lineage = _verified_json(companion, meta["v2_provenance_sha256"], sidecar=True)
            need(lineage["paired_diagnostic_sha256"] == meta["diagnostic_sha256"],
                 f"S{ordinal:02d}: recovered lineage mismatch")
            need(lineage.get("numerical_certification_issued") is False,
                 f"S{ordinal:02d}: recovered lineage false certificate")
        counts = Counter(v for metric in numerical.metrics for v in metric.point_verdicts)
        for verdict in ("support", "reject", "indeterminate", "out_of_domain"):
            need(meta["point_counts"].get(verdict, 0) == counts.get(verdict, 0),
                 f"S{ordinal:02d}: numerical point count drift")
        need(sum(counts.values()) == 18, f"S{ordinal:02d}: incomplete 3-metric point grid")
        record = {
            "ordinal": ordinal,
            "case_id": meta["case_id"],
            "case_hash": meta["case_hash"],
            "diagnostic_sha256": meta["diagnostic_sha256"],
            "source_mesh_sha256": meta["source_mesh_sha256"],
            "fine_mesh_sha256": meta["fine_mesh_sha256"],
            "numerical_screen_status": status,
            "flank_diagnostic_gate": "SUPPORT" if flank_pass else "BLOCK",
            "screening_exception_count": sum(v != "support" for m in numerical.metrics for i,v in enumerate(m.point_verdicts) if FORCES_KN[i] not in GOVERNING_KN),
            "governing_exception_count": sum(v != "support" for m in numerical.metrics for i,v in enumerate(m.point_verdicts) if FORCES_KN[i] in GOVERNING_KN),
            "point_verdict_counts": dict(sorted(counts.items())),
            "rejection_or_deferral_reasons": list(numerical.reasons),
            "formal_numerical_certification_issued": False,
            "dataset_admission_authorized": False,
        }
        sentinel_rows.append(record)
        need(record["case_hash"] not in by_hash, "Duplicate case hash in sentinel campaign")
        by_hash[record["case_hash"]] = record

    cohorts: list[dict[str, Any]] = []
    seen: set[int] = set()
    for number, (frozen, reviewed) in enumerate(zip(protocol["cohorts"], review["cohorts"], strict=True), 1):
        need(reviewed.get("cohort_number") == number, f"C{number:02d}: cohort numbering drift")
        for name in ("thread_designation", "member_material_id", "radial_regime"):
            need(frozen[name] == reviewed[name], f"C{number:02d}: {name} differs from frozen protocol")
        members = [by_hash[s["case_hash"]] for s in frozen["sentinels"]]
        ordinals = [m["ordinal"] for m in members]
        need(ordinals == reviewed["sentinel_ordinals"], f"C{number:02d}: selected sentinel population drift")
        need(set(ordinals).isdisjoint(seen), f"C{number:02d}: repeated sentinel across cohorts")
        seen.update(ordinals)
        need(set(m["source_mesh_sha256"] for m in members) == set(reviewed["source_mesh_hashes"]),
             f"C{number:02d}: mesh provenance population differs")
        need([m["diagnostic_sha256"] for m in members] == reviewed["sentinel_diagnostic_sha256"],
             f"C{number:02d}: diagnostic SHA lineage differs")
        disposition = reviewed["review_disposition"]
        need(disposition in VALID_REVIEW_DISPOSITIONS, f"C{number:02d}: unexpected review disposition")
        need(reviewed["formal_certification_issued"] is False and
             reviewed["transfer_authorized"] is False and
             reviewed["admission_authorized"] is False,
             f"C{number:02d}: review pretends to issue authority")
        all_ready = all(m["numerical_screen_status"] == "READY_FOR_AUTHORIZED_FORMAL_REVIEW_ONLY" for m in members)
        if disposition == "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY":
            need(all_ready, f"C{number:02d}: candidate fails full numerical comparison or flank gate")
        else:
            need(not all_ready, f"C{number:02d}: noncandidate unexpectedly ready")
        cohorts.append({
            "cohort_number": number,
            "thread_designation": reviewed["thread_designation"],
            "member_material_id": reviewed["member_material_id"],
            "radial_regime": reviewed["radial_regime"],
            "selected_sentinel_ordinals": ordinals,
            "frozen_review_disposition": disposition,
            "formal_review_readiness": (
                "READY_FOR_AUTHORIZED_FORMAL_REVIEW_ONLY" if all_ready else "NOT_READY"
            ),
            "formal_certification_issued": False,
            "cohort_transfer_authorized": False,
            "dataset_admission_authorized": False,
        })
    need(seen == set(range(1, 20)), "Selected sentinel cohort coverage incomplete")
    need(dict(Counter(c["frozen_review_disposition"] for c in cohorts)) == review["dispositions"],
         "Frozen cohort disposition distribution altered")
    ready = [c["cohort_number"] for c in cohorts if c["formal_review_readiness"] == "READY_FOR_AUTHORIZED_FORMAL_REVIEW_ONLY"]
    need(ready == [5, 7], "Known candidate cohorts changed unexpectedly; refuse uncontrolled upgrade")
    need([c["selected_sentinel_ordinals"] for c in cohorts if c["cohort_number"] in ready] == [[10], [13]],
         "Candidate sentinel identities changed unexpectedly")
    return {
        "schema": "threadrom.phase4.m3a_da08_formal_review_readiness.v1",
        "record_status": "COMPLETE_NON_AUTHORIZING_READINESS_ASSESSMENT",
        "target": "member_shortening_mm",
        "target_relative_limit": protocol["relative_limit"],
        "comparison_force_grid_kn": list(FORCES_KN),
        "governing_force_grid_kn": list(GOVERNING_KN),
        "frozen_input_pins": {name: {"relative_path": rel, "sha256": pin} for name, (rel, pin) in sorted(PINS.items())},
        "sentinel_count": 19,
        "cohort_count": 11,
        "certification_review_candidate_cohorts": ready,
        "certification_review_candidate_ordinals": [10, 13],
        "sentinels": sentinel_rows,
        "cohorts": cohorts,
        "governance": {
            "formal_numerical_certificates_issued": 0,
            "cohort_transfers_authorized": 0,
            "dataset_admissions_authorized": 0,
            "model_training_authorized": False,
            "solver_executed": False,
            "holdouts_accessed": False,
            "phase3_evidence_modified": False,
            "formal_issuer_authority": "NOT_PROVIDED_BY_NON_AUTHORIZING_DIAGNOSTIC_RECORDS",
        },
    }


def canonical_json_bytes(report: dict) -> bytes:
    return (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
