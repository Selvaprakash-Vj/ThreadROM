"""M5C fail-closed member-shortening training ingress (no approved issuer yet).

M1A candidate snapshots are never admitted training releases. Even forged
admitted/training flags cannot convert them into a certified dataset. This
version intentionally has no user-configurable authority toggle or file input.
"""
from __future__ import annotations

from threadrom.rom_v1 import dataset_boundary as db


class GovernedTrainingBlocked(RuntimeError):
    pass


def require_authoritative_release(candidate: object) -> None:
    if type(candidate) is not db.QuarantinedSnapshot:
        raise GovernedTrainingBlocked("M5C: expected exact M1A quarantined snapshot type")
    # Never trust status/flags attached to a candidate. M1A is not an issuer.
    try:
        db.require_training_authority(candidate)
    except db.DatasetNotAuthorized as exc:
        raise GovernedTrainingBlocked(
            "M5C: NO_INDEPENDENT_DA08_CERTIFICATE_OR_DA01_DA12_RELEASE_ISSUER"
        ) from exc
    raise GovernedTrainingBlocked("M5C: unsupported authorization state")
