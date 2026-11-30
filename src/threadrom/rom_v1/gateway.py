"""Phase 4 inference gateway, fail-closed until formal dataset/model authority.

This module deliberately has no model loader, training path, or FEM dispatcher.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Mapping


class PredictionStatus(str, Enum):
    BLOCKED_NO_AUTHORIZED_MODEL = "BLOCKED_NO_AUTHORIZED_MODEL"


@dataclass(frozen=True, slots=True)
class MemberShorteningRequest:
    thread_designation: str
    member_material_id: str
    engineering_inputs: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class MemberShorteningResponse:
    status: PredictionStatus
    member_shortening_mm: float | None
    relative_error_bound: float | None
    model_sha256: str | None
    reason: str
    fem_executed: bool


def predict_member_shortening(
    request: MemberShorteningRequest,
) -> MemberShorteningResponse:
    """Deny every prediction until separately certified ROM infrastructure exists.

    No user-supplied flag can grant authority. Never starts a FEM solve.
    """
    if not isinstance(request, MemberShorteningRequest):
        raise TypeError("request must be a MemberShorteningRequest")
    return MemberShorteningResponse(
        status=PredictionStatus.BLOCKED_NO_AUTHORIZED_MODEL,
        member_shortening_mm=None,
        relative_error_bound=None,
        model_sha256=None,
        reason="DA08_FORMAL_CERTIFICATION_AND_ROM_DATASET_ADMISSION_PENDING",
        fem_executed=False,
    )
