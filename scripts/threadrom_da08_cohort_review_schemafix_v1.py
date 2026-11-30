import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\ThreadROM")
DOC = ROOT / "docs/phase3_rom_dataset_admission"
DIAG = ROOT / "simulations/staging/phase3_da08_numerical_diagnostics"
PINS = {
    "protocol": (DOC / "member_shortening_v1.da08_sentinel_protocol.json", "540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54"),
    "campaign": (DIAG / "da08_19_sentinel_diagnostic_campaign_v2.json", "9c0decef9dac0f377dfb954fbb104e59500f1c5bfc9415aa47728ef626c4ad7c"),
    "readiness": (DIAG / "da08_phase3_closure_readiness_review_v1.json", "686f09483aeae5fad3d5374a55bec54f77ebd1d01f5e80da9822ad8dd4dd20a3"),
}
OUT = DIAG / "da08_11_cohort_disposition_review_v1.json"


def require(condition, reason):
    if not condition:
        raise RuntimeError("STOP: " + reason)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_sidecar(path):
    require(path.is_file(), f"Missing {path.name}")
    digest = sha(path)
    sidecar = path.with_suffix(".json.sha256")
    require(sidecar.is_file(), f"Missing {sidecar.name}")
    require(sidecar.read_text(encoding="ascii").strip() == f"{digest}  {path.name}",
            f"SHA sidecar mismatch for {path.name}")
    return digest


print("=" * 88)
print("THREADROM - DA08 CORRECTED 11-COHORT DISPOSITION REVIEW")
print("NO SOLVER - NO CERTIFICATION - NO DATASET ADMISSION")
print("=" * 88)

sources = {}
for name, (path, pin) in PINS.items():
    require(path.is_file() and sha(path) == pin, f"Frozen {name} drift")
    sources[name] = load(path)
    print(f"PASS: Frozen {name} pinned")

protocol = sources["protocol"]
campaign = sources["campaign"]
require(protocol["future_direct_comparison_protocol"]["all_selected_sentinels_must_pass"] is True,
        "Frozen all-sentinels gate changed")
require(protocol["future_region_transfer_rule"]["extrapolation_forbidden"] is True,
        "Frozen non-extrapolation gate changed")
require(len(protocol["cohorts"]) == 11, "Frozen cohort count mismatch")
require(campaign["case_count"] == 19 and len(campaign["cases"]) == 19,
        "V2 campaign case count mismatch")
require(campaign["numerical_certificates_issued"] == 0
        and campaign["dataset_admission_performed"] is False,
        "Unexpected campaign authorization")

# V2 contract: diagnostic_sha256, NOT evidence_sha256.
rows = {int(r["ordinal"]): r for r in campaign["cases"]}
require(set(rows) == set(range(1, 20)), "Missing or duplicate campaign ordinal")
observations = {}
by_hash = {}

for i in range(1, 20):
    row = rows[i]
    require("diagnostic_sha256" in row and "disposition" in row,
            f"S{i:02d}: V2 campaign schema mismatch")
    path = DIAG / f"da08_s{i:02d}_three_metric_diagnostic_v1.json"
    digest = verify_sidecar(path)
    obj = load(path)
    require(digest == row["diagnostic_sha256"], f"S{i:02d}: campaign SHA binding mismatch")
    require(obj["case_hash"] == row["case_hash"]
            and obj["case_id"] == row["case_id"]
            and obj["governing_diagnostic_disposition"] == row["disposition"],
            f"S{i:02d}: case identity or disposition mismatch")
    require(obj["certification_issued"] is False, f"S{i:02d}: unexpected certification")
    require(len(obj["production_history"]) == 20
            and len(obj["global_fine_history"]) == 20,
            f"S{i:02d}: incomplete physical history")
    if row.get("v2_provenance_sha256") is not None:
        lineage = DIAG / f"da08_s{i:02d}_source_mesh_provenance_v2.json"
        require(verify_sidecar(lineage) == row["v2_provenance_sha256"],
                f"S{i:02d}: historical provenance SHA mismatch")
        require(load(lineage)["paired_diagnostic_sha256"] == digest,
                f"S{i:02d}: lineage not paired with diagnostic")

    require(set(obj["metrics"]) == {
        "member_shortening_mm", "bolt_free_span_mean_szz_mpa", "thread_normal_force_n"
    }, f"S{i:02d}: metric population mismatch")
    governing = []
    screening = []
    missing = []
    for metric, assessment in obj["metrics"].items():
        points = assessment["comparison_points"]
        require(len(points) == 6, f"S{i:02d}: grid incomplete")
        for p in points:
            force = float(p["force_kn"])
            is_governing = bool(p["governing"])
            require(is_governing == (force in (18.0, 19.0, 19.5)),
                    f"S{i:02d}: governing force flag mismatch")
            verdict = p.get("point_verdict")
            entry = {"metric": metric, "force_kn": force, "verdict": verdict}
            if verdict is None:
                require(p.get("status") == "OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN",
                        f"S{i:02d}: unexplained missing comparison")
                if is_governing:
                    missing.append(entry)
            elif verdict in ("reject", "indeterminate"):
                (governing if is_governing else screening).append(entry)
            else:
                require(verdict == "support", f"S{i:02d}: unrecognized verdict")

    require(obj["case_hash"] not in by_hash, "Duplicate sentinel case hash")
    by_hash[obj["case_hash"]] = i
    observations[i] = {
        "ordinal": i, "case_hash": obj["case_hash"],
        "diagnostic_sha256": digest, "source_mesh_sha256": obj["source_mesh_sha256"],
        "governing_exceptions": governing,
        "screening_exceptions": screening,
        "missing_governing": missing,
    }

print("PASS: 19/19 numerical diagnostics and V2 lineage records verified")

cohort_rows = []
seen = set()
for number, cohort in enumerate(protocol["cohorts"], 1):
    members = []
    for selected in cohort["sentinels"]:
        case_hash = selected["case_hash"]
        require(case_hash in by_hash, f"C{number:02d}: missing selected sentinel")
        ordinal = by_hash[case_hash]
        require(ordinal not in seen, f"S{ordinal:02d}: duplicate cohort membership")
        seen.add(ordinal)
        members.append(observations[ordinal])

    reject = [m["ordinal"] for m in members if any(
        x["verdict"] == "reject" for x in m["governing_exceptions"])]
    screening = [m["ordinal"] for m in members if m["screening_exceptions"]]
    missing = [m["ordinal"] for m in members if m["missing_governing"]]
    indeterminate = [m["ordinal"] for m in members if any(
        x["verdict"] == "indeterminate" for x in m["governing_exceptions"])]

    if reject:
        decision = "BLOCK_NUMERICAL_REJECTION"
    elif screening:
        decision = "HOLD_SCREENING_EXCEPTION"
    elif missing or indeterminate:
        decision = "DEFER_GOVERNING_EVIDENCE"
    else:
        decision = "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY"

    result = {
        "cohort_number": number,
        "thread_designation": cohort["thread_designation"],
        "member_material_id": cohort["member_material_id"],
        "radial_regime": cohort["radial_regime"],
        "candidate_count": cohort["candidate_count"],
        "sentinel_ordinals": [m["ordinal"] for m in members],
        "sentinel_diagnostic_sha256": [m["diagnostic_sha256"] for m in members],
        "source_mesh_hashes": sorted({m["source_mesh_sha256"] for m in members}),
        "governing_rejection_ordinals": reject,
        "screening_exception_ordinals": screening,
        "governing_incomplete_ordinals": missing,
        "governing_indeterminate_ordinals": indeterminate,
        "review_disposition": decision,
        "formal_certification_issued": False,
        "transfer_authorized": False,
        "admission_authorized": False,
    }
    cohort_rows.append(result)
    names = ",".join(f"S{m['ordinal']:02d}" for m in members)
    print(f"C{number:02d} | {names:<15} | {decision}")

require(seen == set(range(1, 20)), "Selected sentinel population incomplete")
counts = dict(sorted(Counter(c["review_disposition"] for c in cohort_rows).items()))
report = {
    "schema": "threadrom.da08_11_cohort_disposition_review.v1",
    "status": "COMPLETE_NON_AUTHORITATIVE_REVIEW",
    "protocol_sha256": PINS["protocol"][1],
    "campaign_sha256": PINS["campaign"][1],
    "closure_readiness_sha256": PINS["readiness"][1],
    "cohort_count": 11,
    "sentinel_count": 19,
    "dispositions": counts,
    "cohorts": cohort_rows,
    "governance": {
        "formal_case_certificates_issued": 0,
        "cohort_transfers_authorized": 0,
        "dataset_admissions_authorized": 0,
        "phase3_closure_issued": False,
        "solver_executed": False,
        "atlas_mutated": False,
    },
}
content = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
digest = hashlib.sha256(content).hexdigest()
sidecar = OUT.with_suffix(".json.sha256")
if OUT.exists() or sidecar.exists():
    require(OUT.is_file() and sidecar.is_file(), "Partial prior review found")
    require(OUT.read_bytes() == content, "Previous cohort review differs")
    require(sidecar.read_text(encoding="ascii").strip() == f"{digest}  {OUT.name}",
            "Previous cohort review SHA sidecar differs")
    print("PASS: Identical cohort review already exists")
else:
    with OUT.open("xb") as f:
        f.write(content)
    with sidecar.open("xb") as f:
        f.write(f"{digest}  {OUT.name}\n".encode("ascii"))
    require(sha(OUT) == digest, "Written review SHA mismatch")
    print("PASS: Write-once cohort review created")

print("Cohorts:", len(cohort_rows), "| Sentinels:", len(seen))
print("Dispositions:", counts)
print("Report:", OUT.relative_to(ROOT))
print("SHA256:", digest)
print("Case certification / cohort transfer / admission / closure: NOT ISSUED")
print("DONE: DA08 COHORT REVIEW")
