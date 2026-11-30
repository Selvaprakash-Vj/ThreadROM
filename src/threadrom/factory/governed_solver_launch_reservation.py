"""Generic governed solver-launch reservation.

This module deliberately contains no calibration-trial naming semantics.

It provides three independent execution-safety layers:

1. repository-global solver-slot reservation;
2. campaign-local solver-slot reservation;
3. per-run active-execution reservation.

All reservations use Windows byte-range file locks. The operating system
releases them automatically if the owning Python process terminates.

The existing production_doe_launch_fence remains the authority for:
- the absolute ThreadROM CalculiX ceiling;
- the live Windows ccx.exe process count.

Historical calibration-specific launch behaviour is intentionally unchanged.
"""

from __future__ import annotations

import hashlib
import msvcrt
import time

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterator

from threadrom.factory.production_doe_launch_fence import (
    MAXIMUM_CONCURRENT_CCX,
    count_running_ccx,
)


@dataclass(
    frozen=True,
    slots=True,
)
class GovernedSolverLaunchReservation:
    run_id: str
    global_slot_index: int
    campaign_slot_index: int
    ccx_processes_at_admission: int
    maximum_global_concurrency: int
    maximum_campaign_concurrency: int


def _validate_run_id(
    run_id: str,
) -> None:

    if (
        not isinstance(
            run_id,
            str,
        )
        or not run_id
        or run_id in {
            ".",
            "..",
        }
        or "/" in run_id
        or "\\" in run_id
    ):

        raise RuntimeError(
            "Invalid governed solver run identity."
        )


def _resolve_campaign(
    *,
    repository_root: Path,
    campaign_root: Path,
) -> tuple[
    Path,
    Path,
]:

    root = Path(
        repository_root
    ).resolve(
        strict=True
    )

    campaign = Path(
        campaign_root
    ).resolve(
        strict=True
    )

    if campaign == root:

        raise RuntimeError(
            "Campaign root may not equal repository root."
        )

    try:

        campaign.relative_to(
            root
        )

    except ValueError as exc:

        raise RuntimeError(
            "Governed solver campaign escaped "
            "repository root."
        ) from exc

    return (
        root,
        campaign,
    )


def _validate_capacity(
    *,
    maximum_campaign_concurrency: int,
    maximum_global_concurrency: int,
) -> None:

    if (
        type(
            maximum_global_concurrency
        )
        is not int
        or not (
            1
            <= maximum_global_concurrency
            <= MAXIMUM_CONCURRENT_CCX
        )
    ):

        raise RuntimeError(
            "Invalid governed global solver capacity."
        )

    if (
        type(
            maximum_campaign_concurrency
        )
        is not int
        or not (
            1
            <= maximum_campaign_concurrency
            <= maximum_global_concurrency
        )
    ):

        raise RuntimeError(
            "Invalid governed campaign solver capacity."
        )


def _open_lock_file(
    path: Path,
) -> BinaryIO:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    handle = path.open(
        "a+b"
    )

    handle.seek(
        0,
        2,
    )

    if handle.tell() == 0:

        handle.write(
            b"\0"
        )

        handle.flush()

    handle.seek(
        0
    )

    return handle


def _try_lock(
    handle: BinaryIO,
) -> bool:

    handle.seek(
        0
    )

    try:

        msvcrt.locking(
            handle.fileno(),
            msvcrt.LK_NBLCK,
            1,
        )

    except OSError:

        return False

    return True


def _unlock_and_close(
    handle: BinaryIO | None,
) -> None:

    if handle is None:

        return

    try:

        handle.seek(
            0
        )

        msvcrt.locking(
            handle.fileno(),
            msvcrt.LK_UNLCK,
            1,
        )

    finally:

        handle.close()


def _acquire_mutex(
    path: Path,
    *,
    timeout_seconds: float,
) -> BinaryIO:

    if (
        not isinstance(
            timeout_seconds,
            (
                int,
                float,
            ),
        )
        or timeout_seconds <= 0.0
    ):

        raise RuntimeError(
            "Invalid solver-admission lock timeout."
        )

    handle = _open_lock_file(
        path
    )

    deadline = (
        time.monotonic()
        + float(
            timeout_seconds
        )
    )

    while True:

        if _try_lock(
            handle
        ):

            return handle

        if time.monotonic() >= deadline:

            handle.close()

            raise RuntimeError(
                "Timed out waiting for governed "
                "solver-admission mutex."
            )

        time.sleep(
            0.05
        )


def _claim_slot(
    directory: Path,
    *,
    slot_count: int,
) -> tuple[
    int,
    BinaryIO,
] | None:

    for index in range(
        slot_count
    ):

        path = (
            directory
            / f"slot_{index:02d}.lock"
        )

        handle = _open_lock_file(
            path
        )

        if _try_lock(
            handle
        ):

            return (
                index,
                handle,
            )

        handle.close()

    return None


def _run_lock_path(
    *,
    campaign_root: Path,
    run_id: str,
) -> Path:

    key = hashlib.sha256(
        run_id.encode(
            "utf-8"
        )
    ).hexdigest()

    return (
        campaign_root
        / ".threadrom_solver_reservation"
        / "runs"
        / f"{key}.lock"
    )


@contextmanager
def reserve_governed_solver_launch(
    *,
    repository_root: Path,
    campaign_root: Path,
    run_id: str,
    maximum_campaign_concurrency: int,
    maximum_global_concurrency: int,
    admission_lock_timeout_seconds: float = 10.0,
) -> Iterator[
    GovernedSolverLaunchReservation
]:
    """Reserve one governed solver execution.

    The function is intentionally independent of:

    - calibration trial number;
    - DOE wave number;
    - case type;
    - mesh level;
    - target quantity.

    Authorization of *what* may run remains external governance.
    This function governs only *whether capacity is safely reserved*.
    """

    _validate_run_id(
        run_id
    )

    _validate_capacity(
        maximum_campaign_concurrency=(
            maximum_campaign_concurrency
        ),
        maximum_global_concurrency=(
            maximum_global_concurrency
        ),
    )

    (
        root,
        campaign,
    ) = _resolve_campaign(
        repository_root=(
            repository_root
        ),
        campaign_root=(
            campaign_root
        ),
    )


    global_root = (
        root
        / "simulations"
        / "staging"
        / ".threadrom_solver_reservation"
    )

    global_mutex_path = (
        global_root
        / "admission.lock"
    )

    global_slots = (
        global_root
        / "global_slots"
    )

    campaign_slots = (
        campaign
        / ".threadrom_solver_reservation"
        / "campaign_slots"
    )


    mutex = None
    global_handle = None
    campaign_handle = None
    run_handle = None


    try:

        mutex = _acquire_mutex(
            global_mutex_path,
            timeout_seconds=(
                admission_lock_timeout_seconds
            ),
        )


        # ------------------------------------------------------------------------------------------
        # Per-run active reservation.
        #
        # This prevents the same authorized run from being started twice
        # concurrently even when campaign capacity is >1.
        # ------------------------------------------------------------------------------------------

        run_handle = _open_lock_file(
            _run_lock_path(
                campaign_root=campaign,
                run_id=run_id,
            )
        )


        if not _try_lock(
            run_handle
        ):

            # The file handle is open, but this process never
            # acquired the byte-range lock. Close it directly
            # and clear the variable so the generic finally
            # block does not attempt LK_UNLCK on an unowned lock.
            run_handle.close()
            run_handle = None

            raise RuntimeError(
                "Governed solver run already has "
                "an active execution reservation."
            )


        # ------------------------------------------------------------------------------------------
        # Global reservation.
        #
        # A slot is held for the entire solver operation, so two freshly
        # admitted Python processes cannot both observe ccx=0 and launch
        # beyond the governed ceiling.
        # ------------------------------------------------------------------------------------------

        global_claim = _claim_slot(
            global_slots,
            slot_count=(
                maximum_global_concurrency
            ),
        )


        if global_claim is None:

            raise RuntimeError(
                "Governed global solver capacity exhausted."
            )


        (
            global_slot_index,
            global_handle,
        ) = global_claim


        # ------------------------------------------------------------------------------------------
        # Campaign-local reservation.
        # ------------------------------------------------------------------------------------------

        campaign_claim = _claim_slot(
            campaign_slots,
            slot_count=(
                maximum_campaign_concurrency
            ),
        )


        if campaign_claim is None:

            raise RuntimeError(
                "Governed campaign solver capacity exhausted."
            )


        (
            campaign_slot_index,
            campaign_handle,
        ) = campaign_claim


        # ------------------------------------------------------------------------------------------
        # Existing ThreadROM ccx process authority remains mandatory.
        # ------------------------------------------------------------------------------------------

        running = count_running_ccx()


        if running >= MAXIMUM_CONCURRENT_CCX:

            raise RuntimeError(
                "ThreadROM global CalculiX ceiling exhausted: "
                f"{running} running; "
                f"limit {MAXIMUM_CONCURRENT_CCX}."
            )


        if running >= maximum_global_concurrency:

            raise RuntimeError(
                "Independently authorized solver capacity exhausted: "
                f"{running} running; "
                f"authorized limit "
                f"{maximum_global_concurrency}."
            )


        reservation = (
            GovernedSolverLaunchReservation(
                run_id=run_id,
                global_slot_index=(
                    global_slot_index
                ),
                campaign_slot_index=(
                    campaign_slot_index
                ),
                ccx_processes_at_admission=(
                    running
                ),
                maximum_global_concurrency=(
                    maximum_global_concurrency
                ),
                maximum_campaign_concurrency=(
                    maximum_campaign_concurrency
                ),
            )
        )


        # Admission is now race-safe. Release only the short global
        # admission mutex; all three execution reservations remain held.
        _unlock_and_close(
            mutex
        )

        mutex = None


        yield reservation


    finally:

        _unlock_and_close(
            campaign_handle
        )

        campaign_handle = None


        _unlock_and_close(
            global_handle
        )

        global_handle = None


        _unlock_and_close(
            run_handle
        )

        run_handle = None


        _unlock_and_close(
            mutex
        )

        mutex = None
