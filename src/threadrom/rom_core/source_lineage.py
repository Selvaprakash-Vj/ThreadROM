"""M2C target-neutral immutable source provenance and explicit-unit extraction.

SHA identity is not numerical certification or training authorization. Original
engineering units must be present in a pinned source document. No inferred units.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_SEG = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_PROTECTED = frozenset({"target", "targets", "response", "responses", "label", "labels",
    "result", "results", "prediction", "predictions", "holdout", "partition",
    "training", "admission", "authorization", "certification", "certified",
    "admitted", "outputs", "output"})


class SourceLineageError(ValueError):
    pass


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise SourceLineageError("STOP: " + reason)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def confined(root: Path, relative: str) -> Path:
    require(type(relative) is str and relative and "\\" not in relative,
            "only repository-relative POSIX paths allowed")
    p = Path(relative)
    # Windows treats rooted paths without drives as non-absolute: reject anchors.
    require(not p.anchor and not any(v in (".", "..") for v in p.parts),
            "absolute/traversal path refused")
    try:
        rr = root.resolve(strict=True)
        pp = (rr / p).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SourceLineageError("STOP: repository source path cannot be resolved") from exc
    require(pp.is_relative_to(rr) and pp.is_file(), "file outside repository or missing")
    return pp


@dataclass(frozen=True, slots=True)
class PinnedJson:
    relative_path: str
    sha256: str
    object: Mapping[str, object]


def pinned_json(root: Path, relative_path: str, expected_sha256: str) -> PinnedJson:
    require(type(expected_sha256) is str and _SHA.fullmatch(expected_sha256) is not None,
            "invalid expected SHA256")
    path = confined(root, relative_path)
    require(file_sha256(path) == expected_sha256, "source JSON hash drift")
    payload = json.loads(path.read_text(encoding="utf-8"))
    require(type(payload) is dict, "source JSON must be object")
    return PinnedJson(relative_path, expected_sha256, payload)


def json_path(obj: object, keys: tuple[str, ...]) -> object:
    require(type(keys) is tuple and bool(keys) and all(
        type(k) is str and _SEG.fullmatch(k) is not None for k in keys
    ), "invalid explicit source path")
    value = obj
    for key in keys:
        require(type(value) is dict and key in value,
                "missing explicit source path " + ".".join(keys))
        value = value[key]
    return value


def identify_case(source: PinnedJson, case_hash: str) -> None:
    require(type(case_hash) is str and _SHA.fullmatch(case_hash) is not None,
            "invalid case hash")
    obj = source.object
    direct = obj.get("case_hash")
    nested = obj.get("case", {})
    if type(nested) is dict:
        nested = nested.get("case_hash")
    else:
        nested = None
    require(case_hash in (direct, nested), "pinned source case identity mismatch")
    require(not (direct is not None and nested is not None and direct != nested),
            "conflicting case identities")


def explicit_unit_cell(source: PinnedJson, keys: tuple[str, ...]) -> dict[str, object]:
    # Output cannot invent units. Only literal {value, unit} source leaves qualify.
    require(not any(k.casefold() in _PROTECTED for k in keys),
            "response/authority source paths refused")
    leaf = json_path(source.object, keys)
    require(type(leaf) is dict and set(leaf) == {"value", "unit"},
            "source unit/value leaf absent; unit inference forbidden")
    raw = {"value": leaf["value"], "unit": leaf["unit"]}
    require(type(raw["unit"]) is str and bool(raw["unit"])
            and raw["unit"].strip() == raw["unit"], "invalid source unit")
    value = raw["value"]
    require(type(value) in (str, int, float), "non-scalar engineering input")
    if type(value) in (int, float):
        require(math.isfinite(value), "non-finite source input")
    else:
        require(bool(value) and value.strip() == value, "blank source category")
    return raw


def explicit_unit_paths(obj: object, prefix: tuple[str, ...] = ()) -> tuple[tuple[str, ...], ...]:
    if type(obj) is not dict:
        return ()
    paths = []
    if set(obj) == {"value", "unit"} and prefix:
        return (prefix,)
    for name, value in obj.items():
        if type(name) is str and _SEG.fullmatch(name) and name.casefold() not in _PROTECTED and type(value) is dict:
            paths.extend(explicit_unit_paths(value, prefix + (name,)))
    return tuple(sorted(paths))


def bind_provenance_documents(
    root: Path,
    *,
    case_hash: str,
    source_run_id: str,
    manifest_relative_path: str,
    manifest_sha256: str,
    preparation_relative_path: str,
    preparation_sha256: str,
) -> tuple[PinnedJson, PinnedJson]:
    """Verify two original files against caller-supplied *pre-authorized* pins.

    Does not accept a caller's pin as admission authority: pins must be bound
    independently to the frozen campaign by a target adapter.
    """
    require(type(source_run_id) is str and bool(source_run_id), "missing run identity")
    manifest = pinned_json(root, manifest_relative_path, manifest_sha256)
    preparation = pinned_json(root, preparation_relative_path, preparation_sha256)
    require(manifest.object.get("run_id") == source_run_id,
            "manifest run identity mismatch")
    identify_case(manifest, case_hash)
    identify_case(preparation, case_hash)
    return manifest, preparation


def find_sha_references(obj: object, needle: str) -> tuple[str, ...]:
    """Find *literal* SHA occurrences in a source record, no guesswork."""
    matches: list[str] = []
    def visit(v: object, path: str, depth: int) -> None:
        require(depth <= 32, "source nesting too deep")
        if type(v) is dict:
            for k, child in v.items():
                if type(k) is str:
                    visit(child, path + "." + k, depth + 1)
        elif type(v) is list:
            for j, child in enumerate(v):
                visit(child, path + f"[{j}]", depth + 1)
        elif type(v) is str and v == needle:
            matches.append(path)
    visit(obj, "$", 0)
    return tuple(sorted(matches))


def mesh_relative_paths(prep: PinnedJson, sha256: str) -> tuple[str, ...]:
    """Require recorded digest and corresponding explicit mesh path in one mapping."""
    require(_SHA.fullmatch(sha256) is not None, "invalid mesh SHA")
    found: list[str] = []
    def visit(v: object, depth: int) -> None:
        require(depth <= 32, "source nesting too deep")
        if type(v) is dict:
            pairs = (("sha256", "relative_path"),
                     ("mesh_sha256", "mesh_relative_path"))
            for digest_key, path_key in pairs:
                if v.get(digest_key) == sha256 and type(v.get(path_key)) is str:
                    path = v[path_key].replace("\\", "/")
                    if path.lower().endswith(".msh"):
                        found.append(path)
            for nested in v.values():
                visit(nested, depth + 1)
        elif type(v) is list:
            for nested in v:
                visit(nested, depth + 1)
    visit(prep.object, 0)
    return tuple(sorted(set(found)))
