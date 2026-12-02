"""E1 read-only canonical FEM request and exact registered-evidence lookup.

A lookup is not numerical qualification, ROM admission, solver authorization,
or proof that unregistered evidence does not exist.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from threadrom.case.contract import ThreadROMCase
from threadrom.case.preflight import PreflightTarget
from threadrom.case.preflight_engine import preflight_case
from threadrom.case.resolver import resolve_case
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.factory.rom_dataset_holdout_protection import (
    HoldoutProtectionDecision, evaluate_member_shortening_holdout_protection,
)
from threadrom.materials.baseline_catalog import BASELINE_MATERIAL_CATALOG
from threadrom.materials.catalog import MaterialCatalog

ATLAS = "docs/phase3_fem_atlas/atlas.json"
POLICY = "config/phase3_production_doe.toml"


class GatewayIntegrityError(RuntimeError):
    """No route may proceed on an invalid authority or evidence snapshot."""


@dataclass(frozen=True)
class EvidenceReference:
    kind: str
    relative_path: str
    sha256: str
    accepted_run_id: str


@dataclass(frozen=True)
class GatewayDecision:
    route: str
    case_hash: str
    resolution_hash: str | None = None
    evidence: tuple[EvidenceReference, ...] = ()
    findings: tuple[str, ...] = ()
    solver_launch_authorized: bool = False
    dataset_admission_authorized: bool = False
    production_prediction_authorized: bool = False


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise GatewayIntegrityError(message)


def _digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _file(root: Path, relative: str) -> Path:
    _require(isinstance(relative, str) and bool(relative), "Invalid relative path")
    path = Path(relative)
    _require(not path.is_absolute() and not path.drive and
             not any(x == ".." for x in path.parts) and
             ":" not in relative and "\\" not in relative,
             "Unsafe repository-relative path")
    try:
        current = root
        for part in path.parts:
            current = current / part
            _require(not current.is_symlink() and
                     not getattr(current, "is_junction", lambda: False)(),
                     "Linked evidence path")
        resolved = (root / path).resolve(strict=True)
        _require(resolved.is_relative_to(root) and resolved.is_file(),
                 "Invalid repository file")
        return resolved
    except OSError as exc:
        raise GatewayIntegrityError("Required repository file unavailable") from exc


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plan_fem_request(
    *, repo_root: Path, case: ThreadROMCase,
    expected_atlas_sha256: str, expected_policy_sha256: str,
    material_catalog: MaterialCatalog = BASELINE_MATERIAL_CATALOG,
) -> GatewayDecision:
    """Preflight, resolve and look up a full product case, with no side effects.

    Expected digests are supplied by the caller's trusted snapshot authority,
    never inferred from the current files. DA11 is called only on a registered
    exact match; no arbitrary candidate queries or protected outputs.
    """
    return _plan_evidence_review(repo_root=repo_root, case=case,
        expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256,
        material_catalog=material_catalog, target=PreflightTarget.FEM)


def review_prediction_request(
    *, repo_root: Path, case: ThreadROMCase,
    expected_atlas_sha256: str, expected_policy_sha256: str,
    material_catalog: MaterialCatalog = BASELINE_MATERIAL_CATALOG,
) -> GatewayDecision:
    """Physical resolution and read-only evidence review, independent of FEM.

    This is not a prediction applicability decision or any execution authority.
    The caller must enforce the response model's scope and support separately.
    The original FEM route and all evidence/DA11 checks are retained.
    """
    return _plan_evidence_review(repo_root=repo_root, case=case,
        expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256,
        material_catalog=material_catalog, target=PreflightTarget.RESOLUTION)


def _plan_evidence_review(
    *, repo_root: Path, case: ThreadROMCase,
    expected_atlas_sha256: str, expected_policy_sha256: str,
    material_catalog: MaterialCatalog, target: PreflightTarget,
) -> GatewayDecision:
    _require(target in (PreflightTarget.FEM, PreflightTarget.RESOLUTION),
             "Unsupported evidence review target")
    _require(isinstance(case, ThreadROMCase), "Expected full ThreadROMCase")
    report = preflight_case(case, target, material_catalog=material_catalog)
    if not report.can_proceed:
        return GatewayDecision("FEM_PREFLIGHT_BLOCKED" if target is PreflightTarget.FEM
                               else "RESOLUTION_PREFLIGHT_BLOCKED", report.case_hash,
                               findings=tuple(f.code.value for f in report.blocking_findings))
    resolved = resolve_case(case, material_catalog=material_catalog)
    identity = resolved.case_hash
    _require(identity == report.case_hash, "Preflight/resolver identity drift")
    resolution = resolution_sha256(resolved)
    _require(_digest(expected_atlas_sha256) and _digest(expected_policy_sha256),
             "Trusted snapshot digests required")
    root = Path(repo_root).resolve(strict=True)
    atlas_file = _file(root, ATLAS)
    policy_file = _file(root, POLICY)
    raw = atlas_file.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == expected_atlas_sha256,
             "Atlas authority SHA drift")
    _require(_sha(policy_file) == expected_policy_sha256, "Policy authority SHA drift")
    try:
        atlas = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        raise GatewayIntegrityError("Invalid atlas JSON") from exc
    _require(isinstance(atlas, dict) and atlas.get("schema_version") == 1
             and atlas.get("atlas_name") == "threadrom_phase3_accepted_fem_evidence"
             and atlas.get("governing_c01_policy_sha256") == expected_policy_sha256,
             "Unsupported atlas authority")
    rows = atlas.get("cases")
    _require(isinstance(rows, list) and atlas.get("distinct_case_count") == len(rows),
             "Invalid atlas population")
    ids, hashes = set(), set()
    match = None
    for row in rows:
        _require(isinstance(row, dict), "Invalid atlas row")
        cid, chash = row.get("case_id"), row.get("case_hash")
        _require(isinstance(cid, str) and bool(cid) and cid == cid.strip()
                 and _digest(chash), "Invalid atlas identity")
        _require(cid not in ids and chash not in hashes, "Ambiguous atlas identity")
        ids.add(cid)
        hashes.add(chash)
        if chash == identity:
            match = row

    def finish(route: str, evidence: tuple[EvidenceReference, ...] = ()) -> GatewayDecision:
        _require(_sha(atlas_file) == expected_atlas_sha256 and
                 _sha(policy_file) == expected_policy_sha256, "Authority changed during lookup")
        return GatewayDecision(route, identity, resolution, evidence)

    if match is None:
        return finish("NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED")
    # Do not query or expose partitioned records through this research route.
    if match.get("dataset_partition") is not None:
        return finish("EVIDENCE_UNAVAILABLE_FOR_RESEARCH")
    clearance = evaluate_member_shortening_holdout_protection(
        repo_root=root, expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256,
        case_id=match["case_id"], case_hash=identity,
    )
    if clearance is not HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED:
        return finish("EVIDENCE_UNAVAILABLE_FOR_RESEARCH")
    # Only now inspect the acceptance references; no label-bearing JSON parsed.
    entries = match.get("evidence")
    _require(isinstance(entries, list) and bool(entries), "Missing registered evidence")
    refs = []
    paths = set()
    for entry in entries:
        _require(isinstance(entry, dict), "Invalid evidence reference")
        path, digest = entry.get("path"), entry.get("sha256")
        kind, run = entry.get("kind"), entry.get("accepted_run_id")
        _require(isinstance(path, str) and path not in paths and _digest(digest)
                 and isinstance(kind, str) and bool(kind)
                 and isinstance(run, str) and bool(run), "Invalid or duplicate evidence reference")
        _require(path.startswith(("simulations/staging/", "simulations/archive/")),
                 "Evidence outside governed simulation roots")
        paths.add(path)
        _require(_sha(_file(root, path)) == digest, "Registered acceptance SHA drift")
        refs.append(EvidenceReference(kind, path, digest, run))
    return finish("EXACT_REGISTERED_EVIDENCE_VERIFIED_FOR_REVIEW", tuple(refs))
