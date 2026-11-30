"""Inspect pinned DOE design inputs as quarantined member-shortening feature rows."""
from pathlib import Path
from threadrom.rom_v1.member_shortening_physical_inputs import (
    load_candidate_physical_cases, provisional_feature_projection,
)


def main():
    root = Path(r"D:\ThreadROM")
    cases = load_candidate_physical_cases(root)
    fc, projection, batch = provisional_feature_projection(cases)
    print("=" * 82)
    print("THREADROM M2D - PINNED PHYSICAL DOE INPUTS -> QUARANTINED FEATURE ROWS")
    print("NO SOLVER / NO FRD / NO CERTIFICATION / NO ADMISSION / NO TRAINING")
    print("=" * 82)
    for c in cases:
        print("\nCASE:", c.case_id)
        print("Case SHA256:", c.case_hash)
        print("Accepted production run:", c.source_run_id)
        print("DOE proposal SHA256:", c.proposal_sha256)
        print("Physical input fingerprint:", c.input_snapshot_sha256)
        for name, value, unit in c.engineering_inputs:
            print(f"  {name}: {value} [{unit}]")
        assert not c.solver_deck_parity_verified
        assert not c.training_authorized and not c.dataset_admitted
    print("\nFeature contract SHA256:", fc.sha256)
    print("Projection SHA256:", projection.sha256)
    print("Quarantined feature matrix SHA256:", batch.feature_matrix.sha256)
    print("Feature rows:", len(batch.feature_matrix.row_ids))
    print("Feature columns:", len(batch.feature_matrix.column_names))
    assert len(cases) == 2 and len(batch.feature_matrix.row_ids) == 2
    assert not batch.training_authorized and not batch.admission_performed
    print("\nPASS: real physical candidate inputs projected deterministically")
    print("DECK-INPUT PARITY: NOT PROVEN")
    print("UNIT AUTHORITY: FROZEN DOE FIELD-NAME CONVENTION ONLY")
    print("DA08 NUMERICAL CERTIFICATION: NOT ISSUED")
    print("DA01-DA12 DATASET ADMISSION / TRAINING: NOT AUTHORIZED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
