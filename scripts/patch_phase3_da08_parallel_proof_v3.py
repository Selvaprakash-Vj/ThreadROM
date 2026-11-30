from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path


ROOT = Path(r"D:\ThreadROM").resolve()

V2 = Path(
    os.environ["THREADROM_V2"]
)

V3 = Path(
    os.environ["THREADROM_V3"]
)

RESERVATION = Path(
    os.environ["THREADROM_RESERVE"]
)

AUTH = Path(
    os.environ["THREADROM_AUTH"]
)

AMENDMENT = Path(
    os.environ["THREADROM_AMENDMENT"]
)

CURRENT_RESERVATION_SHA = os.environ[
    "THREADROM_CURRENT_RESERVATION_SHA"
]

EXPECTED_V2_SHA = (
    "f9c4a0880d062fa71f2c55fff52cc431"
    "e6c1b318358ab95f2208d0d3e30dedd9"
)

EXPECTED_AUTH_SHA = (
    "ec95fa65dab101c30d477b01eb831063"
    "8b3898f34f910c91fe099ad027346e41"
)

OLD_RESERVATION_SHA = (
    "2066a5f82f542d85c76cc7237c836027"
    "4d047309878a04124514e5e8815b3531"
)


def sha256(path: Path) -> str:

    h = hashlib.sha256()

    with path.open("rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b"",
        ):
            h.update(chunk)

    return h.hexdigest()


def require(
    condition: bool,
    message: str,
) -> None:

    if not condition:
        raise RuntimeError(message)


# ================================================================================================
# INPUT PINS
# ================================================================================================

require(
    sha256(V2) == EXPECTED_V2_SHA,
    "V2 source SHA drift.",
)

require(
    sha256(AUTH) == EXPECTED_AUTH_SHA,
    "DA08 authorization SHA drift.",
)

require(
    sha256(RESERVATION)
    == CURRENT_RESERVATION_SHA,
    "Hardened reservation SHA drift.",
)

require(
    CURRENT_RESERVATION_SHA
    != OLD_RESERVATION_SHA,
    "Hardened reservation not present.",
)


# ================================================================================================
# GOVERNED PARALLEL AMENDMENT
# ================================================================================================

amendment = {
    "schema":
        "threadrom.da08_parallel_execution_amendment.v1",

    "record_status":
        "FINAL",

    "target_id":
        "member_shortening_v1",

    "base_serial_authorization": {
        "relative_path":
            AUTH.relative_to(
                ROOT
            ).as_posix(),

        "sha256":
            EXPECTED_AUTH_SHA,
    },

    "execution_implementation": {
        "generic_reservation_relative_path":
            RESERVATION.relative_to(
                ROOT
            ).as_posix(),

        "generic_reservation_sha256":
            CURRENT_RESERVATION_SHA,
    },

    "transition_state": {
        "completed_ordinals":
            [1, 2, 3, 4, 5],

        "completed_count":
            5,

        "first_unsolved_ordinal":
            6,
    },

    "parallel_scope": {
        "authorized_remaining_ordinals":
            list(
                range(
                    6,
                    20,
                )
            ),

        "maximum_concurrent_da08_fine_runs":
            2,

        "maximum_global_concurrent_ccx":
            4,

        "proof_batch": {
            "lane_A": {
                "ordinals":
                    [6],
            },

            "lane_B": {
                "ordinals":
                    [13],
            },

            "case_count":
                2,
        },

        "automatic_progression_after_proof":
            False,
    },

    "safety": {
        "original_serial_authorization_mutated":
            False,

        "original_v2_runner_mutated":
            False,

        "w06_mutation":
            False,

        "fem_atlas_mutation":
            False,

        "dataset_mutation":
            False,

        "holdout_access":
            False,

        "rom_training":
            False,

        "per_run_duplicate_active_protection":
            True,

        "campaign_capacity_reservation":
            True,

        "global_capacity_reservation":
            True,
    },

    "disposition":
        "DA08_PARALLEL_PROOF_EXECUTION_AUTHORIZED",
}


serialized_amendment = (
    json.dumps(
        amendment,
        indent=2,
        sort_keys=True,
    )
    + "\n"
)

if AMENDMENT.exists():

    require(
        AMENDMENT.read_text(
            encoding="utf-8",
        )
        == serialized_amendment,
        "Existing amendment differs from deterministic authority.",
    )

else:

    AMENDMENT.write_text(
        serialized_amendment,
        encoding="utf-8",
        newline="\n",
    )


AMENDMENT_SHA = sha256(
    AMENDMENT
)


# ================================================================================================
# BUILD V3 FROM EXACT V2
# ================================================================================================

source = V2.read_text(
    encoding="utf-8",
)

original_source = source


def replace_once(
    old: str,
    new: str,
    label: str,
) -> None:

    global source

    count = source.count(
        old
    )

    require(
        count == 1,
        (
            f"{label}: expected exactly one "
            f"match; found {count}."
        ),
    )

    source = source.replace(
        old,
        new,
        1,
    )


# ------------------------------------------------------------------------------------------------
# If V2 internally pinned the old generic implementation, rebind that exact pin.
# ------------------------------------------------------------------------------------------------

old_pin_count = source.count(
    OLD_RESERVATION_SHA
)

require(
    old_pin_count in {
        0,
        1,
    },
    (
        "Unexpected number of old reservation "
        f"SHA pins: {old_pin_count}"
    ),
)

if old_pin_count == 1:

    source = source.replace(
        OLD_RESERVATION_SHA,
        CURRENT_RESERVATION_SHA,
        1,
    )


# ------------------------------------------------------------------------------------------------
# Parallel constants.
# ------------------------------------------------------------------------------------------------

root_line = (
    'ROOT = Path(r"D:\\ThreadROM").resolve()\n'
)

require(
    source.count(
        root_line
    )
    == 1,
    "ROOT declaration seam not found.",
)


parallel_constants = f'''
PARALLEL_DA08_LIMIT = 2

PARALLEL_AMENDMENT_PATH = (
    ROOT
    / "docs"
    / "phase3_rom_dataset_admission"
    / "member_shortening_v1.da08_parallel_execution_amendment.json"
)

EXPECTED_PARALLEL_AMENDMENT_SHA = (
    "{AMENDMENT_SHA}"
)

HARDENED_RESERVATION_PATH = (
    ROOT
    / "src"
    / "threadrom"
    / "factory"
    / "governed_solver_launch_reservation.py"
)

EXPECTED_HARDENED_RESERVATION_SHA = (
    "{CURRENT_RESERVATION_SHA}"
)

LANE_NAME = (
    __import__("os")
    .environ
    .get(
        "THREADROM_DA08_LANE",
        "",
    )
    .strip()
    .upper()
)

LANE_ORDINALS_BY_NAME = {{
    "A": frozenset({{6}}),
    "B": frozenset({{13}}),
}}

if LANE_NAME not in LANE_ORDINALS_BY_NAME:
    raise RuntimeError(
        "THREADROM_DA08_LANE must be A or B."
    )

LANE_ORDINALS = (
    LANE_ORDINALS_BY_NAME[
        LANE_NAME
    ]
)

'''


source = source.replace(
    root_line,
    root_line
    + parallel_constants,
    1,
)


# ------------------------------------------------------------------------------------------------
# Pin parallel authority + hardened reservation.
# ------------------------------------------------------------------------------------------------

source_pin_loop = (
    "for path, expected in SOURCE_PINS.items():"
)

require(
    source.count(
        source_pin_loop
    )
    == 1,
    "SOURCE_PINS seam not found.",
)


new_pins = '''
if (
    not PARALLEL_AMENDMENT_PATH.is_file()
    or sha256(
        PARALLEL_AMENDMENT_PATH
    )
    != EXPECTED_PARALLEL_AMENDMENT_SHA
):
    raise RuntimeError(
        "DA08 parallel execution amendment drift."
    )


if (
    not HARDENED_RESERVATION_PATH.is_file()
    or sha256(
        HARDENED_RESERVATION_PATH
    )
    != EXPECTED_HARDENED_RESERVATION_SHA
):
    raise RuntimeError(
        "Governed reservation implementation drift."
    )


'''


source = source.replace(
    source_pin_loop,
    new_pins
    + source_pin_loop,
    1,
)


# ------------------------------------------------------------------------------------------------
# Human-readable execution mode.
# ------------------------------------------------------------------------------------------------

source = source.replace(
    "GOVERNED SERIAL TRUE-GLOBAL-FINE REFERENCE EXECUTION",
    "GOVERNED PARALLEL-PROOF TRUE-GLOBAL-FINE REFERENCE EXECUTION",
)

source = source.replace(
    "19 CASES - ONE CALCULIX AT A TIME",
    "TWO GOVERNED LANES - ONE TRUE-FINE CASE PER LANE",
)


# ------------------------------------------------------------------------------------------------
# Initial/final process checks:
#
# in parallel mode, one other DA08 ccx is legitimate.
# ------------------------------------------------------------------------------------------------

require(
    source.count(
        "if count_running_ccx() != 0:"
    )
    == 2,
    "Expected exactly two serial global ccx guards.",
)

source = source.replace(
    "if count_running_ccx() != 0:",
    "if count_running_ccx() >= PARALLEL_DA08_LIMIT:",
)


# ------------------------------------------------------------------------------------------------
# Per-case serial assumptions.
# ------------------------------------------------------------------------------------------------

replace_once(
    "if running_before != 0:",
    "if running_before >= PARALLEL_DA08_LIMIT:",
    "running-before guard",
)

source = source.replace(
    'f"{case_id}: DA08 serial launch "',
    'f"{case_id}: DA08 parallel capacity "',
)

source = source.replace(
    'f"requires zero existing ccx; "',
    'f"is exhausted; "',
)


replace_once(
    "maximum_campaign_concurrency=1,",
    "maximum_campaign_concurrency=PARALLEL_DA08_LIMIT,",
    "campaign reservation limit",
)


source = source.replace(
    "DA08 campaign-local capacity = 1;",
    "DA08 campaign-local capacity = 2;",
)


replace_once(
    "if running_after != 0:",
    "if running_after >= PARALLEL_DA08_LIMIT:",
    "running-after guard",
)

source = source.replace(
    'f"after serial solve: {running_after}"',
    'f"after parallel solve: {running_after}"',
)


# ------------------------------------------------------------------------------------------------
# Per-case immutable evidence records concurrency=2.
# ------------------------------------------------------------------------------------------------

source, concurrency_field_count = re.subn(
    r'("maximum_concurrent_da08":\s*\n\s*)1,',
    r'\g<1>PARALLEL_DA08_LIMIT,',
    source,
)

require(
    concurrency_field_count >= 1,
    "No concurrency evidence field patched.",
)


# ------------------------------------------------------------------------------------------------
# Bind parallel amendment to per-case immutable evidence.
# ------------------------------------------------------------------------------------------------

disposition_needle = (
    '        "disposition":\n'
    '            "DA08_FINE_REFERENCE_FEM_SUCCEEDED",'
)

require(
    source.count(
        disposition_needle
    )
    == 1,
    "Per-case success evidence seam not found.",
)


amendment_evidence = (
    '        "parallel_execution_amendment": {\n'
    '            "relative_path":\n'
    '                relative(\n'
    '                    PARALLEL_AMENDMENT_PATH\n'
    '                ),\n'
    '            "sha256":\n'
    '                EXPECTED_PARALLEL_AMENDMENT_SHA,\n'
    '        },\n\n'
    + disposition_needle
)


source = source.replace(
    disposition_needle,
    amendment_evidence,
    1,
)


# ------------------------------------------------------------------------------------------------
# Lane filtering.
# ------------------------------------------------------------------------------------------------

execution_marker = (
    "# SERIAL EXECUTION"
)

execution_index = source.find(
    execution_marker
)

require(
    execution_index >= 0,
    "Execution-loop marker absent.",
)

prefix = source[
    :execution_index
]

tail = source[
    execution_index:
]


case_id_needle = (
    '    case_id = row[\n'
    '        "case_id"\n'
    '    ]\n'
)

require(
    tail.count(
        case_id_needle
    )
    == 1,
    "Execution-loop case seam not unique.",
)


case_filter = (
    case_id_needle
    + '\n'
    + '    if row["ordinal"] not in LANE_ORDINALS:\n'
    + '        continue\n'
)


tail = tail.replace(
    case_id_needle,
    case_filter,
    1,
)


source = (
    prefix
    + tail
)


# ------------------------------------------------------------------------------------------------
# Proof lanes exit after their exact single case.
#
# Original full-campaign closure remains unreachable.
# ------------------------------------------------------------------------------------------------

final_marker = (
    "# FINAL CAMPAIGN CERTIFICATE"
)

final_index = source.find(
    final_marker
)

require(
    final_index >= 0,
    "Final campaign marker absent.",
)


insert_at = (
    source.rfind(
        "\n",
        0,
        final_index,
    )
    + 1
)


lane_exit = '''
if len(completed) != len(LANE_ORDINALS):
    raise RuntimeError(
        "Parallel proof lane did not complete "
        "its exact authorized case set."
    )

print()
print("=" * 120)
print(
    f"DA08 PARALLEL PROOF LANE {LANE_NAME} COMPLETE"
)
print("=" * 120)
print(
    "Completed ordinals :",
    sorted(
        LANE_ORDINALS
    ),
)
print(
    "Completed count    :",
    len(
        completed
    ),
)
print(
    "Parallel limit     :",
    PARALLEL_DA08_LIMIT,
)
print(
    "Disposition        : "
    "DA08_PARALLEL_PROOF_LANE_SUCCEEDED"
)
print("=" * 120)

raise SystemExit(0)


'''


source = (
    source[:insert_at]
    + lane_exit
    + source[insert_at:]
)


# ================================================================================================
# SANITY
# ================================================================================================

require(
    source != original_source,
    "V3 transformation produced no changes.",
)

require(
    "if running_before != 0:"
    not in source,
    "Serial running-before assumption survived.",
)

require(
    "if running_after != 0:"
    not in source,
    "Serial running-after assumption survived.",
)

require(
    "maximum_campaign_concurrency=1,"
    not in source,
    "Serial campaign concurrency survived.",
)


# ================================================================================================
# DETERMINISTIC WRITE
# ================================================================================================

if V3.exists():

    require(
        V3.read_text(
            encoding="utf-8",
        )
        == source,
        "Existing V3 differs from deterministic build.",
    )

else:

    V3.write_text(
        source,
        encoding="utf-8",
        newline="\n",
    )


print(
    "PASS: original V2 preserved."
)

print(
    "PASS: serial authority preserved."
)

print(
    "PASS: parallel amendment frozen."
)

print(
    "PASS: V3 parallel proof runner built."
)

print(
    "Hardened reservation SHA:",
    CURRENT_RESERVATION_SHA,
)

print(
    "Parallel amendment SHA :",
    AMENDMENT_SHA,
)

print(
    "V3 SHA                :",
    sha256(
        V3
    ),
)
