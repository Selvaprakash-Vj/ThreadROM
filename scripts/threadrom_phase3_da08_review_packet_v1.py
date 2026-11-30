"""ThreadROM DA08 Phase 3 closure-readiness review packet.

Reads previously governed evidence and creates ONE immutable, non-authoritative
review packet. Never executes a solver, certifies a case, modifies datasets,
or authorizes cohort transfer or ROM training.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(r"D:\ThreadROM")
DOCS = ROOT / "docs/phase3_rom_dataset_admission"
OUT = ROOT / "simulations/staging/phase3_da08_numerical_diagnostics"
CAMPAIGN = OUT / "da08_19_sentinel_diagnostic_campaign_v2.json"
EXECUTION = DOCS / "member_shortening_v1.da08_execution_reconciliation.json"
PROTOCOL = DOCS / "member_shortening_v1.da08_sentinel_protocol.json"
RUNNER_V1 = ROOT / "scripts/run_phase3_da08_multisize_diagnostic_v1.py"
RECOVERY_V2 = ROOT / "scripts/run_phase3_da08_provenance_recovery_v2.py"
POLICY = ROOT / "config/fem_vv06_s1.toml"
OUTPUT = OUT / "da08_phase3_closure_readiness_review_v1.json"

PINS = {
    CAMPAIGN: "9c0decef9dac0f377dfb954fbb104e59500f1c5bfc9415aa47728ef626c4ad7c",
    EXECUTION: "ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b",
    PROTOCOL: "540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54",
    RUNNER_V1: "d2d29ec6e5d809af9be4d1faec45e9995ac67e82a7ae91c54f229957538f767d",
    RECOVERY_V2: "4525703638640f05e0fbbf3c8cecf2cc2958f61c1007c3fe36d9196be47aee33",
    POLICY: "8db299eec9cf653fdbc15454b34d885f9b97382443d176b024ae11bb9307e671",
}

EXPECTED_METRICS = {
    "member_shortening_mm": 0.02,
    "bolt_free_span_mean_szz_mpa": 0.03,
    "thread_normal_force_n": 0.03,
}
FORCES = (5.0, 10.0, 15.0, 18.0, 19.0, 19.5)
GOVERNING = (18.0, 19.0, 19.5)
RECOVERED_ORDINALS = (1, 3, 6, 7, 8, 9)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_pair(path: Path, expected_sha: str | None = None) -> str:
    sidecar = path.with_suffix(".json.sha256")
    require(path.is_file() and sidecar.is_file(), f"Missing evidence pair: {path}")
    actual = sha256(path)
    require(
        sidecar.read_text(encoding="ascii").strip() == f"{actual}  {path.name}",
        f"Sidecar mismatch: {path.name}",
    )
    if expected_sha is not None:
        require(actual == expected_sha, f"SHA drift: {path.name}")
    return actual


def verify_history(history: list, ordinal: int, label: str) -> None:
    require(len(history) == 20, f"S{ordinal:02d}: {label} history not 20 states")
    times = [float(x["time"]) for x in history]
    forces = [float(x["mean_clamp_force_n"]) for x in history]
    require(all(math.isfinite(x) for x in times + forces), f"S{ordinal:02d}: invalid {label} states")
    require(all(a < b for a, b in zip(times, times[1:])), f"S{ordinal:02d}: nonmonotonic {label} time")
    require(all(a < b for a, b in zip(forces, forces[1:])), f"S{ordinal:02d}: nonmonotonic {label} force")


def assess_case(ordinal: int, report_case: dict, authority: dict) -> dict:
    source = OUT / f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json"
    digest = verify_pair(source, report_case["diagnostic_sha256"])
    data = load(source)
    require(
        data["case_id"] == report_case["case_id"] == authority["case_id"]
        and data["case_hash"] == report_case["case_hash"] == authority["case_hash"],
        f"S{ordinal:02d}: authority identity mismatch",
    )
    require(data.get("certification_issued") is False and data.get("status") == "FINAL_DIAGNOSTIC_ONLY", f"S{ordinal:02d}: unauthorized certificate claim")
    require(data["source_mesh_sha256"] == report_case["source_mesh_sha256"], f"S{ordinal:02d}: source mesh identity drift")
    require(data["fine_mesh_sha256"] == report_case["fine_mesh_sha256"], f"S{ordinal:02d}: fine mesh identity drift")
    verify_history(data["production_history"], ordinal, "production")
    verify_history(data["global_fine_history"], ordinal, "global-fine")

    require(set(data["metrics"]) == set(EXPECTED_METRICS), f"S{ordinal:02d}: metric schema drift")
    counts = Counter()
    non_support = []
    governing_verdicts = []
    missing_governing = []

    for metric, tolerance in EXPECTED_METRICS.items():
        metric_data = data["metrics"][metric]
        require(abs(float(metric_data["tolerance"]) - tolerance) < 1e-12, f"S{ordinal:02d}: metric tolerance drift")
        points = metric_data["comparison_points"]
        require(len(points) == len(FORCES), f"S{ordinal:02d}: force grid incomplete")
        for point, force in zip(points, FORCES, strict=True):
            is_governing = force in GOVERNING
            require(abs(float(point["force_kn"]) - force) < 1e-9 and point["governing"] is is_governing, f"S{ordinal:02d}: force grid changed")
            verdict = point.get("point_verdict")
            if verdict is None:
                require(point.get("status") == "OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN", f"S{ordinal:02d}: invalid absent verdict")
                counts["out_of_domain"] += 1
                if is_governing:
                    missing_governing.append({"metric": metric, "force_kn": force})
                continue
            band = point["relative_difference_band"]
            lower = float(band["lower_relative_difference"])
            upper = float(band["upper_relative_difference"])
            require(math.isfinite(lower) and math.isfinite(upper) and 0 <= lower <= upper, f"S{ordinal:02d}: invalid uncertainty band")
            expected = "support" if upper <= tolerance else "reject" if lower > tolerance else "indeterminate"
            require(verdict == expected, f"S{ordinal:02d}: inconsistent verdict {metric} at {force} kN")
            counts[verdict] += 1
            if is_governing:
                governing_verdicts.append(verdict)
            if verdict != "support":
                non_support.append({
                    "metric": metric,
                    "force_kn": force,
                    "governing": is_governing,
                    "verdict": verdict,
                    "lower_percent": 100.0 * lower,
                    "upper_percent": 100.0 * upper,
                    "frozen_tolerance_percent": 100.0 * tolerance,
                })

    all_flanks_meet = True
    for label in ("production", "global_fine"):
        rows = data["direct_flank_diagnostics"][label]
        require(len(rows) == 2, f"S{ordinal:02d}: missing {label} flank observations")
        for expected_position, row in zip((19, 20), rows, strict=True):
            require(row["accepted_state_position"] == expected_position, f"S{ordinal:02d}: flank-state position drift")
            ratio = float(row["dominance_ratio"])
            meets = math.isfinite(ratio) and ratio >= 1.0 and row["dominant_flank"] == "-Z-normal flank"
            recorded = row["meets_diagnostic_gate"] if "meets_diagnostic_gate" in row else row.get("diagnostic_gate") == "MEETS"
            require(recorded == meets, f"S{ordinal:02d}: flank result inconsistent")
            all_flanks_meet &= meets

    require(counts["support"] + counts["reject"] + counts["indeterminate"] + counts["out_of_domain"] == 18, f"S{ordinal:02d}: point population incomplete")
    require(report_case["point_counts"].get("support", 0) == counts["support"] and report_case["point_counts"].get("reject", 0) == counts["reject"] and report_case["point_counts"].get("out_of_domain", 0) == counts["out_of_domain"], f"S{ordinal:02d}: campaign count drift")
    disposition = data["governing_diagnostic_disposition"]
    require(disposition == report_case["disposition"], f"S{ordinal:02d}: campaign disposition drift")

    if missing_governing:
        require(disposition == "S1_GOVERNING_FORCE_DOMAIN_INCOMPLETE", f"S{ordinal:02d}: incomplete domain not marked")
        action = "DEFER_GOVERNING_FORCE_COVERAGE"
    elif any(x == "reject" for x in governing_verdicts):
        require(disposition == "S1_REJECTS_MEDIUM_FOR_P04", f"S{ordinal:02d}: governing reject not recorded")
        action = "BLOCK_MEDIUM_CONFIRMATION"
    elif any(x != "support" for x in governing_verdicts):
        action = "REVIEW_GOVERNING_INDETERMINATE"
    elif not all_flanks_meet:
        action = "BLOCK_DIRECT_FLANK_GATE"
    elif any(not x["governing"] for x in non_support):
        action = "HOLD_SCREENING_EXCEPTION_REVIEW"
    else:
        require(disposition == "S1_SUPPORTS_CONFIRMATION", f"S{ordinal:02d}: unexpected supporting disposition")
        action = "CANDIDATE_FOR_FORMAL_REVIEW_ONLY"

    if disposition == "S1_SUPPORTS_CONFIRMATION":
        require(len(governing_verdicts) == 9 and all(x == "support" for x in governing_verdicts) and all_flanks_meet, f"S{ordinal:02d}: unsupported confirmation claim")

    lineage_sha = report_case.get("v2_provenance_sha256")
    if ordinal in RECOVERED_ORDINALS:
        path = OUT / f"da08_s{ordinal:02d}_source_mesh_provenance_v2.json"
        verify_pair(path, lineage_sha)
        companion = load(path)
        require(companion["paired_diagnostic_sha256"] == digest and companion["source_mesh_sha256"] == data["source_mesh_sha256"] and companion["numerical_certification_issued"] is False, f"S{ordinal:02d}: recovery lineage invalid")
        if ordinal == 1:
            require(companion["historical_generalized_mesh_reuse_certified"] is False, "S01: historical reuse improperly certified")
    else:
        require(lineage_sha is None, f"S{ordinal:02d}: unexpected historical adapter SHA")

    return {
        "ordinal": ordinal,
        "case_id": data["case_id"],
        "case_hash": data["case_hash"],
        "diagnostic_sha256": digest,
        "source_mesh_sha256": data["source_mesh_sha256"],
        "fine_mesh_sha256": data["fine_mesh_sha256"],
        "historical_provenance_sha256": lineage_sha,
        "vv06_s1_diagnostic_disposition": disposition,
        "closure_readiness_action": action,
        "point_counts": dict(counts),
        "missing_governing": missing_governing,
        "non_support_assessable_points": non_support,
        "direct_flank_diagnostic_meets": all_flanks_meet,
        "formal_numeric_certificate_issued": False,
        "cohort_transfer_authorized": False,
        "dataset_admission_authorized": False,
    }


def write_once(path: Path, payload: dict) -> tuple[str, str]:
    raw = (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    sidecar = path.with_suffix(".json.sha256")
    if path.exists() or sidecar.exists():
        require(path.is_file() and sidecar.is_file() and path.read_bytes() == raw, "Existing review package differs; refusing overwrite")
        verify_pair(path, digest)
        return digest, "VERIFIED_EXISTING"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    with sidecar.open("xb") as stream:
        stream.write(f"{digest}  {path.name}\n".encode("ascii"))
    verify_pair(path, digest)
    return digest, "CREATED"


def main() -> None:
    print("=" * 92, flush=True)
    print("THREADROM - PHASE 3 DA08 GOVERNED CLOSURE READINESS REVIEW V1", flush=True)
    print("READS EXISTING DIAGNOSTICS - NO SOLVER - NO NUMERICAL CERTIFICATION", flush=True)
    print("NO DATASET / ATLAS MUTATION - NO PHASE 3 CLOSURE ISSUED", flush=True)
    print("=" * 92, flush=True)

    for path, expected in PINS.items():
        require(path.is_file() and sha256(path) == expected, f"Frozen input drift: {path}")
    verify_pair(CAMPAIGN, PINS[CAMPAIGN])
    print("PASS: Frozen policy, protocol, execution authority and 19-case report", flush=True)

    campaign = load(CAMPAIGN)
    authorities = load(EXECUTION)["cases"]
    require(len(authorities) == 19 and campaign["case_count"] == 19, "Frozen case count changed")
    index = {int(x["ordinal"]): x for x in authorities}
    report_index = {int(x["ordinal"]): x for x in campaign["cases"]}
    require(sorted(index) == list(range(1, 20)) and sorted(report_index) == list(range(1, 20)) and len(report_index) == 19, "Ordinal membership mismatch")
    require(campaign["status"] == "DIAGNOSTIC_COMPLETE_NOT_NUMERICALLY_CERTIFIED" and campaign["numerical_certificates_issued"] == 0 and campaign["dataset_admission_performed"] is False and campaign["phase3_closure_issued"] is False, "Unexpected campaign authority claim")

    assessed = []
    for ordinal in range(1, 20):
        item = assess_case(ordinal, report_index[ordinal], index[ordinal])
        assessed.append(item)
        print(f"S{ordinal:02d} | {item['vv06_s1_diagnostic_disposition']} | {item['closure_readiness_action']}", flush=True)

    count = Counter(x["closure_readiness_action"] for x in assessed)
    disposition_count = Counter(x["vv06_s1_diagnostic_disposition"] for x in assessed)
    require(dict(disposition_count) == campaign["dispositions"], "Campaign disposition totals drift")
    require(count["CANDIDATE_FOR_FORMAL_REVIEW_ONLY"] == 5 and count["HOLD_SCREENING_EXCEPTION_REVIEW"] == 1 and count["BLOCK_MEDIUM_CONFIRMATION"] == 3 and count["DEFER_GOVERNING_FORCE_COVERAGE"] == 10 and len(assessed) == 19, "Unexpected known 19-case disposition pattern; review required")

    source_mesh_groups = defaultdict(list)
    for item in assessed:
        source_mesh_groups[item["source_mesh_sha256"]].append(item["ordinal"])
    shared = [sorted(values) for values in source_mesh_groups.values() if len(values) > 1]
    shared.sort()
    require(shared == [[1, 6], [10, 13], [11, 15], [12, 14], [17, 19]], "Shared mesh lineage population drift")

    actions_needed = [
        "Review five S1-supporting sentinels for formal case-level certification; no automatic certificate issued",
        "Resolve S14 non-governing 5-kN member-shortening rejection; no unqualified all-point PASS claim",
        "Preserve S11/S12/S15 governing member-shortening rejections; block related medium-mesh confirmation and transfers until governed resolution",
        "Defer ten insufficient-force cases under frozen 18/19/19.5-kN governing targets; do not extrapolate or silently move targets",
        "Review five shared source-mesh groups and historical S01 D-BND-001 reuse limitation prior to cohort transfer",
        "Map sentinels to frozen cohorts and the pre-numerically eligible source population using the governed DA08/DA10 contracts; this packet does not infer or authorize training admission",
        "Issue explicit signed/governed certification, cohort-transfer, admissibility, and bounded Phase 3 closure records only through the existing approved governance workflow",
    ]
    packet = {
        "schema": "threadrom.phase3_da08_closure_readiness_review.v1",
        "status": "REVIEW_PACKET_COMPLETE_FORMAL_PHASE3_CLOSURE_NOT_ISSUED",
        "scope": "DA08 frozen 19-sentinel paired numerical diagnostics; case-level readiness only",
        "frozen_input_sha256": {str(path.relative_to(ROOT)).replace('\\', '/'): digest for path, digest in PINS.items()},
        "known_case_count": 19,
        "diagnostic_disposition_totals": dict(sorted(disposition_count.items())),
        "closure_readiness_action_totals": dict(sorted(count.items())),
        "shared_source_mesh_ordinal_groups": shared,
        "cases": assessed,
        "remaining_governed_decisions": actions_needed,
        "claims_not_made": [
            "DA08 numerical certification",
            "S14 all-points numerical support",
            "cohort transfer approval",
            "DA10 training admission",
            "ROM training readiness",
            "Phase 3 closure",
            "universal applicability",
        ],
        "governance": {
            "solver_executed": False,
            "frozen_acceptance_criteria_changed": False,
            "holdout_accessed": False,
            "numerical_certificates_issued": 0,
            "cohort_transfer_authorized": False,
            "rom_dataset_admission_authorized": False,
            "atlas_mutated": False,
            "phase3_closure_issued": False,
        },
    }
    checksum, disposition = write_once(OUTPUT, packet)
    print("\n=== REVIEW PACKAGE ===", flush=True)
    for key, number in sorted(count.items()):
        print(f"{key}: {number}", flush=True)
    print("Shared meshes:", shared, flush=True)
    print("Review package:", OUTPUT.relative_to(ROOT), flush=True)
    print("Report disposition:", disposition, flush=True)
    print("SHA256:", checksum, flush=True)
    print("Formal case certificates: ZERO", flush=True)
    print("Cohort transfer / dataset admission / Phase 3 closure: NOT AUTHORIZED", flush=True)
    print("Solver executions: ZERO", flush=True)
    print("CLOSURE READINESS REVIEW PACKAGE COMPLETE", flush=True)


if __name__ == "__main__":
    main()
