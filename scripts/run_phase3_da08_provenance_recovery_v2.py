"""ThreadROM DA08 six-case source provenance adapter and 19-case report.
No FEM execution, certification, or dataset admission.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"D:\ThreadROM")
SIM = ROOT / "simulations/staging"
OUT = SIM / "phase3_da08_numerical_diagnostics"
V1 = ROOT / "scripts/run_phase3_da08_multisize_diagnostic_v1.py"
EXEC = ROOT / "docs/phase3_rom_dataset_admission/member_shortening_v1.da08_execution_reconciliation.json"
V1_SHA = "d2d29ec6e5d809af9be4d1faec45e9995ac67e82a7ae91c54f229957538f767d"
EXEC_SHA = "ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b"
PREVIOUS = {
    4: "586d29bb9a641d4efdcb25dbae3484df45f20dfa20eb93dcebbab104d937bbe8",
    10: "353af1f39862b6cb7d6504482dc0d512dcf2126c4fe85f89a7b43fc010e5a535",
    13: "520b2114f64b3209e19b7fc5ad89e1b2855d7896f6b5ceffe1a1aaa5560adc4d",
    16: "6519d85573f5d9c38b3d599f081d4ac929784919ef534f1fd75838eb23849afc",
}

# Exact source identities and immutable authority hashes from the six-case audit.
SPECS = {
    1: ("trm_fem_0f92f7fbf611", "trm_fem_0f92f7fbf611_cal_02",
        "db4f5abb0986d0527a06fd72849bfc948041448f6a8a320a4aad0a0858028d53",
        "simulations/staging/phase3_diversified_doe/pilot_calibration_preflight/trm_fem_0f92f7fbf611/trm_fem_0f92f7fbf611_cal_02/pilot_adaptive_factory_preflight.json",
        "416a3b5c46a2bf4b4cef85a641f56be09f9cefc61384749d758e118e68e80a77",
        "b7240a132f2db3796aa34f5f4942b08308e9cee2db1c474f8e06230bc9add4a5"),
    3: ("trm_fem_a57f61f13b9d", "trm_fem_a57f61f13b9d_cal_01",
        "eac55af4d11fd8b23203f51c738cac5190cf203b637fb9f5be16169fdcbdfd12",
        "simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W03/solver_preparation/trm_fem_a57f61f13b9d/trm_fem_a57f61f13b9d_cal_01/diversified_doe_trial1_preparation_record.json",
        "1f116a833fad674fe38574df231b6ba04030f0da02826bd74189b34df221298a",
        "73703ccb0746f1fadae9e8d18e2ae940ccdfc5ea1f321c76bbfb8ccbe19d7936"),
    6: ("trm_fem_c563fb7d1ffc", "trm_fem_a5e86e9150fb_cal_02",
        "a5e86e9150fbed8b3b17cd9617c9b78d919124baaa373310fa997f7c9bc72799",
        "simulations/staging/phase3_cp8_production_doe/TRM-PDOE-C01/solver_preparation/trm_fem_a5e86e9150fb/trm_fem_a5e86e9150fb_cal_02/production_doe_calibration_solver_preparation_record.json",
        "608b299e84294b98a7f92d27d28ac57d26eab7acc6c2318f8c3d4d0dc04f88d9",
        "07076fca9b33bc9048ebe956626b97f013a0fa116be94fbbd8a44ee1ef5a6a9b"),
    7: ("trm_fem_98074dd151f9", "trm_fem_132f5f2b9795_cal_02",
        "132f5f2b979503889a4f5a463a705b1f19699adcf55b5ec6cf0df9db48628b3b",
        "simulations/staging/phase3_cp8_production_doe/TRM-PDOE-C01/solver_preparation/trm_fem_132f5f2b9795/trm_fem_132f5f2b9795_cal_02/production_doe_calibration_solver_preparation_record.json",
        "a4a02f22488167303e5f667bcc63fcbb789ffd58c8eed3d7ca79cf4f3d5a6174",
        "2b1d05923b2ee0e3a989e1e481cf148d04bef924c9c9e81a02cb45aed20b5872"),
    8: ("trm_fem_ad490a6674c4", "trm_fem_06046fe91597_cal_02",
        "06046fe91597028e6aa098c1e3d22f8f94e1b50d16b573f89399b8b7a046d396",
        "simulations/staging/phase3_cp8_production_doe/TRM-PDOE-C01/solver_preparation/trm_fem_06046fe91597/trm_fem_06046fe91597_cal_02/production_doe_calibration_solver_preparation_record.json",
        "95a5489c77a492c8d87407f62e42111531edb25989edca6a4af70c100fdaa2b4",
        "286c7d0b2570ab9afdc70eca3e230ad2fa33b0824e23a0528eec0fbe76d2aec7"),
    9: ("trm_fem_08ca9b1a460e", "trm_fem_9d11902c8c53_cal_02",
        "9d11902c8c53632a573986b9a62c63be9299500a32b43698f353fd55a05f5fdc",
        "simulations/staging/phase3_cp8_production_doe/TRM-PDOE-C01/solver_preparation/trm_fem_9d11902c8c53/trm_fem_9d11902c8c53_cal_02/production_doe_calibration_solver_preparation_record.json",
        "3449bc3771e55856144c678fc8d897bf90462f15ee3dd870a5e43fdb0aa018a2",
        "373a0e692485dc13edf3ddc2a22fc4d6cf8200db019da6280ce85159efe79468"),
}
MESH_HASHES = {
    1: "21022f69b866f95da500b821153c5c6dbb7b6269a9f6d91b7047716f20a4971e",
    3: "b3c98973d17b1819b1f001e5c9a33a6da7f74ea9c54e95f63d65dac85fce8348",
    6: "21022f69b866f95da500b821153c5c6dbb7b6269a9f6d91b7047716f20a4971e",
    7: "69c02b7f9086203a347eb86a8ffbd85d9bc1eb35e5c4b8257cdf71298847fc7a",
    8: "43fc4c2ec72ce79f42c6f3afdd03217200479449ddb0d6aea1ff5df3df92929a",
    9: "5676ce41bae8db1cd07f514ad73559d39bb1813603bc47f278a9ad135acb2b7b",
}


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


def within_repo(relative):
    p = Path(relative)
    require(not p.is_absolute(), "Absolute source path forbidden")
    full = (ROOT / p).resolve()
    require(full.is_relative_to(ROOT.resolve()), "Source path escapes repository")
    return full


def check_pins():
    require(V1.is_file() and sha(V1) == V1_SHA, "V1 runner SHA drift")
    require(EXEC.is_file() and sha(EXEC) == EXEC_SHA, "DA08 execution authority SHA drift")
    require(Path(__file__).is_file(), "Recovery implementation is not a file")


def source_lineage(ordinal):
    case_run, run, case_hash, relative, prep_pin, manifest_pin = SPECS[ordinal]
    prep_path = within_repo(relative)
    require(prep_path.is_file() and sha(prep_path) == prep_pin,
            f"S{ordinal:02d}: historical preparation SHA drift")
    prep = load(prep_path)
    manifest_path = prep_path.parent / "fem_run_manifest.json"
    require(manifest_path.is_file() and sha(manifest_path) == manifest_pin,
            f"S{ordinal:02d}: source manifest SHA drift")
    manifest = load(manifest_path)
    require(manifest["run_id"] == run and manifest["case_hash"] == case_hash,
            f"S{ordinal:02d}: manifest run/case mismatch")
    require(manifest["disposition"] == "succeeded"
            and manifest["job_finished"] is True
            and manifest["return_code"] == 0
            and manifest["accepted_increment_count"] == 20,
            f"S{ordinal:02d}: source execution not complete")

    notes = []
    if ordinal == 1:
        require(prep["case_hash"] == case_hash and prep["case_run_id"] == case_run,
                "S01: preflight identity mismatch")
        reuse = prep["historical_mesh_reuse"]
        require(reuse["source_case"] == "D-BND-001"
                and reuse["mesh_sha256"] == MESH_HASHES[1]
                and reuse["generalized_mesh_reuse_certified"] is False,
                "S01: historical reuse contract changed")
        linked_prep_path = within_repo(SPECS[6][3])
        require(sha(linked_prep_path) == SPECS[6][4],
                "S01: source D-BND-001 preparation drift")
        linked = load(linked_prep_path)
        require(linked["case"]["case_id"] == "D-BND-001"
                and linked["prepared_artifacts"]["mesh_sha256"] == reuse["mesh_sha256"]
                and linked["prepared_artifacts"]["step_sha256"] == reuse["step_sha256"],
                "S01: recorded historical mesh/geometry lineage mismatch")
        mesh_record = linked["prepared_artifacts"]
        mesh_relative = mesh_record["mesh_relative_path"]
        mesh_sha = mesh_record["mesh_sha256"]
        notes.append("HISTORICAL_REUSE_FROM_D_BND_001_NOT_GENERALIZED_CERTIFIED")
    elif ordinal == 3:
        case = prep["case"]
        require(case["case_hash"] == case_hash
                and case["case_run_id"] == case_run,
                "S03: nested case identity mismatch")
        mesh_relative = prep["mesh"]["relative_path"]
        mesh_sha = prep["mesh"]["sha256"]
        notes.append("W03_NESTED_CASE_IDENTITY")
    else:
        case = prep["case"]
        require(case["case_hash"] == case_hash
                and case["run_id"] == run.rsplit("_cal_", 1)[0],
                f"S{ordinal:02d}: CP8 original run identity mismatch")
        mesh_policy = case["mesh_policy_name"]
        require(mesh_policy in ("medium", "medium_plus_v1"),
                f"S{ordinal:02d}: unsupported source mesh policy")
        mesh_relative = prep["prepared_artifacts"]["mesh_relative_path"]
        mesh_sha = prep["prepared_artifacts"]["mesh_sha256"]
        require(mesh_policy in Path(mesh_relative).name,
                f"S{ordinal:02d}: source mesh filename/policy mismatch")
        notes.append("CP8_" + mesh_policy.upper() + "_SOURCE_RUN_CAN_DIFFER_FROM_SENTINEL_ID")

    require(mesh_sha == MESH_HASHES[ordinal],
            f"S{ordinal:02d}: mesh SHA differs from pinned audit")
    mesh = within_repo(mesh_relative)
    require(mesh.is_file() and sha(mesh) == mesh_sha,
            f"S{ordinal:02d}: actual source mesh SHA mismatch")

    deck_record = prep["deck"]
    deck = within_repo(deck_record["relative_path"])
    require(deck == (prep_path.parent / f"{run}.inp").resolve(),
            f"S{ordinal:02d}: source input deck does not match accepted run")
    require(deck.is_file() and sha(deck) == deck_record["sha256"],
            f"S{ordinal:02d}: original solver deck SHA mismatch")
    input_roles = [a for a in manifest["artifacts"] if a["role"] == "input_deck"]
    require(len(input_roles) == 1
            and input_roles[0]["sha256"] == deck_record["sha256"],
            f"S{ordinal:02d}: manifest/source deck SHA mismatch")

    return {
        "ordinal": ordinal,
        "case_run_id": case_run,
        "source_run_id": run,
        "case_hash": case_hash,
        "source_manifest_path": manifest_path,
        "source_manifest_sha256": manifest_pin,
        "source_preparation_path": prep_path,
        "source_preparation_sha256": prep_pin,
        "source_mesh_path": mesh,
        "source_mesh_sha256": mesh_sha,
        "source_input_deck_sha256": deck_record["sha256"],
        "lineage_notes": notes,
        "historical_generalized_mesh_reuse_certified": False if ordinal == 1 else None,
        "manifest": manifest,
    }


def diagnostic_path(ordinal):
    return OUT / f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json"


def verify_file_pair(path):
    sidecar = path.with_suffix(".json.sha256")
    require(path.is_file() and sidecar.is_file(), f"Missing evidence pair: {path.name}")
    digest = sha(path)
    require(sidecar.read_text(encoding="ascii").strip() == f"{digest}  {path.name}",
            f"Evidence checksum mismatch: {path.name}")
    return digest


def write_once(path, payload):
    raw = (json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    checksum = hashlib.sha256(raw).hexdigest()
    sidecar = path.with_suffix(".json.sha256")
    if path.exists() or sidecar.exists():
        require(path.is_file() and sidecar.is_file()
                and path.read_bytes() == raw
                and verify_file_pair(path) == checksum,
                f"Existing immutable evidence differs: {path.name}")
        return checksum, "VERIFIED_EXISTING"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    with sidecar.open("xb") as stream:
        stream.write(f"{checksum}  {path.name}\n".encode("ascii"))
    require(verify_file_pair(path) == checksum, "New evidence verification failed")
    return checksum, "CREATED"


def run_ordinal(ordinal):
    check_pins()
    require(ordinal in SPECS, "V2 adapter is restricted to six known ordinals")
    source = source_lineage(ordinal)
    print(f"S{ordinal:02d}: source mesh + deck + manifest pinned", flush=True)
    spec = importlib.util.spec_from_file_location("threadrom_da08_v1_pinned", V1)
    require(spec is not None and spec.loader is not None, "Cannot load pinned V1")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def adapter(case_run, source_run, case_hash):
        require((case_run, source_run, case_hash) ==
                (source["case_run_id"], source["source_run_id"], source["case_hash"]),
                f"S{ordinal:02d}: V1 requested an unexpected source identity")
        return {
            "manifest_path": source["source_manifest_path"],
            "manifest": source["manifest"],
            "preparation_path": source["source_preparation_path"],
            "mesh_path": source["source_mesh_path"],
            "run_dir": source["source_manifest_path"].parent,
            "paths": mod.artifact_paths(
                source["source_manifest_path"].parent,
                source_run,
                source["manifest"]["artifacts"],
            ),
        }

    mod.source_inputs = adapter
    mod.main(ordinal)

    diag_path = diagnostic_path(ordinal)
    diag_sha = verify_file_pair(diag_path)
    diagnostic = load(diag_path)
    require(diagnostic.get("case_hash") == source["case_hash"]
            and diagnostic.get("certification_issued") is False
            and diagnostic.get("source_run_id") == source["source_run_id"]
            and diagnostic.get("source_mesh_sha256") == source["source_mesh_sha256"]
            and diagnostic.get("source_preparation_sha256") == source["source_preparation_sha256"],
            f"S{ordinal:02d}: V1 diagnostic not bound to V2-resolved source")

    companion = {
        "schema": "threadrom.da08_historical_source_mesh_resolution.v2",
        "status": "DIAGNOSTIC_PROVENANCE_ONLY_NOT_CERTIFICATION",
        "ordinal": ordinal,
        "case_id": diagnostic["case_id"],
        "case_hash": source["case_hash"],
        "source_run_id": source["source_run_id"],
        "source_case_run_id": source["case_run_id"],
        "v1_numerical_runner_sha256": V1_SHA,
        "v2_provenance_adapter_sha256": sha(Path(__file__)),
        "execution_authority_sha256": EXEC_SHA,
        "source_manifest_sha256": source["source_manifest_sha256"],
        "source_preparation_sha256": source["source_preparation_sha256"],
        "source_mesh_relative_path": source["source_mesh_path"].relative_to(ROOT).as_posix(),
        "source_mesh_sha256": source["source_mesh_sha256"],
        "source_input_deck_sha256": source["source_input_deck_sha256"],
        "lineage_notes": source["lineage_notes"],
        "historical_generalized_mesh_reuse_certified": source["historical_generalized_mesh_reuse_certified"],
        "paired_diagnostic_sha256": diag_sha,
        "numerical_certification_issued": False,
        "dataset_admission_authorized": False,
        "full_fem_input_equivalence_claimed": False,
        "solver_executed": False,
    }
    companion_path = OUT / f"da08_s{ordinal:02d}_source_mesh_provenance_v2.json"
    companion_sha, status = write_once(companion_path, companion)
    print(f"S{ordinal:02d}: V2 provenance {status}, SHA256={companion_sha}", flush=True)


def verify_diagnostic(ordinal, authority):
    path = diagnostic_path(ordinal)
    digest = verify_file_pair(path)
    if ordinal in PREVIOUS:
        require(digest == PREVIOUS[ordinal], f"S{ordinal:02d}: frozen prior diagnostic changed")
    obj = load(path)
    require(obj.get("case_hash") == authority["case_hash"]
            and obj.get("case_id") == authority["case_id"],
            f"S{ordinal:02d}: case authority mismatch")
    require(obj.get("certification_issued") is False
            and obj.get("status") == "FINAL_DIAGNOSTIC_ONLY"
            and len(obj.get("production_history", [])) == 20
            and len(obj.get("global_fine_history", [])) == 20,
            f"S{ordinal:02d}: diagnostic status/history invalid")

    expected_metrics = {
        "member_shortening_mm": .02,
        "bolt_free_span_mean_szz_mpa": .03,
        "thread_normal_force_n": .03,
    }
    require(set(obj["metrics"]) == set(expected_metrics), f"S{ordinal:02d}: metrics mismatch")
    counts = Counter()
    exceptions = []
    for metric, tolerance in expected_metrics.items():
        measure = obj["metrics"][metric]
        require(abs(float(measure["tolerance"]) - tolerance) < 1e-12,
                f"S{ordinal:02d}: tolerance drift")
        points = measure["comparison_points"]
        require(len(points) == 6, f"S{ordinal:02d}: force grid not complete")
        for row, force in zip(points, (5., 10., 15., 18., 19., 19.5), strict=True):
            governing = force in (18., 19., 19.5)
            require(abs(float(row["force_kn"]) - force) < 1e-10
                    and row["governing"] == governing,
                    f"S{ordinal:02d}: frozen force grid drift")
            verdict = row.get("point_verdict")
            if verdict is None:
                require(row.get("status") == "OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN",
                        f"S{ordinal:02d}: unexplained missing point")
                counts["out_of_domain"] += 1
                if governing:
                    counts["governing_out_of_domain"] += 1
            else:
                band = row["relative_difference_band"]
                lower = float(band["lower_relative_difference"])
                upper = float(band["upper_relative_difference"])
                require(math.isfinite(lower) and math.isfinite(upper) and lower <= upper,
                        f"S{ordinal:02d}: nonfinite/invalid uncertainty")
                expected = ("support" if upper <= tolerance else
                            "reject" if lower > tolerance else "indeterminate")
                require(verdict == expected,
                        f"S{ordinal:02d}: numerical verdict inconsistent")
                counts[verdict] += 1
                if governing:
                    counts["governing_" + verdict] += 1
                if verdict != "support":
                    exceptions.append({
                        "metric": metric, "force_kn": force,
                        "governing": governing, "verdict": verdict,
                        "lower_percent": 100 * lower,
                        "upper_percent": 100 * upper,
                    })

    for label in ("production", "global_fine"):
        rows = obj["direct_flank_diagnostics"][label]
        require(len(rows) == 2, f"S{ordinal:02d}: missing flank states")
        for pos, row in zip((19, 20), rows, strict=True):
            require(row["accepted_state_position"] == pos,
                    f"S{ordinal:02d}: wrong flank accepted position")
            ratio = float(row["dominance_ratio"])
            passed = math.isfinite(ratio) and ratio >= 1.0 and row["dominant_flank"] == "-Z-normal flank"
            recorded = (row.get("meets_diagnostic_gate") if "meets_diagnostic_gate" in row
                        else row.get("diagnostic_gate") == "MEETS")
            require(recorded == passed, f"S{ordinal:02d}: flank disposition inconsistent")

    disposition = obj["governing_diagnostic_disposition"]
    if disposition == "S1_SUPPORTS_CONFIRMATION":
        require(counts["governing_support"] == 9
                and counts["governing_out_of_domain"] == 0,
                f"S{ordinal:02d}: unsupported overall confirmation")
    if counts["governing_out_of_domain"]:
        require(disposition != "S1_SUPPORTS_CONFIRMATION",
                f"S{ordinal:02d}: out-of-domain erroneously supported")

    lineage_sha = None
    if ordinal in SPECS:
        lineage_path = OUT / f"da08_s{ordinal:02d}_source_mesh_provenance_v2.json"
        lineage_sha = verify_file_pair(lineage_path)
        lineage = load(lineage_path)
        require(lineage["paired_diagnostic_sha256"] == digest
                and lineage["v1_numerical_runner_sha256"] == V1_SHA
                and lineage["v2_provenance_adapter_sha256"] == sha(Path(__file__))
                and lineage["numerical_certification_issued"] is False,
                f"S{ordinal:02d}: V2 lineage companion mismatch")

    return {
        "ordinal": ordinal,
        "case_id": obj["case_id"],
        "case_hash": obj["case_hash"],
        "diagnostic_sha256": digest,
        "v2_provenance_sha256": lineage_sha,
        "disposition": disposition,
        "point_counts": dict(counts),
        "non_support_assessable_points": exceptions,
        "source_mesh_sha256": obj["source_mesh_sha256"],
        "fine_mesh_sha256": obj["fine_mesh_sha256"],
    }


def finish():
    check_pins()
    print("=" * 94, flush=True)
    print("THREADROM - DA08 SIX-CASE PROVENANCE RECOVERY + FULL 19-CASE MATRIX", flush=True)
    print("NO SOLVER - NO CERTIFICATION - NO DATASET ADMISSION", flush=True)
    print("=" * 94, flush=True)
    authority = load(EXEC)["cases"]
    index = {int(item["ordinal"]): item for item in authority}
    require(len(authority) == 19 and sorted(index) == list(range(1, 20)),
            "Frozen 19-case membership mismatch")
    for ordinal in PREVIOUS:
        verify_file_pair(diagnostic_path(ordinal))
        require(sha(diagnostic_path(ordinal)) == PREVIOUS[ordinal],
                f"S{ordinal:02d}: old evidence drift")
    print("PASS: Existing four baseline diagnostics pinned", flush=True)

    failures = []
    for ordinal in sorted(SPECS):
        print(f"\n=== S{ordinal:02d}: RECOVER HISTORICAL PROVENANCE ===", flush=True)
        completed = subprocess.run([sys.executable, "-u", str(Path(__file__)),
                                    "--ordinal", str(ordinal)], cwd=ROOT, check=False)
        if completed.returncode:
            failures.append(ordinal)
            print(f"S{ordinal:02d}: BLOCKED (exit {completed.returncode})", flush=True)

    require(not failures,
            "Provenance recovery failed for " + ", ".join(f"S{i:02d}" for i in failures))

    cases = [verify_diagnostic(i, index[i]) for i in range(1, 20)]
    totals = Counter(case["disposition"] for case in cases)
    shared = defaultdict(list)
    for case in cases:
        shared[case["source_mesh_sha256"]].append(case["ordinal"])
    shared_meshes = [
        {"source_mesh_sha256": digest, "ordinals": numbers}
        for digest, numbers in sorted(shared.items()) if len(numbers) > 1
    ]

    result = {
        "schema": "threadrom.da08_19_sentinel_diagnostic_campaign.v2",
        "status": "DIAGNOSTIC_COMPLETE_NOT_NUMERICALLY_CERTIFIED",
        "execution_certificate_sha256": EXEC_SHA,
        "v1_numerical_runner_sha256": V1_SHA,
        "v2_historical_provenance_adapter_sha256": sha(Path(__file__)),
        "case_count": len(cases),
        "cases": cases,
        "dispositions": dict(sorted(totals.items())),
        "shared_medium_meshes_requiring_lineage_review": shared_meshes,
        "historical_S01_generalized_mesh_reuse_certified": False,
        "numerical_certificates_issued": 0,
        "dataset_admission_performed": False,
        "fem_atlas_mutated": False,
        "phase3_closure_issued": False,
        "new_solver_executions": 0,
    }
    report_path = OUT / "da08_19_sentinel_diagnostic_campaign_v2.json"
    report_sha, disposition = write_once(report_path, result)
    print("\n" + "=" * 94, flush=True)
    print("DA08 DIAGNOSTIC CAMPAIGN: 19/19 VERIFIED", flush=True)
    print("=" * 94, flush=True)
    for case in cases:
        counts = case["point_counts"]
        print(f"S{case['ordinal']:02d} | {case['disposition']} | "
              f"SUPPORT={counts.get('support', 0)} | "
              f"REJECT={counts.get('reject', 0)} | "
              f"OUT-OF-DOMAIN={counts.get('out_of_domain', 0)}", flush=True)
    print("\nDisposition totals:", dict(sorted(totals.items())), flush=True)
    print("Shared medium meshes:", [x["ordinals"] for x in shared_meshes], flush=True)
    print("Campaign report:", report_path.relative_to(ROOT), flush=True)
    print("Report status:", disposition, flush=True)
    print("Report SHA256:", report_sha, flush=True)
    print("DA08 numerical certification: NOT ISSUED", flush=True)
    print("ROM dataset admission: NOT PERFORMED", flush=True)
    print("New FEM solver executions: ZERO", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ordinal", type=int)
    group.add_argument("--finish", action="store_true")
    args = parser.parse_args()
    if args.finish:
        finish()
    else:
        run_ordinal(args.ordinal)
