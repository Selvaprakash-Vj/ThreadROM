from __future__ import annotations

import hashlib
from pathlib import Path


ROOT = Path(r"D:\ThreadROM")

V1 = (
    ROOT
    / "scripts"
    / "run_phase3_da08_fine_reference_campaign_v1.py"
)

V2 = (
    ROOT
    / "scripts"
    / "run_phase3_da08_fine_reference_campaign_v2.py"
)

GENERIC = (
    ROOT
    / "src"
    / "threadrom"
    / "factory"
    / "governed_solver_launch_reservation.py"
)

EXPECTED_V1_SHA = (
    "2c10b68bacb076b588f0b9ae2ebe9b54eca7c1fc9fed823abe021c16e98a9186"
)


def sha256(
    path: Path,
) -> str:

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


if sha256(V1) != EXPECTED_V1_SHA:

    raise RuntimeError(
        "Pinned DA08 V1 SHA drift."
    )


if V2.exists():

    raise RuntimeError(
        "DA08 V2 already exists."
    )


generic_sha = sha256(
    GENERIC
)


text = V1.read_text(
    encoding="utf-8-sig"
)


# =================================================================================================
# Replace calibration-specific reservation import.
# =================================================================================================

old_import = '''from threadrom.factory.production_doe_launch_fence import (
    MAXIMUM_CONCURRENT_CCX,
    count_running_ccx,
    reserve_adaptive_trial_launch,
)
'''


new_import = '''from threadrom.factory.production_doe_launch_fence import (
    MAXIMUM_CONCURRENT_CCX,
    count_running_ccx,
)

from threadrom.factory.governed_solver_launch_reservation import (
    reserve_governed_solver_launch,
)
'''


if text.count(
    old_import
) != 1:

    raise RuntimeError(
        "Expected exactly one adaptive-reservation "
        "import seam."
    )


text = text.replace(
    old_import,
    new_import,
    1,
)


# =================================================================================================
# Add exact new generic module SHA pin.
# =================================================================================================

pins_anchor = '''SOURCE_PINS = {
'''


if text.count(
    pins_anchor
) != 1:

    raise RuntimeError(
        "SOURCE_PINS anchor drift."
    )


generic_pin = f'''SOURCE_PINS = {{
    (
        ROOT
        / "src"
        / "threadrom"
        / "factory"
        / "governed_solver_launch_reservation.py"
    ):
        "{generic_sha}",

'''


text = text.replace(
    pins_anchor,
    generic_pin,
    1,
)


# =================================================================================================
# Replace only the launch-reservation seam.
# =================================================================================================

old_call = '''        with reserve_adaptive_trial_launch(
            campaign_root=(
                ARTIFACT_ROOT
            ),
            case_run_id=(
                case_run_id
            ),
            trial_run_id=(
                run_id
            ),
            maximum_authorized_ccx=1,
            allow_initial_trial=True,
        ):

            result = (
'''


new_call = '''        with reserve_governed_solver_launch(
            repository_root=(
                ROOT
            ),
            campaign_root=(
                ARTIFACT_ROOT
            ),
            run_id=(
                run_id
            ),
            maximum_campaign_concurrency=1,
            maximum_global_concurrency=(
                MAXIMUM_CONCURRENT_CCX
            ),
        ) as reservation:

            print(
                "Global slot :",
                reservation
                .global_slot_index,
            )

            print(
                "Campaign slot:",
                reservation
                .campaign_slot_index,
            )

            result = (
'''


if text.count(
    old_call
) != 1:

    raise RuntimeError(
        "Expected exactly one DA08 adaptive "
        "reservation call seam."
    )


text = text.replace(
    old_call,
    new_call,
    1,
)


# =================================================================================================
# Correct the execution-safety comment.
# =================================================================================================

old_comment = '''        # The shared ThreadROM launch reservation performs
        # the global ccx-capacity check while the DA08
        # authorization additionally constrains this
        # campaign to one solver at a time.
'''


new_comment = '''        # Generic governed reservation:
        #
        # - arbitrary authorized run identity;
        # - repository-global capacity reservation;
        # - DA08 campaign-local capacity = 1;
        # - per-run duplicate-active protection;
        # - live global ccx count remains mandatory.
'''


if old_comment in text:

    text = text.replace(
        old_comment,
        new_comment,
        1,
    )


V2.write_text(
    text,
    encoding="utf-8",
    newline="\n",
)


print(
    "PASS: DA08 V1 SHA pinned."
)

print(
    "PASS: V1 preserved."
)

print(
    "PASS: calibration-specific reservation removed."
)

print(
    "PASS: generic governed reservation bound."
)

print(
    "Generic reservation SHA:",
    generic_sha,
)

print(
    "V2 SHA:",
    sha256(
        V2
    ),
)
