"""Reusable read-only, fail-closed evidence catalog for any ROM target.

This module never extracts FEM responses, admits samples, releases partitions,
trains a model, or calls a solver. A catalogue is metadata, not a dataset.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Mapping

_HASH = re.compile(r"[0-9a-f]{64}\Z")


class EvidenceCatalogError(ValueError):
    pass


class EvidenceNotAdmitted(RuntimeError):
    pass


def _str(value: object, field: str) -> str:
    if type(value) is not str or not value or value.strip() != value:
        raise EvidenceCatalogError(field + " must be a nonempty trimmed string")
    return value


def _hash(value: object, field: str) -> str:
    if type(value) is not str or not _HASH.fullmatch(value):
        raise EvidenceCatalogError(field + " must be SHA256 hex")
    return value


def _fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    target_id: str
    source_case_id: str
    source_case_hash: str
    source_evidence_sha256: str
    cohort_id: str
    disposition: str
    context: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class EvidenceCatalog:
    schema: str
    target_id: str
    entries: tuple[EvidenceReference, ...]
    fingerprint_sha256: str
    status: str = "QUARANTINED_METADATA_ONLY"
    dataset_admitted: bool = False
    partition_assigned: bool = False
    training_authorized: bool = False


def make_evidence_catalog(target_id: str, records: list[Mapping[str, object]]) -> EvidenceCatalog:
    """Generic normalization; not a trust anchor and cannot authorize training."""
    target_id = _str(target_id, "target_id")
    if type(records) is not list or not records:
        raise EvidenceCatalogError("records must be a nonempty list")
    result = []
    for record in records:
        if not isinstance(record, Mapping) or set(record) != {
            "source_case_id", "source_case_hash", "source_evidence_sha256",
            "cohort_id", "disposition", "context",
        }:
            raise EvidenceCatalogError("record fields differ from evidence catalog schema")
        ctx = record["context"]
        if not isinstance(ctx, Mapping):
            raise EvidenceCatalogError("context must be a mapping")
        pairs = []
        for k, v in ctx.items():
            k, v = _str(k, "context key"), _str(v, "context value")
            if k.casefold() in {
                "authorized", "certified", "admitted", "training_allowed",
                "holdout_cleared", "numerical_certification_passed",
            }:
                raise EvidenceCatalogError("authorization-like context forbidden")
            pairs.append((k, v))
        result.append(EvidenceReference(
            target_id, _str(record["source_case_id"], "source_case_id"),
            _hash(record["source_case_hash"], "source_case_hash"),
            _hash(record["source_evidence_sha256"], "source_evidence_sha256"),
            _str(record["cohort_id"], "cohort_id"),
            _str(record["disposition"], "disposition"),
            tuple(sorted(pairs)),
        ))
    result.sort(key=lambda r: (r.source_case_hash, r.cohort_id))
    if len({r.source_case_hash for r in result}) != len(result):
        raise EvidenceCatalogError("duplicate case hash")
    return EvidenceCatalog(
        schema="threadrom.rom.evidence_catalog.v1", target_id=target_id,
        entries=tuple(result),
        fingerprint_sha256=_fingerprint([{
            "target_id": r.target_id,
            "source_case_id": r.source_case_id,
            "source_case_hash": r.source_case_hash,
            "source_evidence_sha256": r.source_evidence_sha256,
            "cohort_id": r.cohort_id,
            "disposition": r.disposition,
            "context": r.context,
        } for r in result]),
    )


def require_admission(catalog: EvidenceCatalog) -> None:
    if not isinstance(catalog, EvidenceCatalog):
        raise TypeError("catalog must be EvidenceCatalog")
    raise EvidenceNotAdmitted("NO_SIGNED_NUMERICAL_CERTIFICATE_OR_DA01_DA12_ADMISSION")
