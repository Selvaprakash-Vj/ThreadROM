"""ThreadROM Phase 3 bounded evidence closure & Phase 4 architecture handoff.

Records what is complete AND what remains blocked under the frozen protocol.
Does not issue a DA08 numerical certificate, admit a dataset, or claim complete
Phase 3 ROM-admission closure. No solver or FRD access. Idempotent/write-once.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

FROZEN = {
    'protocol': ('docs/phase3_rom_dataset_admission/member_shortening_v1.da08_sentinel_protocol.json', '540e4ec8087bb11a622322ef9733e03a65cbcfc8ea4b62d228eaba5524b12d54'),
    'execution': ('docs/phase3_rom_dataset_admission/member_shortening_v1.da08_execution_reconciliation.json', 'ed053c746868b5200a22ba64c15ca5c46a3cee48680d7c3774f74a7233241f7b'),
    'campaign': ('simulations/staging/phase3_da08_numerical_diagnostics/da08_19_sentinel_diagnostic_campaign_v2.json', '9c0decef9dac0f377dfb954fbb104e59500f1c5bfc9415aa47728ef626c4ad7c'),
    'readiness': ('simulations/staging/phase3_da08_numerical_diagnostics/da08_phase3_closure_readiness_review_v1.json', '686f09483aeae5fad3d5374a55bec54f77ebd1d01f5e80da9822ad8dd4dd20a3'),
    'cohorts': ('simulations/staging/phase3_da08_numerical_diagnostics/da08_11_cohort_disposition_review_v1.json', '5593852bdfd64640a5fdbe53244befa2188fc48bc2d99d6cf5ac2d8249364d07'),
    'admission_contract': ('docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json', '5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11'),
}
RUNNER_CHECKS = {
    'diagnostic_engine_v1': ('scripts/run_phase3_da08_multisize_diagnostic_v1.py', 'd2d29ec6e5d809af9be4d1faec45e9995ac67e82a7ae91c54f229957538f767d'),
    'historical_lineage_adapter_v2': ('scripts/run_phase3_da08_provenance_recovery_v2.py', '4525703638640f05e0fbbf3c8cecf2cc2958f61c1007c3fe36d9196be47aee33'),
    'frozen_numerical_policy': ('config/fem_vv06_s1.toml', '8db299eec9cf653fdbc15454b34d885f9b97382443d176b024ae11bb9307e671'),
    'cohort_review_implementation': ('scripts/threadrom_da08_cohort_review_schemafix_v1.py', '05f9e8d200f60ccdd66763a30d8d91b6f41e08bceb6b7614d717977f125a7c3f'),
}

EXPECTED_DIAGNOSTICS = {
    'S1_GOVERNING_FORCE_DOMAIN_INCOMPLETE': 10,
    'S1_REJECTS_MEDIUM_FOR_P04': 3,
    'S1_SUPPORTS_CONFIRMATION': 6,
}
EXPECTED_COHORTS = {
    'BLOCK_NUMERICAL_REJECTION': 2,
    'CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY': 2,
    'DEFER_GOVERNING_EVIDENCE': 7,
}


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise RuntimeError('STOP: ' + reason)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def get_verified(root: Path, rel: str, expected: str, sidecar: bool = False):
    path = root / rel
    require(path.is_file(), 'Missing evidence: ' + rel)
    require(sha256(path) == expected, 'SHA256 drift: ' + rel)
    if sidecar:
        sc = path.with_suffix('.json.sha256')
        require(sc.is_file(), 'Missing SHA sidecar: ' + rel)
        require(sc.read_text(encoding='ascii').strip() == f'{expected}  {path.name}',
                'Incorrect SHA sidecar: ' + rel)
    return path


def write_once(path: Path, raw: bytes) -> tuple[str, str]:
    digest = hashlib.sha256(raw).hexdigest()
    if path.exists():
        require(path.is_file() and path.read_bytes() == raw,
                'Existing output differs; refusing to replace ' + str(path))
        return digest, 'VERIFIED_EXISTING'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
    require(sha256(path) == digest, 'Output readback mismatch: ' + str(path))
    return digest, 'CREATED'


def verify_case_population(root: Path, campaign: dict, execution: dict, cohort: dict, protocol: dict) -> tuple[list[dict], list[dict]]:
    require(campaign['case_count'] == 19 and len(campaign['cases']) == 19,
            '19-case diagnostic population altered')
    require(len(execution['cases']) == 19, '19-case execution authority altered')
    c_index = {int(r['ordinal']): r for r in campaign['cases']}
    e_index = {int(r['ordinal']): r for r in execution['cases']}
    require(len(c_index) == len(e_index) == 19 and
            set(c_index) == set(e_index) == set(range(1, 20)),
            'Duplicate or missing sentinel ordinals')

    observations = []
    hash_to_ordinal = {}
    for i in range(1, 20):
        cr, er = c_index[i], e_index[i]
        require(cr['case_hash'] == er['case_hash'] and cr['case_id'] == er['case_id'],
                f'S{i:02d}: execution/campaign case mismatch')
        rel = ('simulations/staging/phase3_da08_numerical_diagnostics/'
               f'da08_s{i:02d}_three_metric_diagnostic_v1.json')
        path = get_verified(root, rel, cr['diagnostic_sha256'], sidecar=True)
        obj = json.loads(path.read_text(encoding='utf-8'))
        require(obj['case_hash'] == cr['case_hash'] and obj['case_id'] == cr['case_id']
                and obj['governing_diagnostic_disposition'] == cr['disposition'],
                f'S{i:02d}: diagnostic identity/disposition mismatch')
        require(obj.get('status') == 'FINAL_DIAGNOSTIC_ONLY' and
                obj.get('certification_issued') is False,
                f'S{i:02d}: unexpected numeric certification claim')
        require(len(obj['production_history']) == len(obj['global_fine_history']) == 20,
                f'S{i:02d}: nonlinear histories not complete')
        require(obj['source_mesh_sha256'] == cr['source_mesh_sha256'],
                f'S{i:02d}: medium-mesh SHA drift')
        require(obj['fine_mesh_sha256'] == cr['fine_mesh_sha256'],
                f'S{i:02d}: fine-mesh SHA drift')
        counts = Counter()
        for metric, expected_tol in [('member_shortening_mm', 0.02),
                                     ('bolt_free_span_mean_szz_mpa', 0.03),
                                     ('thread_normal_force_n', 0.03)]:
            m = obj['metrics'][metric]
            require(abs(float(m['tolerance']) - expected_tol) < 1e-12,
                    f'S{i:02d}: frozen tolerance changed')
            points = m['comparison_points']
            require(len(points) == 6, f'S{i:02d}: point grid changed')
            for p, force in zip(points, (5., 10., 15., 18., 19., 19.5)):
                require(abs(float(p['force_kn']) - force) < 1e-9 and
                        p['governing'] is (force >= 18),
                        f'S{i:02d}: force or governing flag mismatch')
                verdict = p.get('point_verdict')
                if verdict is None:
                    require(p.get('status') == 'OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN',
                            f'S{i:02d}: unexplained absent verdict')
                    counts['out_of_domain'] += 1
                else:
                    require(verdict in ('support', 'reject', 'indeterminate'),
                            f'S{i:02d}: invalid point verdict')
                    band = p['relative_difference_band']
                    lo, hi = float(band['lower_relative_difference']), float(band['upper_relative_difference'])
                    require(0 <= lo <= hi, f'S{i:02d}: bad uncertainty band')
                    correct = 'support' if hi <= expected_tol else 'reject' if lo > expected_tol else 'indeterminate'
                    require(verdict == correct, f'S{i:02d}: verdict deviates from frozen tolerance')
                    counts[verdict] += 1
        require(sum(counts.values()) == 18, f'S{i:02d}: incomplete metric grid')
        require(all(cr['point_counts'].get(k, 0) == counts[k] for k in
                    ('support', 'reject', 'indeterminate', 'out_of_domain')),
                f'S{i:02d}: campaign point counts mismatch')

        if cr.get('v2_provenance_sha256'):
            lrel = ('simulations/staging/phase3_da08_numerical_diagnostics/'
                    f'da08_s{i:02d}_source_mesh_provenance_v2.json')
            lp = get_verified(root, lrel, cr['v2_provenance_sha256'], sidecar=True)
            lineage = json.loads(lp.read_text(encoding='utf-8'))
            require(lineage['paired_diagnostic_sha256'] == cr['diagnostic_sha256'],
                    f'S{i:02d}: historical lineage broken')
        hash_to_ordinal[cr['case_hash']] = i
        observations.append({'ordinal': i, 'case_id': cr['case_id'],
                             'case_hash': cr['case_hash'], 'diagnostic_sha256': cr['diagnostic_sha256'],
                             'disposition': cr['disposition']})
    require(len(hash_to_ordinal) == 19, 'Duplicate sentinel case hash')
    require(dict(Counter(x['disposition'] for x in observations)) == EXPECTED_DIAGNOSTICS,
            'Numerical result population differs from previously verified result')

    require(cohort['cohort_count'] == 11 and cohort['sentinel_count'] == 19 and
            len(cohort['cohorts']) == 11 and len(protocol['cohorts']) == 11,
            'Frozen cohort population differs')
    require(cohort['dispositions'] == EXPECTED_COHORTS,
            '11-cohort disposition counts altered')
    selected = set()
    for idx, (frozen, judged) in enumerate(zip(protocol['cohorts'], cohort['cohorts']), 1):
        require(judged['cohort_number'] == idx and
                frozen['thread_designation'] == judged['thread_designation'] and
                frozen['member_material_id'] == judged['member_material_id'] and
                frozen['radial_regime'] == judged['radial_regime'],
                f'C{idx:02d}: frozen cohort identity mismatch')
        ordinals = [hash_to_ordinal[x['case_hash']] for x in frozen['sentinels']]
        require(ordinals == judged['sentinel_ordinals'],
                f'C{idx:02d}: cohort sentinel identity mismatch')
        for ordinal in ordinals:
            require(ordinal not in selected, f'S{ordinal:02d}: repeated in cohorts')
            selected.add(ordinal)
        require(judged['formal_certification_issued'] is False and
                judged['transfer_authorized'] is False and
                judged['admission_authorized'] is False,
                f'C{idx:02d}: unexpected authorization claim')
    require(selected == set(range(1, 20)), 'Cohort mapping incomplete')
    return observations, cohort['cohorts']


def main(root: Path):
    root = root.resolve()
    print('=' * 90, flush=True)
    print('THREADROM - PHASE 3 EVIDENCE BOUNDARY AND PHASE 4 HANDOFF', flush=True)
    print('NO SOLVER - NO FRD RE-EXTRACTION - NO CERTIFICATE OR DATASET ADMISSION', flush=True)
    print('=' * 90, flush=True)

    sources = {}
    for name, (rel, pin) in FROZEN.items():
        path = get_verified(root, rel, pin, sidecar=(name in ('campaign', 'readiness', 'cohorts')))
        sources[name] = json.loads(path.read_text(encoding='utf-8'))
        print('PASS: Frozen ' + name, flush=True)
    for name, (rel, pin) in RUNNER_CHECKS.items():
        get_verified(root, rel, pin)
        print('PASS: Implementation ' + name, flush=True)

    policy = sources['protocol']
    require(policy['future_direct_comparison_protocol']['all_selected_sentinels_must_pass'] is True and
            policy['future_direct_comparison_protocol']['any_failed_sentinel_blocks_cohort_transfer'] is True and
            policy['future_direct_comparison_protocol']['any_indeterminate_sentinel_defers_cohort_transfer'] is True and
            policy['future_region_transfer_rule']['extrapolation_forbidden'] is True,
            'Frozen fail-closed cohort rules drift')
    campaign = sources['campaign']
    require(campaign['status'] == 'DIAGNOSTIC_COMPLETE_NOT_NUMERICALLY_CERTIFIED' and
            campaign['numerical_certificates_issued'] == 0 and
            campaign['dataset_admission_performed'] is False and
            campaign['phase3_closure_issued'] is False,
            'Previously assessed campaign authority changed')
    require(sources['admission_contract']['governance']['dataset_admission_performed'] is False,
            'Frozen admission contract already admits dataset')
    gates = {x['gate_id'] for x in sources['admission_contract']['admission_gates']}
    require({'DA08_NUMERICAL_CERTIFICATION', 'DA09_PROVENANCE',
             'DA10_APPLICABILITY', 'DA11_HOLDOUT_PROTECTION',
             'DA12_PARTITION_BOUNDARY'} <= gates,
            'Frozen admission contract gates changed')
    readiness = sources['readiness']
    require(readiness['closure_readiness_action_totals'] == {
        'CANDIDATE_FOR_FORMAL_REVIEW_ONLY': 5,
        'HOLD_SCREENING_EXCEPTION_REVIEW': 1,
        'BLOCK_MEDIUM_CONFIRMATION': 3,
        'DEFER_GOVERNING_FORCE_COVERAGE': 10,
    }, 'Case readiness action totals drift')
    require(sources['cohorts']['governance']['formal_case_certificates_issued'] == 0 and
            sources['cohorts']['governance']['dataset_admissions_authorized'] == 0,
            'Cohort review claims unexpected authorization')

    cases, cohorts = verify_case_population(root, campaign, sources['execution'], sources['cohorts'], policy)
    print('PASS: 19 sentinel evidence records and 11 frozen cohorts cross-validated', flush=True)
    ready = [c for c in cohorts if c['review_disposition'] == 'CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY']
    require([c['cohort_number'] for c in ready] == [5, 7] and
            [c['sentinel_ordinals'] for c in ready] == [[10], [13]],
            'Expected two clean M12 candidate cohorts changed')
    # A shared hash proves matching mesh bytes, not independent deck/material equivalence.
    require(ready[0]['source_mesh_hashes'] == ready[1]['source_mesh_hashes'] and
            len(ready[0]['source_mesh_hashes']) == 1,
            'Previously observed S10/S13 mesh reuse relation changed')

    out_dir = root / 'docs/phase3_rom_dataset_admission'
    out_json = out_dir / 'phase3_evidence_boundary_and_phase4_handoff_v1.json'
    out_md = out_dir / 'PHASE3_EVIDENCE_BOUNDARY_AND_PHASE4_HANDOFF_v1.md'
    payload = {
        'schema': 'threadrom.phase3_evidence_boundary_handoff.v1',
        'disposition': 'PHASE3_FEM_EXECUTION_AND_DA08_ASSESSMENT_COMPLETE_WITH_EXCEPTIONS',
        'overall_phase3_rom_admission_status': 'NOT_CLOSED_DA08_CERTIFICATION_AND_ADMISSION_UNSATISFIED',
        'intent': 'Close completed numerical work without falsely closing failed certification/admission gates',
        'input_authorities': {name: {'path': rel, 'sha256': pin}
                              for name, (rel, pin) in FROZEN.items()},
        'implementation_pins': {name: {'path': rel, 'sha256': pin}
                                for name, (rel, pin) in RUNNER_CHECKS.items()},
        'completed': {
            'fine_sentinel_execution_reconciled': 19,
            'fine_sentinel_numerical_diagnostics': 19,
            'frozen_cohorts_reviewed': 11,
            'additional_solver_executions_during_diagnostics': 0,
        },
        'sentinel_diagnostic_counts': EXPECTED_DIAGNOSTICS,
        'cohort_review_counts': EXPECTED_COHORTS,
        'cohort_decisions': [{
            'cohort_number': c['cohort_number'],
            'thread_designation': c['thread_designation'],
            'member_material_id': c['member_material_id'],
            'radial_regime': c['radial_regime'],
            'sentinel_ordinals': c['sentinel_ordinals'],
            'review_disposition': c['review_disposition'],
            'formal_certification_issued': False,
            'cohort_transfer_authorized': False,
            'dataset_admission_authorized': False,
        } for c in cohorts],
        'certification_candidate_sentinels': [10, 13],
        'qualification_findings': {
            'shared_S10_S13_medium_mesh_sha256': ready[0]['source_mesh_hashes'][0],
            'shared_mesh_bytes_do_not_prove_deck_or_material_lineage_equivalence': True,
            'S14_screening_rejection_is_not_waived': True,
            'S11_S12_S15_medium_mesh_rejections_preserved': True,
            'governing_18_19_19_5_kn_coverage_cannot_be_extrapolated': True,
            'cross_material_or_mesh_policy_cohort_transfer_forbidden': True,
        },
        'authority': {
            'formal_DA08_numerical_certificates_issued': 0,
            'cohort_transfers_authorized': 0,
            'dataset_rows_admitted_by_this_action': 0,
            'partitions_assigned_by_this_action': 0,
            'ROM_training_authorized_by_this_action': False,
            'overall_Phase3_formal_completion_issued': False,
            'source_artifacts_modified': False,
            'solver_invoked': False,
        },
        'phase4_handoff': {
            'architecture_design_and_synthetic_unit_tests': 'CAN_PROCEED_WITHOUT_ADMITTED_DATA',
            'training_and_validation_on_fem_rows': 'BLOCKED_UNTIL_SIGNED_DA08_AND_ALL_DA01_TO_DA12',
            'minimum_next_real_gate': 'Qualify S10/S13 source deck/mesh provenance, issue target-specific DA08 certificates under approved contract, then apply DA01-DA12 admission and population sufficiency checks',
        },
    }
    raw_json = (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('utf-8')
    digest = hashlib.sha256(raw_json).hexdigest()
    notes = [
        '# ThreadROM — Phase 3 bounded evidence closure and Phase 4 handoff',
        '',
        '**Completed:** 19/19 fine sentinel executions, 19/19 VV06-S1 diagnostics, 11/11 frozen cohort reviews.',
        '',
        '**Not completed:** Phase 3 DA08 formal numerical certification, cohort transfer, DA01–DA12 dataset admission, and governed ROM partitioning. Therefore full Phase 3 ROM-admission closure is **not** claimed.',
        '',
        '## Cohort decisions',
        '',
        '| Cohort | Thread | Member material | Sentinels | Frozen-evidence review |',
        '|---|---|---|---|---|',
    ]
    for c in cohorts:
        notes.append('| C%02d | %s | %s | %s | %s |' % (
            c['cohort_number'], c['thread_designation'], c['member_material_id'],
            ', '.join('S%02d' % n for n in c['sentinel_ordinals']), c['review_disposition']))
    notes += [
        '',
        '## Consequences for the v1 ROM',
        '',
        '- **C05/S10 and C07/S13:** candidates for formal target-specific certification, not certified samples.',
        '- **C06/C08:** medium-mesh rejection blocks corresponding transfer.',
        '- **C01–C04 and C09–C11:** incomplete governing-force evidence; transfer deferred, no extrapolation.',
        '- **S14:** non-governing 5 kN member-shortening reject is retained as an exception.',
        '- **S10/S13:** same medium-mesh bytes; confirm deck/material lineage before certification.',
        '- **ROM architecture:** may proceed; FEM-based training cannot proceed without admitted, partitioned rows.',
        '',
        '## Immutable evidence',
        '',
        'This document is paired with `phase3_evidence_boundary_and_phase4_handoff_v1.json`',
        'SHA256: `%s`.' % digest,
        'Both records are derived from pinned evidence. Neither is a numerical certificate or an approval.',
        '',
    ]
    raw_md = ('\n'.join(notes)).encode('utf-8')

    print('\n=== WRITE FINAL NON-AUTHORIZING HANDOFF ===', flush=True)
    json_sha, json_action = write_once(out_json, raw_json)
    require(json_sha == digest, 'Report checksum mismatch')
    # Sidecar remains write-once and is checked even on repeat executions.
    sidecar = out_json.with_suffix('.json.sha256')
    text_sha, text_action = write_once(sidecar, (f'{digest}  {out_json.name}\n').encode('ascii'))
    require(sidecar.read_text(encoding='ascii').strip() == f'{digest}  {out_json.name}',
            'Output sidecar mismatch')
    md_sha, md_action = write_once(out_md, raw_md)
    print('JSON:', out_json.relative_to(root), f'[{json_action}]')
    print('JSON SHA256:', json_sha)
    print('Markdown:', out_md.relative_to(root), f'[{md_action}]')
    print('Markdown SHA256:', md_sha)
    print('Formal numeric certificates issued: ZERO')
    print('Dataset admissions: ZERO')
    print('Solver executions: ZERO')
    print('PHASE 3 EXECUTION + DIAGNOSTIC ASSESSMENT: COMPLETE')
    print('PHASE 3 FORMAL ROM-ADMISSION CLOSURE: NOT YET SATISFIED')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=Path(r'D:\ThreadROM'))
    args = p.parse_args()
    main(args.root)
