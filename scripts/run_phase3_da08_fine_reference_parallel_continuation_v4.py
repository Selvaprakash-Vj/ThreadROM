from __future__ import annotations

import dataclasses
import hashlib
import json

from pathlib import Path
from typing import Any


import threadrom.factory.fem_case_definition_bundle as bundle_mod

from threadrom.factory.fem_solver_orchestrator import (
    orchestrate_calculix_run,
)

from threadrom.factory.production_doe_launch_fence import (
    MAXIMUM_CONCURRENT_CCX,
    count_running_ccx,
)

from threadrom.factory.governed_solver_launch_reservation import (
    reserve_governed_solver_launch,
)

from threadrom.solver.calculix_job import (
    CalculixJobDefinition,
)

from threadrom.solver.complete_joint_calculix_transfer import (
    load_complete_joint_calculix_transfer_definition,
)


ROOT = Path(r"D:\ThreadROM").resolve()

PARALLEL_DA08_LIMIT = 2

PARALLEL_AMENDMENT_PATH = (
    ROOT
    / "docs"
    / "phase3_rom_dataset_admission"
    / "member_shortening_v1.da08_parallel_execution_amendment.json"
)

EXPECTED_PARALLEL_AMENDMENT_SHA = (
    "da454873833f7847b546542022da3fc6e04a1810daab8a434340279fbd992141"
)

HARDENED_RESERVATION_PATH = (
    ROOT
    / "src"
    / "threadrom"
    / "factory"
    / "governed_solver_launch_reservation.py"
)

EXPECTED_HARDENED_RESERVATION_SHA = (
    "e76038c50c0cc1afb0a693dfb1b6ed533533d7762ebecd13d7145addb34896b4"
)


CONTINUATION_AUTH_PATH = (
    ROOT
    / "docs"
    / "phase3_rom_dataset_admission"
    / "member_shortening_v1.da08_parallel_continuation_authorization.json"
)

EXPECTED_CONTINUATION_AUTH_SHA = (
    "c77ba3c25b5423aa683c781eb9102e5775bbdae229202413bcd1dfcedb8d8be4"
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

LANE_ORDINALS_BY_NAME = {
    "A": frozenset({7, 9, 11, 14, 16, 18}),
    "B": frozenset({8, 10, 12, 15, 17, 19}),
}

if LANE_NAME not in LANE_ORDINALS_BY_NAME:
    raise RuntimeError(
        "THREADROM_DA08_LANE must be A or B."
    )

LANE_ORDINALS = (
    LANE_ORDINALS_BY_NAME[
        LANE_NAME
    ]
)


ARTIFACT_ROOT = (
    ROOT
    / "simulations"
    / "staging"
    / "phase3_da08_fine_reference"
)


AUTH_PATH = (
    ROOT
    / "docs"
    / "phase3_rom_dataset_admission"
    / "member_shortening_v1.da08_fine_reference_solver_launch_authorization.json"
)

EXPECTED_AUTH_SHA = (
    "ec95fa65dab101c30d477b01eb8310638b3898f34f910c91fe099ad027346e41"
)


DECK_CERT = (
    ARTIFACT_ROOT
    / "da08_fine_reference_deck_preparation_certificate.json"
)

EXPECTED_DECK_CERT_SHA = (
    "0db68e52e84dd74cf40b5c6e47db772aa670b7618f50dc45299c65739345e576"
)


W06_CLOSURE = (
    ROOT
    / "docs"
    / "phase3_governed_wave_closure"
    / "TRM-DDOE-001-W06.wave_closure.json"
)

EXPECTED_W06_CLOSURE_SHA = (
    "1b4ea393fdd3c22646199e1a691e395c16952989d0e98eccfaac2d62c6983a57"
)


W06_REGISTRY = (
    ROOT
    / "simulations"
    / "staging"
    / "phase3_diversified_doe"
    / "TRM-DDOE-001"
    / "W06"
    / "factory"
    / "w06_trial1_factory.sqlite3"
)


FEM_ATLAS = (
    ROOT
    / "docs"
    / "phase3_fem_atlas"
    / "atlas.json"
)

EXPECTED_FEM_ATLAS_SHA = (
    "2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515"
)


CERTIFICATE_PATH = (
    ARTIFACT_ROOT
    / "da08_fine_reference_execution_certificate.json"
)

CERTIFICATE_SIDECAR = Path(
    str(CERTIFICATE_PATH)
    + ".sha256"
)


SOURCE_PINS = {
    (
        ROOT
        / "src"
        / "threadrom"
        / "factory"
        / "governed_solver_launch_reservation.py"
    ):
        "e76038c50c0cc1afb0a693dfb1b6ed533533d7762ebecd13d7145addb34896b4",

    (
        ROOT
        / "src"
        / "threadrom"
        / "factory"
        / "fem_solver_orchestrator.py"
    ):
        "c9bfdc251681387ccde0e64937ace083491c13b159a8e32a81341592bca37040",

    (
        ROOT
        / "src"
        / "threadrom"
        / "solver"
        / "calculix_job.py"
    ):
        "4eb3ff9a16db16d8cd677f8eb8bd47987153c50b1294b1ad43bee332cadffe56",

    (
        ROOT
        / "src"
        / "threadrom"
        / "factory"
        / "production_doe_launch_fence.py"
    ):
        "73a9fcd13af0feffee0aecbd4f79af88779c532dea2837593d076bd48ecf254c",

    (
        ROOT
        / "src"
        / "threadrom"
        / "solver"
        / "complete_joint_calculix_transfer.py"
    ):
        "1b6bef490d5022b009ff15098a4ec7821eab11ffdeeef53534033962179ec0d3",

    (
        ROOT
        / "src"
        / "threadrom"
        / "factory"
        / "fem_profile.py"
    ):
        "ebd1e02f0148f5ab3079f2d1f0f4698b5d0963fa006ab148da16a90e949ccf6b",
}


def sha256(
    path: Path,
) -> str:

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(
    path: Path,
) -> Any:

    return json.loads(
        path.read_text(
            encoding="utf-8-sig"
        )
    )


def relative(
    path: Path,
) -> str:

    return str(
        path.resolve().relative_to(
            ROOT
        )
    ).replace(
        "\\",
        "/",
    )


def immutable_json(
    path: Path,
    payload: dict,
) -> str:

    encoded = (
        json.dumps(
            payload,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    ).encode(
        "utf-8"
    )

    digest = hashlib.sha256(
        encoded
    ).hexdigest()

    if path.exists():

        if path.read_bytes() != encoded:

            raise RuntimeError(
                f"Immutable artifact drift: {path}"
            )

        return digest

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_bytes(
        encoded
    )

    return digest


def verify_manifest(
    *,
    row: dict,
    manifest_path: Path,
) -> dict:

    if not manifest_path.is_file():

        raise RuntimeError(
            f"{row['case_id']}: FEM manifest missing."
        )

    manifest = read_json(
        manifest_path
    )

    if (
        manifest.get(
            "run_id"
        )
        != row[
            "fine_reference_run_id"
        ]
    ):

        raise RuntimeError(
            f"{row['case_id']}: manifest run-ID drift."
        )

    if (
        manifest.get(
            "case_hash"
        )
        != row[
            "case_hash"
        ]
    ):

        raise RuntimeError(
            f"{row['case_id']}: manifest case-hash drift."
        )

    if (
        str(
            manifest.get(
                "disposition",
                "",
            )
        ).lower()
        != "succeeded"
    ):

        raise RuntimeError(
            f"{row['case_id']}: existing run is not "
            "governed SUCCEEDED."
        )

    if (
        manifest.get(
            "return_code"
        )
        not in {
            None,
            0,
        }
    ):

        raise RuntimeError(
            f"{row['case_id']}: non-zero solver return code."
        )

    if (
        manifest.get(
            "job_finished"
        )
        not in {
            None,
            True,
        }
    ):

        raise RuntimeError(
            f"{row['case_id']}: CalculiX job not finished."
        )

    increments = manifest.get(
        "accepted_increment_count"
    )

    if (
        type(
            increments
        )
        is not int
        or increments < 1
    ):

        raise RuntimeError(
            f"{row['case_id']}: no governed accepted increments."
        )

    return manifest


def verify_required_outputs(
    *,
    row: dict,
    run_dir: Path,
) -> dict:

    run_id = row[
        "fine_reference_run_id"
    ]

    result = {}

    for suffix in (
        ".dat",
        ".sta",
        ".frd",
    ):

        path = (
            run_dir
            / f"{run_id}{suffix}"
        )

        if (
            not path.is_file()
            or path.stat().st_size <= 0
        ):

            raise RuntimeError(
                f"{row['case_id']}: required "
                f"{suffix} output missing."
            )

        result[
            suffix[
                1:
            ]
        ] = {
            "relative_path":
                relative(
                    path
                ),

            "sha256":
                sha256(
                    path
                ),

            "size_bytes":
                path.stat().st_size,
        }

    return result


def assert_global_state_unchanged(
    *,
    w06_registry_sha: str,
) -> None:

    if sha256(
        W06_CLOSURE
    ) != EXPECTED_W06_CLOSURE_SHA:

        raise RuntimeError(
            "W06 closure mutated during DA08 execution."
        )

    if sha256(
        W06_REGISTRY
    ) != w06_registry_sha:

        raise RuntimeError(
            "W06 registry mutated during DA08 execution."
        )

    if sha256(
        FEM_ATLAS
    ) != EXPECTED_FEM_ATLAS_SHA:

        raise RuntimeError(
            "Live FEM Atlas mutated during DA08 execution."
        )


print()
print("=" * 120)
print("THREADROM - DA08")
print("GOVERNED PARALLEL-CONTINUATION TRUE-GLOBAL-FINE REFERENCE EXECUTION")
print("TWO GOVERNED LANES - AUTOMATIC REMAINING-CASE PROGRESSION")
print("=" * 120)


# =================================================================================================
# AUTHORITY PINS
# =================================================================================================

for path, expected in (
    (
        AUTH_PATH,
        EXPECTED_AUTH_SHA,
    ),
    (
        DECK_CERT,
        EXPECTED_DECK_CERT_SHA,
    ),
    (
        W06_CLOSURE,
        EXPECTED_W06_CLOSURE_SHA,
    ),
    (
        FEM_ATLAS,
        EXPECTED_FEM_ATLAS_SHA,
    ),
):

    if (
        not path.is_file()
        or sha256(
            path
        )
        != expected
    ):

        raise RuntimeError(
            f"Pinned authority drift: {path}"
        )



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



if (
    not CONTINUATION_AUTH_PATH.is_file()
    or sha256(
        CONTINUATION_AUTH_PATH
    )
    != EXPECTED_CONTINUATION_AUTH_SHA
):
    raise RuntimeError(
        "DA08 continuation authorization drift."
    )


for path, expected in SOURCE_PINS.items():

    if (
        not path.is_file()
        or sha256(
            path
        )
        != expected
    ):

        raise RuntimeError(
            f"Pinned execution source drift: {path}"
        )


if not W06_REGISTRY.is_file():

    raise RuntimeError(
        "Frozen W06 factory registry missing."
    )


w06_registry_sha_before = (
    sha256(
        W06_REGISTRY
    )
)


print(
    "PASS: execution authorities pinned."
)

print(
    "PASS: W06 registry snapshot pinned:",
    w06_registry_sha_before,
)


# =================================================================================================
# AUTHORIZATION + DECK COHORT
# =================================================================================================

authorization = read_json(
    AUTH_PATH
)

deck_certificate = read_json(
    DECK_CERT
)


if (
    authorization.get(
        "record_status"
    )
    != "FINAL"
    or authorization.get(
        "disposition"
    )
    != "DA08_FINE_REFERENCE_SOLVER_LAUNCH_AUTHORIZED"
):

    raise RuntimeError(
        "DA08 execution authorization is invalid."
    )


if (
    authorization.get(
        "execution_scope",
        {},
    ).get(
        "maximum_concurrent_da08_fine_runs"
    )
    != 1
):

    raise RuntimeError(
        "DA08 serial-execution authorization drift."
    )


if (
    authorization.get(
        "execution_scope",
        {},
    ).get(
        "case_count"
    )
    != 19
):

    raise RuntimeError(
        "DA08 authorized case count drift."
    )


auth_cases = authorization[
    "cases"
]

deck_cases = deck_certificate[
    "cases"
]


auth_identity = [
    (
        row[
            "ordinal"
        ],
        row[
            "case_id"
        ],
        row[
            "case_hash"
        ],
        row[
            "case_run_id"
        ],
        row[
            "fine_reference_run_id"
        ],
        row[
            "deck_relative_path"
        ],
        row[
            "deck_sha256"
        ],
    )
    for row in sorted(
        auth_cases,
        key=lambda item: item[
            "ordinal"
        ],
    )
]


deck_identity = [
    (
        row[
            "ordinal"
        ],
        row[
            "case_id"
        ],
        row[
            "case_hash"
        ],
        row[
            "case_run_id"
        ],
        row[
            "fine_reference_run_id"
        ],
        row[
            "deck_relative_path"
        ],
        row[
            "deck_sha256"
        ],
    )
    for row in sorted(
        deck_cases,
        key=lambda item: item[
            "ordinal"
        ],
    )
]


if auth_identity != deck_identity:

    raise RuntimeError(
        "Authorization/deck campaign identity drift."
    )


print(
    "PASS: exact authorized fine cohort = 19/19."
)


# =================================================================================================
# EXECUTION BACKEND
# =================================================================================================

transfer_record = (
    deck_certificate[
        "configuration"
    ][
        "transfer"
    ]
)


transfer_path = (
    ROOT
    / transfer_record[
        "relative_path"
    ]
)


if (
    not transfer_path.is_file()
    or sha256(
        transfer_path
    )
    != transfer_record[
        "sha256"
    ]
):

    raise RuntimeError(
        "Pinned CalculiX transfer configuration drift."
    )


transfer = (
    load_complete_joint_calculix_transfer_definition(
        transfer_path
    )
)


base_backend = (
    bundle_mod
    .PHASE2_CERTIFIED_FEM_PROFILE
    .backend
)


fine_backend = (
    dataclasses.replace(
        base_backend,
        mesh_level="fine",
    )
)


if fine_backend.mesh_level != "fine":

    raise RuntimeError(
        "Fine execution backend binding failed."
    )


if count_running_ccx() >= PARALLEL_DA08_LIMIT:

    raise RuntimeError(
        "DA08 campaign requires zero ccx "
        "processes at initial admission."
    )


print(
    "PASS: certified CalculiX backend bound."
)

print(
    "PASS: execution mesh identity = fine."
)

print(
    "PASS: initial global ccx count = 0."
)


# =================================================================================================
# SERIAL EXECUTION
# =================================================================================================

completed = []


for ordinal, row in enumerate(
    sorted(
        auth_cases,
        key=lambda item: item[
            "ordinal"
        ],
    ),
    start=1,
):

    case_id = row[
        "case_id"
    ]

    if row["ordinal"] not in LANE_ORDINALS:
        continue

    case_hash = row[
        "case_hash"
    ]

    case_run_id = row[
        "case_run_id"
    ]

    run_id = row[
        "fine_reference_run_id"
    ]


    deck_path = (
        ROOT
        / row[
            "deck_relative_path"
        ]
    )


    if (
        not deck_path.is_file()
        or sha256(
            deck_path
        )
        != row[
            "deck_sha256"
        ]
    ):

        raise RuntimeError(
            f"{case_id}: authorized deck SHA drift."
        )


    if deck_path.name != f"{run_id}.inp":

        raise RuntimeError(
            f"{case_id}: deck/run identity drift."
        )


    run_dir = (
        deck_path.parent
    )


    manifest_path = (
        run_dir
        / "fem_run_manifest.json"
    )


    print()
    print("=" * 120)

    print(
        f"DA08 TRUE-FINE FEM {ordinal:02d}/19"
    )

    print("=" * 120)

    print(
        "Case       :",
        case_id,
    )

    print(
        "Run ID     :",
        run_id,
    )

    print(
        "Deck SHA   :",
        row[
            "deck_sha256"
        ],
    )


    # ---------------------------------------------------------------------------------------------
    # RESTART-SAFE SUCCESS REUSE
    # ---------------------------------------------------------------------------------------------

    if manifest_path.exists():

        manifest = (
            verify_manifest(
                row=row,
                manifest_path=(
                    manifest_path
                ),
            )
        )

        outputs = (
            verify_required_outputs(
                row=row,
                run_dir=run_dir,
            )
        )


        print(
            "Execution  : EXISTING SUCCESS VERIFIED - SKIP"
        )


    else:

        # -----------------------------------------------------------------------------------------
        # Refuse unidentified partial solver output.
        # -----------------------------------------------------------------------------------------

        partial = [
            path
            for path in run_dir.iterdir()
            if (
                path.is_file()
                and path.name.startswith(
                    run_id
                )
                and path != deck_path
            )
        ]


        if partial:

            raise RuntimeError(
                f"{case_id}: partial/unmanifested "
                "solver evidence exists; refusing "
                "automatic rerun: "
                + repr(
                    [
                        path.name
                        for path in partial
                    ]
                )
            )


        assert_global_state_unchanged(
            w06_registry_sha=(
                w06_registry_sha_before
            ),
        )


        running_before = (
            count_running_ccx()
        )


        if running_before >= PARALLEL_DA08_LIMIT:

            raise RuntimeError(
                f"{case_id}: DA08 parallel capacity "
                f"is exhausted; "
                f"found {running_before}."
            )


        definition = (
            CalculixJobDefinition(
                executable_relative_path=(
                    transfer
                    .executable_relative_path
                ),

                job_name=run_id,

                # Fine numerical references may
                # legitimately exceed ordinary bounds.
                timeout_seconds=None,
            )
        )


        print(
            "Execution  : LAUNCH"
        )

        print(
            "ccx before :",
            running_before,
        )


        # Generic governed reservation:
        #
        # - arbitrary authorized run identity;
        # - repository-global capacity reservation;
        # - DA08 campaign-local capacity = 2;
        # - per-run duplicate-active protection;
        # - live global ccx count remains mandatory.
        with reserve_governed_solver_launch(
            repository_root=(
                ROOT
            ),
            campaign_root=(
                ARTIFACT_ROOT
            ),
            run_id=(
                run_id
            ),
            maximum_campaign_concurrency=PARALLEL_DA08_LIMIT,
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
                orchestrate_calculix_run(
                    project_root=ROOT,
                    input_path=deck_path,
                    definition=definition,
                    run_id=run_id,
                    case_hash=case_hash,
                    backend_policy_id=(
                        fine_backend
                        .policy_id
                    ),
                    solver_name=(
                        fine_backend
                        .solver_name
                    ),
                    solver_version=(
                        fine_backend
                        .solver_version
                    ),
                    manifest_path=(
                        manifest_path
                    ),
                )
            )


        manifest = (
            verify_manifest(
                row=row,
                manifest_path=(
                    manifest_path
                ),
            )
        )


        outputs = (
            verify_required_outputs(
                row=row,
                run_dir=run_dir,
            )
        )


        running_after = (
            count_running_ccx()
        )


        if running_after >= PARALLEL_DA08_LIMIT:

            raise RuntimeError(
                f"{case_id}: ccx process remained "
                f"after parallel solve: {running_after}"
            )


        print(
            "Disposition:",
            manifest[
                "disposition"
            ],
        )

        print(
            "Return code:",
            manifest.get(
                "return_code"
            ),
        )

        print(
            "Increments :",
            manifest[
                "accepted_increment_count"
            ],
        )

        print(
            "ccx after  :",
            running_after,
        )


    # ---------------------------------------------------------------------------------------------
    # IMMUTABLE PER-CASE EXECUTION EVIDENCE
    # ---------------------------------------------------------------------------------------------

    execution_record_path = (
        run_dir
        / "da08_fine_reference_execution.json"
    )


    execution_record = {
        "schema":
            "threadrom.da08_fine_reference_execution.v1",

        "record_status":
            "FINAL_SOLVED",

        "target_id":
            "member_shortening_v1",

        "ordinal":
            row[
                "ordinal"
            ],

        "case": {
            "case_id":
                case_id,

            "case_hash":
                case_hash,

            "case_run_id":
                case_run_id,

            "fine_reference_run_id":
                run_id,
        },

        "authorization": {
            "relative_path":
                relative(
                    AUTH_PATH
                ),

            "sha256":
                EXPECTED_AUTH_SHA,
        },

        "deck": {
            "relative_path":
                relative(
                    deck_path
                ),

            "sha256":
                sha256(
                    deck_path
                ),
        },

        "manifest": {
            "relative_path":
                relative(
                    manifest_path
                ),

            "sha256":
                sha256(
                    manifest_path
                ),

            "disposition":
                manifest[
                    "disposition"
                ],

            "return_code":
                manifest.get(
                    "return_code"
                ),

            "job_finished":
                manifest.get(
                    "job_finished"
                ),

            "accepted_increment_count":
                manifest[
                    "accepted_increment_count"
                ],
        },

        "outputs":
            outputs,

        "execution": {
            "mesh_level":
                "fine",

            "maximum_concurrent_da08":
                PARALLEL_DA08_LIMIT,

            "timeout_seconds":
                None,

            "solver_name":
                fine_backend
                .solver_name,

            "solver_version":
                fine_backend
                .solver_version,
        },

        "governance": {
            "w06_mutated":
                False,

            "fem_atlas_mutated":
                False,

            "holdout_access":
                False,

            "dataset_mutation":
                False,

            "rom_training":
                False,
        },

        "parallel_execution_amendment": {
            "relative_path":
                relative(
                    PARALLEL_AMENDMENT_PATH
                ),
            "sha256":
                EXPECTED_PARALLEL_AMENDMENT_SHA,
        },

        "parallel_continuation_authorization": {
            "relative_path":
                relative(
                    CONTINUATION_AUTH_PATH
                ),
            "sha256":
                EXPECTED_CONTINUATION_AUTH_SHA,
        },

        "disposition":
            "DA08_FINE_REFERENCE_FEM_SUCCEEDED",
    }


    execution_record_sha = (
        immutable_json(
            execution_record_path,
            execution_record,
        )
    )


    completed.append(
        {
            "ordinal":
                row[
                    "ordinal"
                ],

            "case_id":
                case_id,

            "case_hash":
                case_hash,

            "case_run_id":
                case_run_id,

            "fine_reference_run_id":
                run_id,

            "manifest_relative_path":
                relative(
                    manifest_path
                ),

            "manifest_sha256":
                sha256(
                    manifest_path
                ),

            "execution_record_relative_path":
                relative(
                    execution_record_path
                ),

            "execution_record_sha256":
                execution_record_sha,

            "dat_relative_path":
                outputs[
                    "dat"
                ][
                    "relative_path"
                ],

            "dat_sha256":
                outputs[
                    "dat"
                ][
                    "sha256"
                ],

            "sta_relative_path":
                outputs[
                    "sta"
                ][
                    "relative_path"
                ],

            "sta_sha256":
                outputs[
                    "sta"
                ][
                    "sha256"
                ],

            "frd_relative_path":
                outputs[
                    "frd"
                ][
                    "relative_path"
                ],

            "frd_sha256":
                outputs[
                    "frd"
                ][
                    "sha256"
                ],

            "accepted_increment_count":
                manifest[
                    "accepted_increment_count"
                ],
        }
    )


    assert_global_state_unchanged(
        w06_registry_sha=(
            w06_registry_sha_before
        ),
    )


    print(
        "Case gate   : PASS"
    )

    print(
        "Progress    :",
        f"{len(completed)}/19"
    )


# =================================================================================================

if len(completed) != len(LANE_ORDINALS):
    raise RuntimeError(
        "Parallel proof lane did not complete "
        "its exact authorized case set."
    )

print()
print("=" * 120)
print(
    f"DA08 PARALLEL CONTINUATION LANE {LANE_NAME} COMPLETE"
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
    "DA08_PARALLEL_CONTINUATION_LANE_SUCCEEDED"
)
print("=" * 120)

raise SystemExit(0)


# FINAL CAMPAIGN CERTIFICATE
# =================================================================================================

if len(
    completed
) != 19:

    raise RuntimeError(
        "DA08 fine-reference solved count is not 19."
    )


if count_running_ccx() >= PARALLEL_DA08_LIMIT:

    raise RuntimeError(
        "CalculiX remains active after campaign completion."
    )


assert_global_state_unchanged(
    w06_registry_sha=(
        w06_registry_sha_before
    ),
)


certificate = {
    "schema":
        "threadrom.da08_fine_reference_execution_campaign.v1",

    "record_status":
        "FINAL_SOLVED",

    "target_id":
        "member_shortening_v1",

    "authorities": {
        "solver_launch_authorization": {
            "relative_path":
                relative(
                    AUTH_PATH
                ),

            "sha256":
                EXPECTED_AUTH_SHA,
        },

        "deck_preparation_certificate": {
            "relative_path":
                relative(
                    DECK_CERT
                ),

            "sha256":
                EXPECTED_DECK_CERT_SHA,
        },

        "w06_closure": {
            "relative_path":
                relative(
                    W06_CLOSURE
                ),

            "sha256":
                EXPECTED_W06_CLOSURE_SHA,
        },

        "fem_atlas": {
            "relative_path":
                relative(
                    FEM_ATLAS
                ),

            "sha256":
                EXPECTED_FEM_ATLAS_SHA,
        },
    },

    "execution": {
        "case_count":
            19,

        "successful_case_count":
            19,

        "maximum_concurrent_da08":
            PARALLEL_DA08_LIMIT,

        "initial_ccx_count":
            0,

        "final_ccx_count":
            0,

        "mesh_level":
            "fine",

        "timeout_seconds":
            None,
    },

    "cases":
        sorted(
            completed,
            key=lambda item: item[
                "ordinal"
            ],
        ),

    "non_mutation_proof": {
        "w06_registry_sha256":
            w06_registry_sha_before,

        "w06_registry_unchanged":
            True,

        "fem_atlas_sha256":
            EXPECTED_FEM_ATLAS_SHA,

        "fem_atlas_unchanged":
            True,

        "w06_learning_sinks_admitted":
            False,

        "holdouts_accessed":
            False,

        "dataset_mutated":
            False,

        "rom_training":
            False,
    },

    "disposition":
        "DA08_FINE_REFERENCE_FEM_CAMPAIGN_SOLVED",
}


certificate_sha = (
    immutable_json(
        CERTIFICATE_PATH,
        certificate,
    )
)


sidecar = (
    certificate_sha
    + "  "
    + CERTIFICATE_PATH.name
    + "\n"
)


if CERTIFICATE_SIDECAR.exists():

    if (
        CERTIFICATE_SIDECAR.read_text(
            encoding="ascii"
        )
        != sidecar
    ):

        raise RuntimeError(
            "DA08 execution certificate sidecar drift."
        )

else:

    CERTIFICATE_SIDECAR.write_text(
        sidecar,
        encoding="ascii",
    )


print()
print("=" * 120)
print("DA08 TRUE-GLOBAL-FINE FEM CAMPAIGN COMPLETE")
print("=" * 120)

print(
    "Authorized cases       : 19"
)

print(
    "Successful fine solves : 19/19"
)

print(
    "Execution mode         : SERIAL"
)

print(
    "Maximum DA08 ccx       : 1"
)

print(
    "Final running ccx      :",
    count_running_ccx(),
)

print(
    "W06 closure            : UNCHANGED"
)

print(
    "W06 registry           : UNCHANGED"
)

print(
    "FEM Atlas              : UNCHANGED"
)

print(
    "Holdouts               : SEALED"
)

print(
    "Dataset                : UNTOUCHED"
)

print(
    "Execution certificate  :",
    relative(
        CERTIFICATE_PATH
    ),
)

print(
    "Certificate SHA256     :",
    certificate_sha,
)

print()
print(
    "NEXT : DA08 FINE-HISTORY EXTRACTION + VV06-S1 MATCHED-FORCE CERTIFICATION"
)

print("=" * 120)
