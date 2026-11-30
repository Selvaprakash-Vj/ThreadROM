"""Governed DA08 execution reconciliation.

Default mode is read-only. --issue independently hashes every artifact
and creates an immutable execution-level certificate.
No FEM execution, physical certification, or dataset mutation.
"""

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from threadrom.postprocessing.calculix_nonlinear_progress import (
    parse_convergence_iterations,
    parse_status_increments,
)

DOCS = ROOT / "docs/phase3_rom_dataset_admission"
SIM = ROOT / "simulations/staging/phase3_da08_fine_reference"

AUTHORITIES = {
    "campaign": (
        "member_shortening_v1.da08_fine_reference_campaign.json",
        "c5cf32cf65129d190fc7a468d104c54965b3991d8b7df409a7b7c0388e0a0b3b",
    ),
    "serial": (
        "member_shortening_v1.da08_fine_reference_solver_launch_authorization.json",
        "ec95fa65dab101c30d477b01eb8310638b3898f34f910c91fe099ad027346e41",
    ),
    "parallel": (
        "member_shortening_v1.da08_parallel_execution_amendment.json",
        "da454873833f7847b546542022da3fc6e04a1810daab8a434340279fbd992141",
    ),
    "continuation": (
        "member_shortening_v1.da08_parallel_continuation_authorization.json",
        "c77ba3c25b5423aa683c781eb9102e5775bbdae229202413bcd1dfcedb8d8be4",
    ),
}

EXPECTED_ROLES = {
    "cvg", "dat", "frd", "input_deck",
    "sta", "stderr", "stdout",
}


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve(relative):
    candidate = Path(relative)
    require(not candidate.is_absolute(), "Absolute evidence path")
    path = (ROOT / candidate).resolve()
    require(path.is_relative_to(ROOT), "Evidence path escapes repository")
    return path


def reference_ok(reference, path, expected_sha):
    require(
        resolve(reference["relative_path"]) == path.resolve(),
        "Authority reference path mismatch: " + str(path),
    )
    require(
        reference["sha256"] == expected_sha,
        "Authority reference SHA mismatch: " + str(path),
    )


def reconcile(full_hash):
    authority_data = {}
    authority_identity = {}

    for name, (filename, expected_sha) in AUTHORITIES.items():
        path = DOCS / filename
        require(path.is_file(), f"Missing authority: {filename}")
        require(digest(path) == expected_sha, f"SHA mismatch: {filename}")
        authority_data[name] = load(path)
        authority_identity[name] = {
            "relative_path": path.relative_to(ROOT).as_posix(),
            "sha256": expected_sha,
        }

    campaign = authority_data["campaign"]
    auth = authority_data["serial"]

    sentinels = {int(c["ordinal"]): c for c in campaign["cases"]}
    cases = {int(c["ordinal"]): c for c in auth["cases"]}

    require(len(campaign["cases"]) == len(sentinels) == 19,
            "Campaign membership invalid")
    require(len(auth["cases"]) == len(cases) == 19,
            "Authorization membership invalid")
    require(set(cases) == set(sentinels) == set(range(1, 20)),
            "Ordinal membership mismatch")

    manifest_paths = list(
        SIM.glob("trm_fem_*/solver/*/fem_run_manifest.json")
    )
    execution_paths = list(
        SIM.glob("trm_fem_*/solver/*/da08_fine_reference_execution.json")
    )
    manifests = {p.parent.name: p for p in manifest_paths}
    executions = {p.parent.name: p for p in execution_paths}
    run_ids = {c["fine_reference_run_id"] for c in cases.values()}

    require(len(run_ids) == 19, "Duplicate authorized run ID")
    require(len(manifest_paths) == len(manifests) == 19,
            "Manifest population mismatch")
    require(len(execution_paths) == len(executions) == 19,
            "Execution population mismatch")
    require(set(manifests) == set(executions) == run_ids,
            "Unexpected or missing execution evidence")

    records = []
    totals = Counter()
    lanes = Counter()

    print("\n=== DA08 GOVERNED EXECUTION RECONCILIATION ===", flush=True)
    print("Mode:", "FULL-HASH ISSUANCE" if full_hash else "READ-ONLY CHECK")
    print("PASS: Four frozen authority SHA256 values")

    for ordinal in range(1, 20):
        case = cases[ordinal]
        sentinel = sentinels[ordinal]
        run_id = case["fine_reference_run_id"]

        require(case["case_id"] == sentinel["case_id"],
                f"{ordinal:02d} case ID mismatch")
        require(case["case_hash"] == sentinel["case_hash"],
                f"{ordinal:02d} case hash mismatch")

        mp = manifests[run_id]
        ep = executions[run_id]
        require(mp.parent == ep.parent,
                f"{ordinal:02d} evidence directory mismatch")

        manifest = load(mp)
        execution = load(ep)

        require(execution["ordinal"] == ordinal,
                f"{ordinal:02d} execution ordinal mismatch")
        require(execution["record_status"] == "FINAL_SOLVED",
                f"{ordinal:02d} execution status mismatch")
        require(
            execution["disposition"] == "DA08_FINE_REFERENCE_FEM_SUCCEEDED",
            f"{ordinal:02d} execution disposition mismatch",
        )
        require(execution["target_id"] == "member_shortening_v1",
                f"{ordinal:02d} target mismatch")

        for field in (
            "case_id", "case_hash", "case_run_id", "fine_reference_run_id"
        ):
            require(execution["case"][field] == case[field],
                    f"{ordinal:02d} {field} mismatch")

        reference_ok(
            execution["authorization"],
            DOCS / AUTHORITIES["serial"][0],
            AUTHORITIES["serial"][1],
        )

        if ordinal <= 5:
            lane = "V2_SERIAL"
            require("parallel_execution_amendment" not in execution,
                    f"{ordinal:02d} unexpected parallel amendment")
            require("parallel_continuation_authorization" not in execution,
                    f"{ordinal:02d} unexpected continuation")

        elif ordinal in (6, 13):
            lane = "V3_PARALLEL_PROOF"
            require("parallel_execution_amendment" in execution,
                    f"{ordinal:02d} missing parallel amendment")
            require("parallel_continuation_authorization" not in execution,
                    f"{ordinal:02d} unexpected continuation")

        else:
            lane = "V4_CONTINUATION"
            require("parallel_execution_amendment" in execution,
                    f"{ordinal:02d} missing parallel amendment")
            require("parallel_continuation_authorization" in execution,
                    f"{ordinal:02d} missing continuation")

        if lane != "V2_SERIAL":
            reference_ok(
                execution["parallel_execution_amendment"],
                DOCS / AUTHORITIES["parallel"][0],
                AUTHORITIES["parallel"][1],
            )

        if lane == "V4_CONTINUATION":
            reference_ok(
                execution["parallel_continuation_authorization"],
                DOCS / AUTHORITIES["continuation"][0],
                AUTHORITIES["continuation"][1],
            )

        manifest_sha = digest(mp)
        require(execution["manifest"]["sha256"] == manifest_sha,
                f"{ordinal:02d} manifest SHA mismatch")
        require(resolve(execution["manifest"]["relative_path"]) == mp.resolve(),
                f"{ordinal:02d} manifest path mismatch")

        require(manifest["run_id"] == run_id,
                f"{ordinal:02d} run mismatch")
        require(manifest["job_name"] == run_id,
                f"{ordinal:02d} job mismatch")
        require(manifest["case_hash"] == case["case_hash"],
                f"{ordinal:02d} manifest case mismatch")
        require(manifest["disposition"] == "succeeded",
                f"{ordinal:02d} solver disposition mismatch")
        require(manifest["return_code"] == 0,
                f"{ordinal:02d} solver return code mismatch")
        require(manifest["job_finished"] is True,
                f"{ordinal:02d} solver completion mismatch")
        require(manifest["accepted_increment_count"] == 20,
                f"{ordinal:02d} increment count mismatch")
        require(manifest["final_step"] == 1,
                f"{ordinal:02d} final step mismatch")
        require(manifest["final_increment"] == 20,
                f"{ordinal:02d} final increment mismatch")

        for field, value in (
            ("accepted_increment_count", 20),
            ("return_code", 0),
            ("job_finished", True),
        ):
            require(execution["manifest"][field] == value,
                    f"{ordinal:02d} execution manifest claim mismatch")

        require(
            execution["deck"]["relative_path"] == case["deck_relative_path"]
            and execution["deck"]["sha256"] == case["deck_sha256"],
            f"{ordinal:02d} deck declaration mismatch",
        )

        deck = resolve(case["deck_relative_path"])
        require(deck.is_file(), f"{ordinal:02d} missing authorized deck")

        artifacts = manifest["artifacts"]
        indexed = {a["role"]: a for a in artifacts}
        require(len(artifacts) == len(indexed) == 7,
                f"{ordinal:02d} duplicate artifact roles")
        require(set(indexed) == EXPECTED_ROLES,
                f"{ordinal:02d} artifact role mismatch")

        paths = {}

        for role, artifact in indexed.items():
            path = resolve(artifact["relative_path"])
            require(path.is_file(), f"{ordinal:02d} missing {role}")
            require(path.parent == mp.parent.resolve(),
                    f"{ordinal:02d} {role} directory mismatch")
            require(path.stat().st_size == artifact["size_bytes"],
                    f"{ordinal:02d} {role} size mismatch")

            if full_hash or role in ("sta", "cvg"):
                require(digest(path) == artifact["sha256"],
                        f"{ordinal:02d} {role} SHA mismatch")

            paths[role] = path
            totals["artifact_files"] += 1
            totals["artifact_bytes"] += artifact["size_bytes"]

        if full_hash:
            require(digest(deck) == case["deck_sha256"],
                    f"{ordinal:02d} authorized deck SHA mismatch")

        for role in ("sta", "dat", "frd"):
            output = execution["outputs"][role]
            artifact = indexed[role]
            for field in ("relative_path", "sha256", "size_bytes"):
                require(output[field] == artifact[field],
                        f"{ordinal:02d} {role} output mismatch")

        accepted = parse_status_increments(
            paths["sta"].read_text(encoding="utf-8", errors="replace")
        )
        convergence = parse_convergence_iterations(
            paths["cvg"].read_text(encoding="utf-8", errors="replace")
        )

        require(len(accepted) == 20,
                f"{ordinal:02d} accepted history mismatch")
        previous = -math.inf

        for index, point in enumerate(accepted, 1):
            require(point.step == 1 and point.increment == index,
                    f"{ordinal:02d} increment sequence mismatch")
            require(point.attempt >= 1 and point.iterations >= 1,
                    f"{ordinal:02d} attempt/iteration invalid")
            require(math.isfinite(point.total_time)
                    and point.total_time > previous,
                    f"{ordinal:02d} nonmonotonic history")
            require(math.isfinite(point.increment_time)
                    and point.increment_time > 0,
                    f"{ordinal:02d} increment time invalid")
            previous = point.total_time

        require(abs(accepted[-1].total_time - 1.0) <= 1e-8,
                f"{ordinal:02d} final time mismatch")

        cvg_keys = {(p.step, p.increment) for p in convergence}
        require(
            all((p.step, p.increment) in cvg_keys for p in accepted),
            f"{ordinal:02d} incomplete CVG history",
        )

        for key in (
            "dataset_mutation", "fem_atlas_mutated",
            "holdout_access", "rom_training", "w06_mutated"
        ):
            require(execution["governance"][key] is False,
                    f"{ordinal:02d} governance violation: {key}")

        totals["accepted_increments"] += len(accepted)
        totals["convergence_records"] += len(convergence)
        lanes[lane] += 1

        records.append({
            "ordinal": ordinal,
            "case_id": case["case_id"],
            "case_hash": case["case_hash"],
            "run_id": run_id,
            "lane": lane,
            "execution_record_sha256": digest(ep),
            "manifest_sha256": manifest_sha,
            "deck_sha256": case["deck_sha256"],
            "reference_mesh": sentinel["reference_mesh"],
            "artifacts": artifacts,
            "accepted_increments": len(accepted),
            "convergence_records": len(convergence),
            "maximum_accepted_attempt": max(p.attempt for p in accepted),
            "final_normalized_time": accepted[-1].total_time,
        })

        print(
            f"PASS {ordinal:02d}/19 | {lane:<18} | "
            f"20 accepted | CVG {len(convergence):3d} | {run_id}",
            flush=True,
        )

    require(dict(lanes) == {
        "V2_SERIAL": 5,
        "V3_PARALLEL_PROOF": 2,
        "V4_CONTINUATION": 12,
    }, "Execution lane coverage mismatch")

    require(totals["accepted_increments"] == 380,
            "Aggregate increment mismatch")
    require(totals["artifact_files"] == 133,
            "Artifact population mismatch")

    certificate = {
        "schema": "threadrom.da08_execution_reconciliation.v1",
        "record_status": "FINAL",
        "disposition": "DA08_FINE_REFERENCE_EXECUTION_RECONCILED",
        "target_id": "member_shortening_v1",
        "scope": "EXECUTION_EVIDENCE_ONLY",
        "numerical_certification": "NOT_ASSESSED",
        "bound_authorities": authority_identity,
        "implementation_sha256": digest(Path(__file__)),
        "artifact_byte_hashes_independently_verified": full_hash,
        "counts": {
            "runs": 19,
            "accepted_increments": totals["accepted_increments"],
            "convergence_records": totals["convergence_records"],
            "artifact_files": totals["artifact_files"],
            "artifact_bytes": totals["artifact_bytes"],
            "execution_lanes": dict(sorted(lanes.items())),
        },
        "cases": records,
        "governance": {
            "solver_execution": False,
            "dataset_mutation": False,
            "fem_atlas_mutation": False,
            "w06_mutation": False,
            "holdout_access": False,
            "numerical_certification_performed": False,
        },
    }

    return certificate


def issue(certificate):
    path = DOCS / (
        "member_shortening_v1.da08_execution_reconciliation.json"
    )
    sidecar = path.with_name(path.name + ".sha256")

    content = (
        json.dumps(certificate, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode("utf-8")
    checksum = hashlib.sha256(content).hexdigest()
    sidecar_content = f"{checksum}  {path.name}\n".encode("ascii")

    if path.exists() or sidecar.exists():
        require(path.is_file() and sidecar.is_file(),
                "Incomplete prior certificate/sidecar pair")
        require(path.read_bytes() == content,
                "Existing certificate differs. Refusing overwrite")
        require(sidecar.read_bytes() == sidecar_content,
                "Existing SHA sidecar differs. Refusing overwrite")
        print("Disposition: EXISTING_IDENTICAL")
    else:
        with path.open("xb") as stream:
            stream.write(content)
        with sidecar.open("xb") as stream:
            stream.write(sidecar_content)
        print("Disposition: CREATED")

    print("Certificate:", path.relative_to(ROOT))
    print("Certificate SHA256:", checksum)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--issue", action="store_true")
    args = parser.parse_args()

    certificate = reconcile(full_hash=args.issue)

    print("\n=== SUMMARY ===")
    print(json.dumps(certificate["counts"], indent=2))
    print("Execution reconciliation: PASS")

    if args.check:
        print("Certificate written: NO")
        print("Full artifact rehash: NO")
        print("Status: READY_FOR_ISSUANCE_REVIEW")
    else:
        issue(certificate)

    print("Numerical certification: NOT ASSESSED")


if __name__ == "__main__":
    main()