"""DA08 S04 complete three-metric diagnostic; no certification authority."""

import dataclasses
import gc
import hashlib
import json
import math
import sys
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

CASE = "trm_fem_4ccebbc35697"
SOURCE = CASE + "_cal_02"
FINE = CASE + "_da08_fine_ref_01"

SIM = ROOT / "simulations/staging"
DOCS = ROOT / "docs/phase3_rom_dataset_admission"

OUTPUT = (
    SIM / "phase3_da08_numerical_diagnostics"
    / "da08_s04_three_metric_diagnostic_v1.json"
)

METRICS = (
    (
        "member_shortening_mm",
        "member_shortening_relative",
        "displacement_dataset_sequence",
    ),
    (
        "bolt_free_span_mean_szz_mpa",
        "bolt_free_span_mean_szz_relative",
        "stress_dataset_sequence",
    ),
    (
        "thread_normal_force_n",
        "thread_normal_force_relative",
        "stress_dataset_sequence",
    ),
)


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def get_case(certificate, ordinal=4):
    rows = [
        r for r in certificate["cases"]
        if int(r["ordinal"]) == ordinal
    ]
    require(len(rows) == 1, "Invalid sentinel membership")
    return rows[0]


def artifact_paths(directory, run_id, artifacts):
    indexed = {a["role"]: a for a in artifacts}
    require(len(indexed) == len(artifacts), "Duplicate artifact role")

    paths = {}

    for role in ("frd", "sta", "dat"):
        require(role in indexed, f"Missing artifact: {role}")

        path = directory / f"{run_id}.{role}"
        evidence = indexed[role]

        require(path.is_file(), f"Missing {role}")
        require(
            path.stat().st_size == evidence["size_bytes"],
            f"{role} artifact size mismatch",
        )

        # Original FRD hashes have already been independently certified.
        # Avoid rehashing gigabytes unnecessarily.
        if role != "frd":
            require(
                sha(path) == evidence["sha256"],
                f"{role} artifact hash mismatch",
            )

        paths[role] = path

    return paths


def physical_history(
    *,
    label,
    mesh_path,
    mesh_level,
    paths,
    flank_increments,
    transfer,
    contact,
    extraction_policy,
):
    print(f"\n=== EXTRACT {label} ===", flush=True)

    mesh_data = read_grouped_complete_joint_mesh(
        mesh_path,
        dataclasses.replace(transfer, mesh_level=mesh_level),
    )

    history = extract_fem_physics_result_history(
        mesh_data=mesh_data,
        policy=extraction_policy,
        frd_path=paths["frd"],
        sta_path=paths["sta"],
        dat_path=paths["dat"],
        contact_pairs=contact.contact_pairs,
        flank_increments=flank_increments,
    )

    require(len(history) == 20, f"{label}: expected 20 states")

    prev_time = -math.inf
    prev_force = -math.inf

    for position, point in enumerate(history, 1):
        if label == "PRODUCTION":
            expected_identity = (position, 1)
        else:
            expected_identity = (1, position)

        require(
            (point.step, point.increment) == expected_identity,
            f"{label}: unexpected solver identity at {position}",
        )
        require(
            math.isfinite(point.time)
            and point.time > prev_time,
            f"{label}: nonmonotonic accepted time",
        )
        require(
            math.isfinite(point.mean_clamp_force_n)
            and point.mean_clamp_force_n > prev_force,
            f"{label}: nonmonotonic realized clamp force",
        )

        for name, _, _ in METRICS:
            require(
                math.isfinite(getattr(point, name)),
                f"{label}: nonfinite {name}",
            )

        prev_time = point.time
        prev_force = point.mean_clamp_force_n

    print(
        f"PASS: 20 states, final force {prev_force/1000:.6f} kN",
        flush=True,
    )

    del mesh_data
    gc.collect()
    return history


def direct_flank_evidence(history, policy, label):
    required = tuple(policy["flank_gate"]["required_increments"])
    threshold = float(
        policy["flank_gate"]["minimum_dominance_ratio"]
    )
    expected = policy["flank_gate"]["expected_dominant_flank"]

    require(required == (19, 20), "Unexpected frozen flank positions")

    rows = []

    for position in required:
        point = history[position - 1]
        state = point.thread_flank_state

        require(state is not None, f"{label}: flank evidence missing")

        positive = state.positive_z_flank.force_proxy_n
        negative = state.negative_z_flank.force_proxy_n

        require(
            math.isfinite(positive)
            and math.isfinite(negative)
            and positive > 0,
            f"{label}: invalid flank force proxies",
        )

        ratio = negative / positive

        require(
            state.dominant_flank_name == expected,
            f"{label}: unexpected dominant flank",
        )
        require(
            math.isfinite(ratio) and ratio >= threshold,
            f"{label}: dominance ratio below threshold",
        )

        result = {
            "accepted_state_position": position,
            "step": point.step,
            "increment": point.increment,
            "time": point.time,
            "dominant_flank": state.dominant_flank_name,
            "positive_force_proxy_n": positive,
            "negative_force_proxy_n": negative,
            "dominance_ratio": ratio,
            "threshold": threshold,
            "diagnostic_gate": "MEETS",
        }

        rows.append(result)

        print(
            f"PASS {label} flank state {position}: "
            f"-Z/+Z={ratio:.6f}",
            flush=True,
        )

    return rows


def metric_points(history, metric, sequence_field):
    return tuple(
        Vv06S1HistoryPoint(
            force_n=p.mean_clamp_force_n,
            response_value=getattr(p, metric),
            dataset_sequence=getattr(p, sequence_field),
            step=p.step,
            increment=p.increment,
            time=p.time,
        )
        for p in history
    )


def provenance(estimate):
    return {
        "kind": estimate.kind.value,
        "value": estimate.value,
        "uncertainty": estimate.uncertainty,
        "linear_value": estimate.linear_value,
        "quadratic_value": estimate.quadratic_value,
        "lower_dataset_sequence": estimate.lower_dataset_sequence,
        "upper_dataset_sequence": estimate.upper_dataset_sequence,
        "lower_step": estimate.lower_step,
        "upper_step": estimate.upper_step,
        "lower_increment": estimate.lower_increment,
        "upper_increment": estimate.upper_increment,
        "lower_time": estimate.lower_time,
        "upper_time": estimate.upper_time,
        "lower_force_n": estimate.lower_force_n,
        "upper_force_n": estimate.upper_force_n,
        "interpolation_fraction": estimate.interpolation_fraction,
    }


def main():
    print("=" * 94, flush=True)
    print("THREADROM - DA08 S04 COMPLETE THREE-METRIC DIAGNOSTIC", flush=True)
    print("NO SOLVER - NO CERTIFICATION - NO DATASET/ATLAS MUTATION", flush=True)
    print("=" * 94, flush=True)

    require(
        not OUTPUT.exists() and not OUTPUT.with_suffix(
            ".json.sha256"
        ).exists(),
        "Diagnostic already exists; refusing overwrite/reprocessing",
    )

    certificate_path = DOCS / (
        "member_shortening_v1.da08_execution_reconciliation.json"
    )

    require(
        sha(certificate_path) ==
        "ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b",
        "Execution certificate SHA drift",
    )

    cert_case = get_case(load(certificate_path))

    require(cert_case["run_id"] == FINE, "Fine run drift")

    policy_path = ROOT / "config/fem_vv06_s1.toml"
    require(
        sha(policy_path) ==
        "8db299eec9cf653fdbc15454b34d885f9b97382443d176b024ae11bb9307e671",
        "Numerical policy SHA drift",
    )

    source_pins = {
        "src/threadrom/factory/fem_result_extraction.py":
            "657debfbb41a9fdee75d72f03250ca01f4c6f9fdf73224c79d1e58a0f3158b37",
        "src/threadrom/factory/fem_vv06_s1.py":
            "b06023a67b35d546c36f9b288ed4c2cb06f668cd4245049e4a549fa2a8c48e90",
        "config/complete_joint_calculix_transfer.toml":
            "121af0418b5ed9b7970c4b22ebb7f518f09b730444712955f277059622ba3283",
        "config/complete_joint_contact.toml":
            "20166d76272dce2d2afaecccd1ebae022621c8710d53cc7d33604c0f8a3fd0ac",
    }

    for relative, expected in source_pins.items():
        require(
            sha(ROOT / relative) == expected,
            f"Frozen source drift: {relative}",
        )

    policy = load_vv06_s1_policy(policy_path)

    require(
        not policy.allow_extrapolation,
        "Unexpected extrapolation allowance",
    )

    fine_root = SIM / "phase3_da08_fine_reference"
    fine_dir = fine_root / CASE / "solver" / FINE

    execution_path = fine_dir / "da08_fine_reference_execution.json"
    require(
        sha(execution_path) == cert_case["execution_record_sha256"],
        "Fine execution record SHA drift",
    )

    fine_paths = artifact_paths(
        fine_dir, FINE, cert_case["artifacts"]
    )

    source_wave = (
        SIM / "phase3_diversified_doe/TRM-DDOE-001/W05"
    )

    source_dir = (
        source_wave / "solver_preparation" / CASE / SOURCE
    )

    manifest_path = source_dir / "fem_run_manifest.json"
    manifest = load(manifest_path)

    require(manifest["run_id"] == SOURCE, "Source run mismatch")
    require(
        manifest["case_hash"] == cert_case["case_hash"],
        "Source case hash mismatch",
    )
    require(
        manifest["job_finished"] is True
        and manifest["return_code"] == 0
        and manifest["accepted_increment_count"] == 20,
        "Source execution not complete",
    )

    source_paths = artifact_paths(
        source_dir, SOURCE, manifest["artifacts"]
    )

    fine_mesh_certificate = load(
        fine_root / "da08_fine_reference_mesh_preparation_certificate.json"
    )
    fine_mesh_row = get_case(fine_mesh_certificate)

    require(
        fine_mesh_row["case_hash"] == cert_case["case_hash"],
        "Fine mesh case mismatch",
    )

    fine_mesh = ROOT / fine_mesh_row["mesh_relative_path"]
    require(
        sha(fine_mesh) == fine_mesh_row["mesh_sha256"],
        "Fine mesh hash drift",
    )

    source_prep = load(
        source_dir / "w05_adaptive_preparation.json"
    )

    require(
        source_prep["case_hash"] == cert_case["case_hash"],
        "Source preparation identity mismatch",
    )

    medium_mesh = ROOT / source_prep["mesh"]["relative_path"]
    require(
        sha(medium_mesh) == source_prep["mesh"]["sha256"],
        "Production mesh hash drift",
    )

    transfer = load_complete_joint_calculix_transfer_definition(
        ROOT / "config/complete_joint_calculix_transfer.toml"
    )
    contact = load_complete_joint_contact_definition(
        ROOT / "config/complete_joint_contact.toml"
    )
    extraction_policy = load_fem_result_extraction_policy(
        ROOT / "config/fem_result_extraction.toml"
    )

    with policy_path.open("rb") as handle:
        import tomllib
        frozen_config = tomllib.load(handle)

    print("\nPASS: Frozen input authorities verified", flush=True)

    fine_history = physical_history(
        label="GLOBAL-FINE",
        mesh_path=fine_mesh,
        mesh_level="fine",
        paths=fine_paths,
        flank_increments=(19, 20),
        transfer=transfer,
        contact=contact,
        extraction_policy=extraction_policy,
    )

    source_history = physical_history(
        label="PRODUCTION",
        mesh_path=medium_mesh,
        mesh_level="medium",
        paths=source_paths,
        flank_increments=(1,),
        transfer=transfer,
        contact=contact,
        extraction_policy=extraction_policy,
    )

    require(
        math.isclose(
            source_history[-1].mean_clamp_force_n,
            20001.273333333334,
            rel_tol=0,
            abs_tol=0.1,
        ),
        "Source accepted clamp force mismatch",
    )

    flanks = {
        "production": direct_flank_evidence(
            source_history, frozen_config, "PRODUCTION"
        ),
        "global_fine": direct_flank_evidence(
            fine_history, frozen_config, "GLOBAL-FINE"
        ),
    }

    assessments = {}
    all_governing_verdicts = []

    print("\n=== FROZEN THREE-METRIC COMPARISON ===", flush=True)

    for metric, tolerance_field, sequence_field in METRICS:
        tolerance = float(
            getattr(policy.response_tolerances, tolerance_field)
        )

        medium_points = metric_points(
            source_history, metric, sequence_field
        )
        fine_points = metric_points(
            fine_history, metric, sequence_field
        )

        results = []

        print(
            f"\nMETRIC: {metric} | tolerance={100*tolerance:.2f}%",
            flush=True,
        )

        for force_kn in policy.comparison_preload_kn:
            force_n = force_kn * 1000.0

            require(
                medium_points[0].force_n <= force_n <= medium_points[-1].force_n
                and fine_points[0].force_n <= force_n <= fine_points[-1].force_n,
                f"{metric}: {force_kn} kN outside paired force domain",
            )

            medium = interpolate_response_at_force(
                points=medium_points,
                target_force_n=force_n,
                allow_extrapolation=False,
            )
            fine = interpolate_response_at_force(
                points=fine_points,
                target_force_n=force_n,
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
                band=band,
                tolerance=tolerance,
            )

            governing = force_kn in policy.governing_preload_kn

            if governing:
                all_governing_verdicts.append(verdict)

            results.append({
                "force_kn": force_kn,
                "governing": governing,
                "production": provenance(medium),
                "global_fine": provenance(fine),
                "relative_difference_band": dataclasses.asdict(band),
                "point_verdict": verdict.value,
            })

            print(
                f"{force_kn:5g} kN | "
                f"nominal={100*band.nominal_relative_difference:9.5f}% | "
                f"upper={100*band.upper_relative_difference:9.5f}% | "
                f"{verdict.value.upper()}",
                flush=True,
            )

        assessments[metric] = {
            "tolerance": tolerance,
            "comparison_points": results,
        }

    overall = derive_overall_disposition(
        tuple(all_governing_verdicts)
    )

    print("\n=== FULL GOVERNING NUMERICAL DIAGNOSTIC ===", flush=True)
    print("All governing metric-point verdicts:", len(all_governing_verdicts))
    print("Diagnostic disposition:", overall.value, flush=True)

    def history_record(point):
        return {
            "step": point.step,
            "increment": point.increment,
            "time": point.time,
            "mean_clamp_force_n": point.mean_clamp_force_n,
            "member_shortening_mm": point.member_shortening_mm,
            "bolt_free_span_mean_szz_mpa": point.bolt_free_span_mean_szz_mpa,
            "thread_normal_force_n": point.thread_normal_force_n,
            "displacement_dataset_sequence":
                point.displacement_dataset_sequence,
            "stress_dataset_sequence":
                point.stress_dataset_sequence,
        }

    evidence = {
        "schema": "threadrom.da08_s04_three_metric_diagnostic.v1",
        "status": "FINAL_DIAGNOSTIC_ONLY",
        "certification_issued": False,
        "target_id": "member_shortening_v1",
        "case_id": cert_case["case_id"],
        "case_hash": cert_case["case_hash"],
        "execution_certificate_sha256": sha(certificate_path),
        "implementation_sha256": sha(Path(__file__)),
        "vv06_policy_sha256": sha(policy_path),
        "extraction_policy_sha256": sha(
            ROOT / "config/fem_result_extraction.toml"
        ),
        "source_manifest_sha256": sha(manifest_path),
        "fine_execution_record_sha256": sha(execution_path),
        "source_mesh_sha256": sha(medium_mesh),
        "fine_mesh_sha256": sha(fine_mesh),
        "transfer_binding": "TEMPLATE_BASED_NOT_YET_QUALIFIED",
        "production_history": [
            history_record(p) for p in source_history
        ],
        "global_fine_history": [
            history_record(p) for p in fine_history
        ],
        "direct_flank_diagnostics": flanks,
        "metrics": assessments,
        "governing_diagnostic_disposition": overall.value,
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
        json.dumps(
            evidence,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        ) + "\n"
    ).encode("utf-8")

    checksum = hashlib.sha256(content).hexdigest()

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("xb") as stream:
        stream.write(content)

    sidecar = OUTPUT.with_suffix(".json.sha256")
    with sidecar.open("xb") as stream:
        stream.write(
            f"{checksum}  {OUTPUT.name}\n".encode("ascii")
        )

    require(sha(OUTPUT) == checksum, "Written evidence SHA mismatch")

    print("\n=== IMMUTABLE DIAGNOSTIC EVIDENCE ===", flush=True)
    print("Disposition: CREATED", flush=True)
    print("Path:", OUTPUT.relative_to(ROOT), flush=True)
    print("SHA256:", checksum, flush=True)
    print("Numerical certification issued: NO", flush=True)
    print("Dataset / Atlas mutated: NO", flush=True)
    print("Solver executed: NO", flush=True)


if __name__ == "__main__":
    main()