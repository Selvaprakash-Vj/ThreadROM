"""M2C adapter: real DA08 engineering-source lineage, never training approval.

Proves the original accepted run's manifest/preparation/mesh identities for
chosen sentinels. No FEM response, holdouts, training labels or extrapolation.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from threadrom.rom_core.source_lineage import (
    SourceLineageError, require, file_sha256, bind_provenance_documents,
    confined, explicit_unit_paths, find_sha_references, mesh_relative_paths,
)
from threadrom.rom_v1.member_shortening_evidence import load_frozen


@dataclass(frozen=True, slots=True)
class ReadOnlySourceBinding:
    ordinal: int
    case_id: str
    case_hash: str
    source_run_id: str
    source_manifest_relative_path: str
    source_manifest_sha256: str
    source_preparation_relative_path: str
    source_preparation_sha256: str
    source_mesh_relative_path: str | None
    source_mesh_sha256: str
    source_mesh_verified: bool
    unit_source_paths: tuple[tuple[str, ...], ...]
    status: str = "QUARANTINED_SOURCE_PROVENANCE_ONLY"
    admitted: bool = False
    training_authorized: bool = False


def find_source_files(root: Path, *, run_id: str, manifest_sha: str,
                      preparation_sha: str) -> tuple[str, str]:
    """Discover original bytes by SHA, rather than guessing historic folders."""
    staging = root / "simulations/staging"
    require(staging.is_dir(), "simulations/staging missing")
    matches = []
    for path in staging.rglob("fem_run_manifest.json"):
        if path.parent.name == run_id and file_sha256(path) == manifest_sha:
            matches.append(path)
    require(len(matches) == 1, f"source manifest not unique for {run_id}: {len(matches)}")
    manifest = matches[0]
    # Match original preparation by its SHA; first inspect original run and
    # its immediate parents, then source staging campaign if necessary.
    near: set[Path] = set()
    for directory in (manifest.parent, manifest.parent.parent,
                      manifest.parent.parent.parent):
        near.update(directory.glob("*.json"))
    preps = [p for p in sorted(near) if p.is_file() and file_sha256(p) == preparation_sha]
    if not preps:
        # General historical schema: location and filename are not assumed.
        # Restrict to preparation/preflight JSON files; never read FEM/FRDs.
        candidates = set(staging.rglob("*preparation*.json"))
        candidates.update(staging.rglob("*preflight*.json"))
        preps = [p for p in sorted(candidates) if p.is_file()
                 and file_sha256(p) == preparation_sha]
    require(len(preps) == 1,
            f"source preparation not unique for {run_id}: {len(preps)}")
    r = root.resolve(strict=True)
    return (manifest.resolve().relative_to(r).as_posix(),
            preps[0].resolve().relative_to(r).as_posix())


def load_case(root: Path, row: dict[str, object], ordinal: int,
              *, paths: tuple[str, str] | None = None) -> ReadOnlySourceBinding:
    """Required hash values come from independently verified DA08 diagnostics."""
    diag = (root / "simulations/staging/phase3_da08_numerical_diagnostics" /
            f"da08_s{ordinal:02d}_three_metric_diagnostic_v1.json")
    require(diag.is_file(), "missing pinned case diagnostic")
    require(file_sha256(diag) == row["diagnostic_sha256"],
            "diagnostic SHA drift")
    doc = json.loads(diag.read_text(encoding="utf-8"))
    require(doc["case_hash"] == row["case_hash"] and
            doc["case_id"] == row["case_id"] and
            doc["source_mesh_sha256"] == row["source_mesh_sha256"] and
            doc["status"] == "FINAL_DIAGNOSTIC_ONLY" and
            doc["certification_issued"] is False,
            "source diagnostic identity/authority drift")
    run = doc["source_run_id"]
    manifest_sha = doc["source_manifest_sha256"]
    prep_sha = doc["source_preparation_sha256"]
    if paths is None:
        paths = find_source_files(root, run_id=run, manifest_sha=manifest_sha,
                                  preparation_sha=prep_sha)
    manifest, prep = bind_provenance_documents(
        root, case_hash=row["case_hash"], source_run_id=run,
        manifest_relative_path=paths[0], manifest_sha256=manifest_sha,
        preparation_relative_path=paths[1], preparation_sha256=prep_sha,
    )
    mesh_sha = doc["source_mesh_sha256"]
    require(find_sha_references(prep.object, mesh_sha),
            "source preparation lacks recorded mesh SHA")
    mesh_paths = mesh_relative_paths(prep, mesh_sha)
    verified = []
    for mesh in mesh_paths:
        path = confined(root, mesh)
        if file_sha256(path) == mesh_sha:
            verified.append(mesh)
    require(len(set(verified)) == 1,
            "unique source mesh path+hash not proven")
    return ReadOnlySourceBinding(
        ordinal, row["case_id"], row["case_hash"], run,
        manifest.relative_path, manifest.sha256,
        prep.relative_path, prep.sha256,
        verified[0], mesh_sha, True,
        explicit_unit_paths(prep.object),
    )


def load_m12_candidates(root: Path) -> tuple[ReadOnlySourceBinding, ...]:
    """Choose by frozen cohort review, not hardcoded material/size IDs."""
    frozen = load_frozen(root)
    report = frozen["cohorts"]
    campaign = frozen["campaign"]
    require(campaign["case_count"] == 19, "campaign count drift")
    by_ord = {row["ordinal"]: row for row in campaign["cases"]}
    candidates = sorted({ordinal
        for cohort in report["cohorts"]
        if cohort["review_disposition"] == "CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY"
        for ordinal in cohort["sentinel_ordinals"]})
    require(candidates, "no candidate cohort sentinels")
    return tuple(load_case(root, by_ord[n], n) for n in candidates)
