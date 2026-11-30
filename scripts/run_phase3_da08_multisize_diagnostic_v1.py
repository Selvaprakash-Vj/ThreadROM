"""DA08 multi-size three-metric diagnostic runner.

Reads existing FEM results only. Creates write-once diagnostic
evidence; never grants numerical certification or dataset admission.
"""

import argparse
import ast
import dataclasses
import hashlib
import json
import math
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from threadrom.solver.complete_joint_calculix_transfer import (
    load_complete_joint_calculix_transfer_definition,
    read_grouped_complete_joint_mesh,
)
from threadrom.solver.complete_joint_contact import (
    load_complete_joint_contact_definition,
)
from threadrom.factory.fem_result_extraction import (
    load_fem_result_extraction_policy,
    extract_fem_physics_result_history,
)
from threadrom.factory.fem_vv06_s1 import (
    Vv06S1HistoryPoint,
    load_vv06_s1_policy,
    interpolate_response_at_force,
    derive_relative_difference_band,
    classify_relative_difference_band,
    derive_overall_disposition,
)
from threadrom.postprocessing.calculix_nonlinear_progress import (
    parse_status_increments,
)

SIM = ROOT / "simulations/staging"
DOCS = ROOT / "docs/phase3_rom_dataset_admission"
FINE_ROOT = SIM / "phase3_da08_fine_reference"
OUTPUT_DIR = SIM / "phase3_da08_numerical_diagnostics"

CERT_SHA = (
    "ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b"
)

PINS = {
    "config/fem_vv06_s1.toml":
        "8db299eec9cf653fdbc15454b34d885f9b97382443d176b024ae11bb9307e671",
    "config/complete_joint_calculix_transfer.toml":
        "121af0418b5ed9b7970c4b22ebb7f518f09b730444712955f277059622ba3283",
    "config/complete_joint_contact.toml":
        "20166d76272dce2d2afaecccd1ebae022621c8710d53cc7d33604c0f8a3fd0ac",
    "src/threadrom/factory/fem_result_extraction.py":
        "657debfbb41a9fdee75d72f03250ca01f4c6f9fdf73224c79d1e58a0f3158b37",
    "src/threadrom/factory/fem_vv06_s1.py":
        "b06023a67b35d546c36f9b288ed4c2cb06f668cd4245049e4a549fa2a8c48e90",
}

METRICS = (
    ("member_shortening_mm",
     "member_shortening_relative",
     "displacement_dataset_sequence"),
    ("bolt_free_span_mean_szz_mpa",
     "bolt_free_span_mean_szz_relative",
     "stress_dataset_sequence"),
    ("thread_normal_force_n",
     "thread_normal_force_relative",
     "stress_dataset_sequence"),
)


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve(relative):
    p = Path(relative)
    require(not p.is_absolute(), "Absolute evidence path")
    result = (ROOT / p).resolve()
    require(result.is_relative_to(ROOT), "Evidence path escape")
    return result


def case_row(document, ordinal):
    rows = [
        row for row in document["cases"]
        if int(row["ordinal"]) == ordinal
    ]
    require(len(rows) == 1, f"Ordinal {ordinal}: identity ambiguous")
    return rows[0]


def artifact_paths(directory, run_id, artifacts):
    indexed = {a["role"]: a for a in artifacts}
    require(len(indexed) == len(artifacts), "Duplicate artifact roles")

    paths = {}

    for role in ("frd", "dat", "sta"):
        require(role in indexed, f"{run_id}: missing {role} evidence")

        record = indexed[role]
        path = directory / f"{run_id}.{role}"

        require(path.is_file(), f"{run_id}: missing {role}")
        require(
            path.stat().st_size == record["size_bytes"],
            f"{run_id}: {role} size mismatch",
        )

        if "relative_path" in record:
            require(
                resolve(record["relative_path"]) == path.resolve(),
                f"{run_id}: {role} path mismatch",
            )

        # Fine FRDs are bound to the already issued execution
        # certificate. Source FRDs are bound to their manifests.
        # We recheck small DAT/STA hashes and all file sizes.
        if role != "frd":
            require(
                sha(path) == record["sha256"],
                f"{run_id}: {role} SHA mismatch",
            )

        paths[role] = path

    return paths


def source_inputs(case_run, source_run, case_hash):
    candidates = [
        path
        for path in SIM.rglob("fem_run_manifest.json")
        if path.parent.name == source_run
        and "phase3_da08_fine_reference" not in path.parts
    ]

    require(
        len(candidates) == 1,
        f"Source manifest count is {len(candidates)}; expected 1",
    )

    manifest_path = candidates[0]
    run_dir = manifest_path.parent
    manifest = load(manifest_path)

    require(manifest["run_id"] == source_run, "Source run drift")
    require(manifest["case_hash"] == case_hash, "Source case drift")
    require(
        manifest["disposition"] == "succeeded"
        and manifest["job_finished"] is True
        and manifest["return_code"] == 0
        and manifest["accepted_increment_count"] == 20,
        "Source execution not complete",
    )

    preparations = []

    for path in sorted(run_dir.glob("*.json")):
        if path.name == "fem_run_manifest.json":
            continue

        try:
            record = load(path)
        except (ValueError, UnicodeError):
            continue

        if not isinstance(record, dict):
            continue

        mesh = record.get("mesh")

        if (
            record.get("case_hash") == case_hash
            and isinstance(mesh, dict)
            and "relative_path" in mesh
            and "sha256" in mesh
        ):
            preparations.append((path, record))

    require(
        len(preparations) == 1,
        "Unable to uniquely bind original source mesh preparation",
    )

    preparation_path, preparation = preparations[0]
    mesh_record = preparation["mesh"]
    mesh_path = resolve(mesh_record["relative_path"])

    require(mesh_path.is_file(), "Source medium mesh absent")
    require(
        sha(mesh_path) == mesh_record["sha256"],
        "Source medium mesh SHA mismatch",
    )
    require(
        "medium" in mesh_path.name.lower(),
        "Source mesh is not identified as medium",
    )

    return {
        "manifest_path": manifest_path,
        "manifest": manifest,
        "preparation_path": preparation_path,
        "mesh_path": mesh_path,
        "run_dir": run_dir,
        "paths": artifact_paths(
            run_dir, source_run, manifest["artifacts"]
        ),
    }


def check_mesh_reader_contract(transfer):
    reader_path = (
        ROOT / "src/threadrom/solver/"
        "complete_joint_calculix_transfer.py"
    )

    tree = ast.parse(reader_path.read_text(encoding="utf-8-sig"))

    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "read_grouped_complete_joint_mesh"
    ]

    require(len(functions) == 1, "Grouped-mesh reader ambiguity")

    fields = {
        node.attr
        for node in ast.walk(functions[0])
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "definition"
    }

    require(
        fields == {
            "element_type",
            "volume_name",
            "required_boundary_groups",
            "minimum_node_count",
            "minimum_element_count",
        },
        "Grouped-mesh reader dependencies changed",
    )

    from threadrom.factory.fem_case_definition_bundle import (
        PHASE2_CERTIFIED_FEM_PROFILE,
    )

    require(
        transfer.element_type ==
        PHASE2_CERTIFIED_FEM_PROFILE.backend.element_type,
        "Original backend/transfer element type mismatch",
    )

    require(
        transfer.element_type == "C3D4",
        "Unexpected first-order element type",
    )


def extract(label, mesh, level, paths, transfer, contact, policy):
    print(f"\n=== {label} PHYSICAL EXTRACTION ===", flush=True)

    accepted = parse_status_increments(
        paths["sta"].read_text(encoding="utf-8", errors="replace")
    )
    require(len(accepted) == 20, f"{label}: 20 states required")

    require(
        len({(p.step, p.increment) for p in accepted}) == 20,
        f"{label}: duplicate solver-state identities",
    )

    flank_increments = tuple(sorted({
        accepted[-2].increment,
        accepted[-1].increment,
    }))

    mesh_data = read_grouped_complete_joint_mesh(
        mesh, dataclasses.replace(transfer, mesh_level=level)
    )

    history = extract_fem_physics_result_history(
        mesh_data=mesh_data,
        policy=policy,
        frd_path=paths["frd"],
        sta_path=paths["sta"],
        dat_path=paths["dat"],
        contact_pairs=contact.contact_pairs,
        flank_increments=flank_increments,
    )

    require(len(history) == 20, f"{label}: history count mismatch")

    previous_time = -math.inf
    previous_force = -math.inf

    for original, point in zip(accepted, history, strict=True):
        require(
            (point.step, point.increment, point.time) ==
            (original.step, original.increment, original.total_time),
            f"{label}: physical-state provenance mismatch",
        )
        require(
            math.isfinite(point.time) and point.time > previous_time,
            f"{label}: nonmonotonic time",
        )
        require(
            math.isfinite(point.mean_clamp_force_n)
            and point.mean_clamp_force_n > previous_force,
            f"{label}: nonmonotonic clamp force",
        )

        for metric, _, _ in METRICS:
            require(
                math.isfinite(getattr(point, metric)),
                f"{label}: invalid {metric}",
            )

        previous_time = point.time
        previous_force = point.mean_clamp_force_n

    require(
        all(p.thread_flank_state is not None for p in history[-2:]),
        f"{label}: final two direct flank observations missing",
    )

    print(
        f"PASS: {len(history)} states | "
        f"{history[-1].mean_clamp_force_n/1000:.5f} kN maximum",
        flush=True,
    )

    return history


def history_record(point):
    return {
        "step": point.step,
        "increment": point.increment,
        "time": point.time,
        "mean_clamp_force_n": point.mean_clamp_force_n,
        "member_shortening_mm": point.member_shortening_mm,
        "bolt_free_span_mean_szz_mpa":
            point.bolt_free_span_mean_szz_mpa,
        "thread_normal_force_n": point.thread_normal_force_n,
        "displacement_dataset_sequence":
            point.displacement_dataset_sequence,
        "stress_dataset_sequence":
            point.stress_dataset_sequence,
    }


def flank_records(history, flank_policy, label):
    required = tuple(flank_policy["required_increments"])
    require(required == (19, 20), "Frozen flank positions changed")

    expected = flank_policy["expected_dominant_flank"]
    threshold = float(flank_policy["minimum_dominance_ratio"])

    results = []

    for position in required:
        point = history[position - 1]
        state = point.thread_flank_state

        require(state is not None, "Missing direct flank state")

        positive = state.positive_z_flank.force_proxy_n
        negative = state.negative_z_flank.force_proxy_n

        require(
            math.isfinite(positive) and math.isfinite(negative),
            "Nonfinite flank force proxy",
        )

        ratio = (
            negative / positive if positive > 0 else None
        )
        passed = (
            ratio is not None
            and math.isfinite(ratio)
            and ratio >= threshold
            and state.dominant_flank_name == expected
        )

        results.append({
            "accepted_state_position": position,
            "step": point.step,
            "increment": point.increment,
            "time": point.time,
            "positive_force_proxy_n": positive,
            "negative_force_proxy_n": negative,
            "dominance_ratio": ratio,
            "dominant_flank": state.dominant_flank_name,
            "meets_diagnostic_gate": passed,
        })

        print(
            f"{label} flank row {position}: "
            f"ratio={ratio} | {'MEETS' if passed else 'NOT MET'}",
            flush=True,
        )

    return results


def interpolation_points(history, metric, sequence):
    return tuple(
        Vv06S1HistoryPoint(
            force_n=p.mean_clamp_force_n,
            response_value=getattr(p, metric),
            dataset_sequence=getattr(p, sequence),
            step=p.step,
            increment=p.increment,
            time=p.time,
        )
        for p in history
    )


def main(ordinal):
    print("=" * 94, flush=True)
    print(f"THREADROM - DA08 MULTI-SIZE THREE-METRIC DIAGNOSTIC - S{ordinal:02d}",
          flush=True)
    print("NO SOLVER - NO CERTIFICATION - NO DATASET ADMISSION", flush=True)
    print("=" * 94, flush=True)

    require(1 <= ordinal <= 19, "Ordinal outside frozen campaign")

    output = OUTPUT_DIR / (
        f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json"
    )
    sidecar = output.with_suffix(".json.sha256")

    if output.exists() or sidecar.exists():
        require(
            output.is_file() and sidecar.is_file(),
            "Incomplete prior diagnostic evidence",
        )
        checksum = sha(output)
        require(
            sidecar.read_text(encoding="ascii").strip()
            == f"{checksum}  {output.name}",
            "Existing diagnostic sidecar mismatch",
        )

        if ordinal == 4:
            require(
                checksum ==
                "586d29bb9a641d4efdcb25dbae3484df45f20dfa20eb93dcebbab104d937bbe8",
                "Original S04 diagnostic changed",
            )

        existing = load(output)
        require(existing.get("certification_issued") is False,
                "Existing diagnostic is not non-authoritative")

        print("Existing evidence: VERIFIED; no reprocessing")
        print("SHA256:", checksum)
        return

    certificate_path = DOCS / (
        "member_shortening_v1.da08_execution_reconciliation.json"
    )
    require(sha(certificate_path) == CERT_SHA,
            "Execution certificate drift")

    certificate = load(certificate_path)
    case = case_row(certificate, ordinal)

    deck_cert = load(
        FINE_ROOT / "da08_fine_reference_deck_preparation_certificate.json"
    )
    deck = case_row(deck_cert, ordinal)

    mesh_cert = load(
        FINE_ROOT / "da08_fine_reference_mesh_preparation_certificate.json"
    )
    mesh = case_row(mesh_cert, ordinal)

    require(
        len({case["case_hash"], deck["case_hash"], mesh["case_hash"]}) == 1,
        "Case-hash identity disagreement",
    )
    require(
        deck["fine_reference_run_id"] == case["run_id"],
        "Fine-run identity mismatch",
    )
    require(
        deck["case_id"] == case["case_id"],
        "Case ID mismatch",
    )

    for relative, expected in PINS.items():
        require(sha(ROOT / relative) == expected,
                f"Frozen input drift: {relative}")

    policy_path = ROOT / "config/fem_vv06_s1.toml"
    policy = load_vv06_s1_policy(policy_path)

    with policy_path.open("rb") as stream:
        frozen = tomllib.load(stream)

    require(policy.allow_extrapolation is False,
            "Frozen no-extrapolation rule changed")

    transfer = load_complete_joint_calculix_transfer_definition(
        ROOT / "config/complete_joint_calculix_transfer.toml"
    )
    check_mesh_reader_contract(transfer)

    contact = load_complete_joint_contact_definition(
        ROOT / "config/complete_joint_contact.toml"
    )
    extraction_policy = load_fem_result_extraction_policy(
        ROOT / "config/fem_result_extraction.toml"
    )

    fine_run = case["run_id"]
    fine_dir = (
        FINE_ROOT / deck["case_run_id"] / "solver" / fine_run
    )

    fine_record_path = (
        fine_dir / "da08_fine_reference_execution.json"
    )
    require(
        sha(fine_record_path) == case["execution_record_sha256"],
        "Fine execution record drift",
    )

    fine_paths = artifact_paths(
        fine_dir, fine_run, case["artifacts"]
    )

    fine_mesh = resolve(mesh["mesh_relative_path"])
    require(
        sha(fine_mesh) == mesh["mesh_sha256"],
        "True-global-fine mesh drift",
    )

    source_run = deck["accepted_source_run_id"]
    source = source_inputs(
        deck["case_run_id"], source_run, case["case_hash"]
    )

    print("\nCase:", case["case_id"], flush=True)
    print("Production:", source_run, flush=True)
    print("Global fine:", fine_run, flush=True)
    print("Source mesh:", source["mesh_path"].relative_to(ROOT),
          flush=True)
    print("Fine mesh:", fine_mesh.relative_to(ROOT), flush=True)
    print("PASS: Source and fine provenance established", flush=True)

    fine_history = extract(
        "GLOBAL-FINE", fine_mesh, "fine", fine_paths,
        transfer, contact, extraction_policy,
    )

    source_history = extract(
        "PRODUCTION", source["mesh_path"], "medium",
        source["paths"], transfer, contact, extraction_policy,
    )

    source_flanks = flank_records(
        source_history, frozen["flank_gate"], "PRODUCTION"
    )
    fine_flanks = flank_records(
        fine_history, frozen["flank_gate"], "GLOBAL-FINE"
    )

    all_flanks_meet = all(
        row["meets_diagnostic_gate"]
        for row in source_flanks + fine_flanks
    )

    assessments = {}
    governing_verdicts = []
    missing_governing = []

    print("\n=== FROZEN THREE-METRIC COMPARISON ===", flush=True)

    for metric, tolerance_name, sequence in METRICS:
        tolerance = float(
            getattr(policy.response_tolerances, tolerance_name)
        )

        medium_points = interpolation_points(
            source_history, metric, sequence
        )
        fine_points = interpolation_points(
            fine_history, metric, sequence
        )

        results = []
        print(f"\n{metric} | tolerance {100*tolerance:.2f}%",
              flush=True)

        for force_kn in policy.comparison_preload_kn:
            target = float(force_kn) * 1000.0
            governing = force_kn in policy.governing_preload_kn

            covered = (
                medium_points[0].force_n <= target <= medium_points[-1].force_n
                and fine_points[0].force_n <= target <= fine_points[-1].force_n
            )

            if not covered:
                results.append({
                    "force_kn": force_kn,
                    "governing": governing,
                    "status": "OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN",
                    "point_verdict": None,
                })

                if governing:
                    missing_governing.append((metric, force_kn))

                print(f"{force_kn:g} kN | OUT OF DOMAIN", flush=True)
                continue

            medium = interpolate_response_at_force(
                points=medium_points,
                target_force_n=target,
                allow_extrapolation=False,
            )
            fine = interpolate_response_at_force(
                points=fine_points,
                target_force_n=target,
                allow_extrapolation=False,
            )

            band = derive_relative_difference_band(
                medium_value=medium.value,
                fine_value=fine.value,
                medium_uncertainty=medium.uncertainty,
                fine_uncertainty=fine.uncertainty,
                epsilon=policy.epsilon,
            )
            verdict = classify_relative_difference_band(
                band=band, tolerance=tolerance
            )

            if governing:
                governing_verdicts.append(verdict)

            results.append({
                "force_kn": force_kn,
                "governing": governing,
                "status": "ASSESSABLE",
                "production": dataclasses.asdict(medium),
                "global_fine": dataclasses.asdict(fine),
                "relative_difference_band": dataclasses.asdict(band),
                "point_verdict": verdict.value,
            })

            print(
                f"{force_kn:g} kN | "
                f"upper={100*band.upper_relative_difference:.5f}% | "
                f"{verdict.value.upper()}",
                flush=True,
            )

        assessments[metric] = {
            "tolerance": tolerance,
            "comparison_points": results,
        }

    if missing_governing:
        disposition = "S1_GOVERNING_FORCE_DOMAIN_INCOMPLETE"
    else:
        require(
            len(governing_verdicts) ==
            len(METRICS) * len(policy.governing_preload_kn),
            "Incomplete governing verdict population",
        )
        disposition = derive_overall_disposition(
            tuple(governing_verdicts)
        ).value

    numerical_disposition = disposition

    if not all_flanks_meet:
        disposition = "S1_FLANK_DIAGNOSTIC_GATE_NOT_MET"

    evidence = {
        "schema": "threadrom.da08_multisize_three_metric_diagnostic.v1",
        "status": "FINAL_DIAGNOSTIC_ONLY",
        "certification_issued": False,
        "target_id": "member_shortening_v1",
        "ordinal": ordinal,
        "case_id": case["case_id"],
        "case_hash": case["case_hash"],
        "source_run_id": source_run,
        "fine_run_id": fine_run,
        "implementation_sha256": sha(Path(__file__)),
        "execution_certificate_sha256": CERT_SHA,
        "vv06_policy_sha256": sha(policy_path),
        "source_manifest_sha256": sha(source["manifest_path"]),
        "source_preparation_sha256": sha(source["preparation_path"]),
        "fine_execution_record_sha256": sha(fine_record_path),
        "source_mesh_sha256": sha(source["mesh_path"]),
        "fine_mesh_sha256": sha(fine_mesh),
        "extraction_binding_scope":
            "MESH_READER_DIAGNOSTIC_NOT_FULL_FEM_CERTIFICATION",
        "frd_integrity_basis":
            "MANIFEST_HASH_AND_SIZE; NO_NEW_FULL_FRD_REHASH",
        "production_history": [
            history_record(p) for p in source_history
        ],
        "global_fine_history": [
            history_record(p) for p in fine_history
        ],
        "direct_flank_diagnostics": {
            "production": source_flanks,
            "global_fine": fine_flanks,
        },
        "metrics": assessments,
        "missing_governing_comparisons": [
            {"metric": m, "force_kn": f}
            for m, f in missing_governing
        ],
        "numerical_point_disposition": numerical_disposition,
        "governing_diagnostic_disposition": disposition,
        "governance": {
            "solver_executed": False,
            "numerical_certification_issued": False,
            "dataset_mutated": False,
            "fem_atlas_mutated": False,
            "holdout_accessed": False,
            "w06_mutated": False,
        },
    }

    content = (
        json.dumps(evidence, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode("utf-8")

    checksum = hashlib.sha256(content).hexdigest()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with output.open("xb") as stream:
        stream.write(content)

    with sidecar.open("xb") as stream:
        stream.write(
            f"{checksum}  {output.name}\n".encode("ascii")
        )

    require(sha(output) == checksum, "Diagnostic write verification failed")

    print("\n=== DIAGNOSTIC RESULT ===", flush=True)
    print("Disposition:", disposition, flush=True)
    print("Evidence:", output.relative_to(ROOT), flush=True)
    print("SHA256:", checksum, flush=True)
    print("Numerical certification issued: NO", flush=True)
    print("Dataset / Atlas mutation: NO", flush=True)
    print("Solver executions: ZERO", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ordinal", type=int, required=True)
    args = parser.parse_args()
    main(args.ordinal)