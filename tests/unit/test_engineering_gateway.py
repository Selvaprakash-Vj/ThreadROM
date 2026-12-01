"""Synthetic authority fixtures exercise the real resolver and DA11 oracle."""
import hashlib
import json
from dataclasses import replace

import pytest

from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.resolver import resolve_case
from threadrom.engineering_gateway import (
    ATLAS, POLICY, GatewayIntegrityError, plan_fem_request,
)


def write(root, relative, raw):
    p = root / relative
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def authority(tmp_path):
    case = phase2_certification_case()
    identity = resolve_case(case).case_hash
    path = "simulations/staging/fixture/accepted.json"
    digest = write(tmp_path, path, b'opaque fixture acceptance bytes')
    policy = b"".join(
        f'[[holdouts.points]]\ncase_id = "sealed-fixture-{i}"\n'.encode()
        for i in range(6)
    )
    psha = write(tmp_path, POLICY, policy)
    row = {"case_id": "fixture-case", "case_hash": identity, "dataset_partition": None,
           "evidence": [{"kind": "CALIBRATION_ACCEPTED", "path": path,
                         "sha256": digest, "accepted_run_id": "fixture-run"}]}
    atlas = {"schema_version": 1, "atlas_name": "threadrom_phase3_accepted_fem_evidence",
             "governing_c01_policy_sha256": psha, "distinct_case_count": 1, "cases": [row]}
    def run(candidate=case, *, snapshot=None):
        asha = write(tmp_path, ATLAS, json.dumps(atlas).encode())
        return plan_fem_request(repo_root=tmp_path, case=candidate,
                                expected_atlas_sha256=snapshot or asha,
                                expected_policy_sha256=psha)
    return tmp_path, case, atlas, row, path, run


def test_exact( authority):
    _, _, _, _, _, run = authority
    result = run()
    assert result.route == "EXACT_REGISTERED_EVIDENCE_VERIFIED_FOR_REVIEW"
    assert len(result.evidence) == 1
    assert not result.solver_launch_authorized
    assert not result.dataset_admission_authorized
    assert not result.production_prediction_authorized


def test_bolt_length_changes_identity(authority):
    _, case, _, _, _, run = authority
    candidate = replace(case, fastener=replace(case.fastener, bolt_length_mm=35.0))
    result = run(candidate)
    assert result.route == "NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED"
    assert result.case_hash != run().case_hash


def test_invalid_case(authority):
    _, case, _, _, _, run = authority
    candidate = replace(case, fastener=replace(case.fastener, bolt_length_mm=1.0))
    assert run(candidate).route == "FEM_PREFLIGHT_BLOCKED"


def test_duplicate(authority):
    _, _, atlas, row, _, run = authority
    atlas["cases"].append(dict(row))
    atlas["distinct_case_count"] += 1
    with pytest.raises(GatewayIntegrityError, match="Ambiguous"):
        run()


def test_corrupt_acceptance(authority):
    root, _, _, _, path, run = authority
    (root / path).write_bytes(b"corrupted")
    with pytest.raises(GatewayIntegrityError, match="acceptance SHA"):
        run()


def test_protected_never_reads_evidence(authority):
    root, _, _, row, path, run = authority
    row["case_id"] = "sealed-fixture-0"
    (root / path).unlink()
    result = run()
    assert result.route == "EVIDENCE_UNAVAILABLE_FOR_RESEARCH"
    assert not result.evidence


def test_partitioned_never_reads_evidence(authority):
    root, _, _, row, path, run = authority
    row["dataset_partition"] = "fixture"
    (root / path).unlink()
    assert run().route == "EVIDENCE_UNAVAILABLE_FOR_RESEARCH"


def test_snapshot_drift(authority):
    _, _, _, _, _, run = authority
    with pytest.raises(GatewayIntegrityError, match="Atlas authority SHA"):
        run(snapshot="0"*64)


def test_missing_acceptance(authority):
    root, _, _, _, path, run = authority
    (root / path).unlink()
    with pytest.raises(GatewayIntegrityError):
        run()


def test_path_escape(authority):
    _, _, _, row, _, run = authority
    row["evidence"][0]["path"] = "simulations/staging/../../../outside"
    with pytest.raises(GatewayIntegrityError, match="Unsafe"):
        run()

def test_metadata_does_not_change_identity(authority):
    _, case, _, _, _, run = authority
    from threadrom.case.contract import CaseMetadata
    assert run(replace(case, metadata=CaseMetadata(name="new label"))) == run()


def test_idempotent_read_only(authority):
    root, _, _, _, path, run = authority
    first = run()
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert run() == first
    after = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert before == after
