"""M5E read-only genuine DOE input catalog; labels, training and holdouts untouched."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT_SOURCES = {
    'src/threadrom/rom_core/features.py': 'b9ff4bc495cd34b016339d48a3d4b421f8234709019fe58522f896d0825139db',
    'src/threadrom/rom_core/feature_projection.py': '8ab2a4752ff11a39083f88368f21cd204d4065823dbe983879d5ebbe3ed3918d',
    'src/threadrom/rom_core/source_lineage.py': '56594995b6a1eb7c2e1e9003c30f3d9127c92cf3c505b7cff9b81a3e1986d8e1',
    'src/threadrom/rom_v1/member_shortening_physical_inputs.py': '44310d96731052bfdfafe576bb516b0059800995cba4b5b30f284704c3e8c724',
    'src/threadrom/rom_v1/member_shortening_source_lineage.py': '14036eb48901d9b1e9b3f0bda3061536a741977f5086a13fd457aaec9fcc7109',
    'docs/phase3_rom_targets/member_shortening_v1.target_contract.json': 'b8fcf7519e1fe805f5093b9f3a0d01f53b64ba705b118e4d271677895e47a2bf',
    'docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json': '5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11',
    'docs/phase4/M5D_REAL_TRAINING_HANDOFF_LOCK_v1.json': '3de0308e8d4c787fbc795faa72a5dbb41da4d69c4315d1caaeb9455f22f165c1',
}
OUTPUT = 'docs/phase4/M5E_REAL_DOE_INPUT_FEATURE_CATALOG_v1.json'

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for buf in iter(lambda: f.read(1024 * 1024), b''):
            h.update(buf)
    return h.hexdigest()

def check(root: Path):
    for rel, expected in ROOT_SOURCES.items():
        p = root / rel
        if not p.is_file() or sha(p) != expected:
            raise RuntimeError('STOP: source integrity mismatch ' + rel)
    print('PASS: 8 exact existing M2/M5/target/admission source pins')

def bytes_json(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=True,
                       allow_nan=False) + '\n').encode('utf-8')

def write_once(path: Path, payload: bytes) -> str:
    expected = hashlib.sha256(payload).hexdigest()
    side = Path(str(path) + '.sha256')
    if path.exists() or side.exists():
        if not (path.is_file() and side.is_file() and
                path.read_bytes() == payload and sha(path) == expected and
                side.read_text(encoding='ascii').strip().split()[0] == expected):
            raise RuntimeError('STOP: conflicting/partial immutable M5E report')
        print('PASS: existing identical M5E report verified')
        return expected
    # No writes occur until all source checks and input catalog validation have passed.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(payload)
    with side.open('x', encoding='ascii', newline='\n') as f:
        f.write(expected + '\n')
    print('CREATED: ' + path.as_posix())
    return expected

def run(root: Path):
    root = root.resolve(strict=True)
    check(root)
    sys.path.insert(0, str(root / 'src'))
    from threadrom.rom_v1.member_shortening_physical_inputs import (
        FIELDS, PhysicalCase, load_candidate_physical_cases, PROPOSAL_SHA256,
    )
    from threadrom.rom_v1.research_input_catalog_v1 import build_catalog
    from threadrom.rom_core.source_lineage import file_sha256
    target = json.loads((root / 'docs/phase3_rom_targets/member_shortening_v1.target_contract.json').read_text('utf-8'))
    admission = json.loads((root / 'docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json').read_text('utf-8'))
    min_train = admission['dataset_population_requirements']['required_training_rows']
    min_blind = admission['dataset_population_requirements']['required_blind_holdout_rows']
    if min_train != 24 or min_blind != 6 or target['target_status'] != 'FROZEN_PRE_TRAINING':
        raise RuntimeError('STOP: frozen target/population requirements changed')
    cases = load_candidate_physical_cases(root)
    if not isinstance(cases, tuple) or not cases or not all(type(c) is PhysicalCase for c in cases):
        raise RuntimeError('STOP: M2D did not supply authentic PhysicalCase records')
    if any(c.proposal_sha256 != PROPOSAL_SHA256 for c in cases):
        raise RuntimeError('STOP: proposal authority drift')
    catalog = build_catalog(cases, FIELDS, target_id='member_shortening_v1',
                            minimum_training_cases=min_train)
    # No enumeration of case IDs or protected holdout membership in public report.
    report = {
        'schema': 'threadrom.phase4.m5e.real_doe_input_feature_catalog.v1',
        'status': catalog.status,
        'scope': 'M2C-selected, M2D-provenanced DOE DESIGN INPUTS ONLY; does not determine all eligible FEM cases',
        'target_id': catalog.target_id,
        'real_design_input_cases_read': catalog.case_count,
        'declared_input_fields': catalog.declared_feature_count,
        'encoded_input_columns': catalog.encoded_column_count,
        'constant_columns_in_this_selected_population': catalog.constant_column_count,
        'frozen_minimum_train_rows': min_train,
        'frozen_blind_rows_not_accessed': min_blind,
        'm5c_minimum_training_rows_for_this_full_schema': catalog.model_core_minimum_train_rows,
        'full_schema_fits_frozen_training_case_budget': catalog.frozen_sample_budget_compatible,
        'capacity_note': 'This is a model-width planning check, NOT a certification or sufficiency decision. Selected candidate input count is not total eligible case count.',
        'feature_contract_sha256': catalog.input_feature_contract_sha256,
        'projection_contract_sha256': catalog.projection_contract_sha256,
        'input_snapshot_sha256': catalog.source_input_snapshot_sha256,
        'feature_matrix_sha256': catalog.feature_matrix_sha256,
        'source_case_commitment_sha256': catalog.source_case_commitment_sha256,
        'source_pins': ROOT_SOURCES,
        'no_prediction_labels_loaded': True,
        'no_solver_execution': True,
        'no_holdout_membership_opened': True,
        'no_daa01_da12_admission': True,
        'no_fem_training': True,
        'no_model_release': True,
        'envelope_note': 'Observed categorical vocabulary is provisional and case-specific; future sizes/materials require new schema and validation.',
        'required_next_evidence': 'Governed source-bound final-accepted FEM response/physics evidence plus separate case-bound DA11 exclusion; numerical certification or explicit owner-research exception must be distinguished',
    }
    digest = write_once(root / OUTPUT, bytes_json(report))
    print('M5E REAL DOE DESIGN INPUT CATALOG VERIFIED')
    print(f'  Selected M2C/M2D source cases: {catalog.case_count} (NOT admitted)')
    print(f'  Input fields: {catalog.declared_feature_count}; encoded columns: {catalog.encoded_column_count}')
    print(f'  M5C rows required for complete full-width design: {catalog.model_core_minimum_train_rows}')
    print(f'  Frozen minimum: {min_train} train + {min_blind} sealed blind')
    print('  Full-width schema fits 24-row budget:', catalog.frozen_sample_budget_compatible)
    print('  SHA256: ' + digest)
    print('NO TARGET LABELS / NO DA11 MEMBERSHIP / NO FEM / NO ADMISSION / NO TRAINING')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    args=parser.parse_args()
    run(Path(args.root))

if __name__ == '__main__':
    main()
