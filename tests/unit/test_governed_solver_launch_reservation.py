from __future__ import annotations

from pathlib import Path

import msvcrt

import pytest

import threadrom.factory.governed_solver_launch_reservation as reservation


def layout(
    tmp_path: Path,
) -> tuple[
    Path,
    Path,
]:

    root = (
        tmp_path
        / "repo"
    )

    campaign = (
        root
        / "simulations"
        / "staging"
        / "campaign"
    )

    campaign.mkdir(
        parents=True
    )

    return (
        root,
        campaign,
    )


def test_accepts_non_calibration_run_identity(
    tmp_path,
    monkeypatch,
):

    root, campaign = layout(
        tmp_path
    )

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 0,
    )

    run_id = (
        "trm_fem_0f92f7fbf611"
        "_da08_fine_ref_01"
    )

    with reservation.reserve_governed_solver_launch(
        repository_root=root,
        campaign_root=campaign,
        run_id=run_id,
        maximum_campaign_concurrency=1,
        maximum_global_concurrency=4,
    ) as claimed:

        assert claimed.run_id == run_id
        assert claimed.global_slot_index == 0
        assert claimed.campaign_slot_index == 0
        assert claimed.ccx_processes_at_admission == 0
        assert claimed.maximum_campaign_concurrency == 1
        assert claimed.maximum_global_concurrency == 4


    # OS reservation must be released after context exit.
    with reservation.reserve_governed_solver_launch(
        repository_root=root,
        campaign_root=campaign,
        run_id=run_id,
        maximum_campaign_concurrency=1,
        maximum_global_concurrency=4,
    ) as claimed:

        assert claimed.run_id == run_id


def test_global_ccx_capacity_fails_closed(
    tmp_path,
    monkeypatch,
):

    root, campaign = layout(
        tmp_path
    )

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 4,
    )

    with pytest.raises(
        RuntimeError,
        match="ceiling exhausted|capacity exhausted",
    ):

        with reservation.reserve_governed_solver_launch(
            repository_root=root,
            campaign_root=campaign,
            run_id="generic_reference_run",
            maximum_campaign_concurrency=1,
            maximum_global_concurrency=4,
        ):
            pass


def test_rejects_campaign_outside_repository(
    tmp_path,
    monkeypatch,
):

    root = (
        tmp_path
        / "repo"
    )

    root.mkdir()

    campaign = (
        tmp_path
        / "outside"
    )

    campaign.mkdir()

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 0,
    )

    with pytest.raises(
        RuntimeError,
        match="escaped",
    ):

        with reservation.reserve_governed_solver_launch(
            repository_root=root,
            campaign_root=campaign,
            run_id="generic_reference_run",
            maximum_campaign_concurrency=1,
            maximum_global_concurrency=4,
        ):
            pass


@pytest.mark.parametrize(
    "run_id",
    (
        "",
        ".",
        "..",
        "../escape",
        r"a\b",
    ),
)
def test_rejects_invalid_run_identity(
    tmp_path,
    monkeypatch,
    run_id,
):

    root, campaign = layout(
        tmp_path
    )

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 0,
    )

    with pytest.raises(
        RuntimeError,
        match="run identity",
    ):

        with reservation.reserve_governed_solver_launch(
            repository_root=root,
            campaign_root=campaign,
            run_id=run_id,
            maximum_campaign_concurrency=1,
            maximum_global_concurrency=4,
        ):
            pass


@pytest.mark.parametrize(
    (
        "campaign_limit",
        "global_limit",
    ),
    (
        (0, 4),
        (5, 4),
        (1, 0),
        (1, 5),
        (4, 3),
    ),
)
def test_rejects_invalid_capacity(
    tmp_path,
    monkeypatch,
    campaign_limit,
    global_limit,
):

    root, campaign = layout(
        tmp_path
    )

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 0,
    )

    with pytest.raises(
        RuntimeError,
        match="capacity",
    ):

        with reservation.reserve_governed_solver_launch(
            repository_root=root,
            campaign_root=campaign,
            run_id="generic_reference_run",
            maximum_campaign_concurrency=campaign_limit,
            maximum_global_concurrency=global_limit,
        ):
            pass


def test_externally_held_run_lock_fails_cleanly_without_secondary_unlock_error(
    tmp_path,
    monkeypatch,
):
    root, campaign = layout(
        tmp_path
    )

    monkeypatch.setattr(
        reservation,
        "count_running_ccx",
        lambda: 0,
    )

    run_id = (
        "generic_parallel_contention_run"
    )

    lock_path = (
        reservation._run_lock_path(
            campaign_root=campaign,
            run_id=run_id,
        )
    )

    external = (
        reservation._open_lock_file(
            lock_path
        )
    )

    external_locked = False

    try:

        external.seek(0)

        msvcrt.locking(
            external.fileno(),
            msvcrt.LK_NBLCK,
            1,
        )

        external_locked = True

        # The important regression:
        #
        # reservation must report the intended active-run
        # RuntimeError. It must NOT mask that error with a
        # PermissionError from trying to unlock a lock this
        # process never acquired.
        with pytest.raises(
            RuntimeError,
            match="active execution reservation",
        ):

            with reservation.reserve_governed_solver_launch(
                repository_root=root,
                campaign_root=campaign,
                run_id=run_id,
                maximum_campaign_concurrency=2,
                maximum_global_concurrency=4,
            ):
                pass

    finally:

        if external_locked:

            external.seek(0)

            msvcrt.locking(
                external.fileno(),
                msvcrt.LK_UNLCK,
                1,
            )

        external.close()

    # Prove the failed contention path did not leak any
    # reservation owned by the attempted claimant.
    with reservation.reserve_governed_solver_launch(
        repository_root=root,
        campaign_root=campaign,
        run_id=run_id,
        maximum_campaign_concurrency=2,
        maximum_global_concurrency=4,
    ) as claimed:

        assert claimed.run_id == run_id

