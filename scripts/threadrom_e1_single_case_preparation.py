"""Build an isolated single-case CAL_01 candidate. No solver invocation."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.engineering_gateway import _require
from threadrom.engineering_observations import _object,_constant
from threadrom.engineering_single_case import prepare_single_case
from threadrom_e1_engineering_request import read_case


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--case-json',type=Path);group.add_argument('--reference-case',action='store_true')
    for key in ('expected-case-hash','expected-atlas-sha256','expected-policy-sha256','expected-successor-sha256','expected-mesh-atlas-sha256','nut-mesh-policy-path'):
        p.add_argument('--'+key,required=True)
    p.add_argument('--recipe-pins-json',required=True,type=Path)
    p.add_argument('--output-directory',required=True,type=Path)
    p.add_argument('--owner-authorizes-preparation-write',action='store_true',required=True)
    p.add_argument('--owner-authorizes-missing-asset-generation',action='store_true')
    a=p.parse_args();root=a.root.resolve(strict=True)
    _require(Path(__file__).resolve().parent==root/'scripts','CLI origin mismatch')
    _require(a.recipe_pins_json.stat().st_size<=100000,'Invalid pin file size')
    pins=json.loads(a.recipe_pins_json.read_text(encoding='utf-8-sig'),object_pairs_hook=_object,parse_constant=_constant)
    r=prepare_single_case(repo_root=root,case=phase2_certification_case() if a.reference_case else read_case(a.case_json),
        expected_case_hash=a.expected_case_hash,expected_atlas_sha256=a.expected_atlas_sha256,
        expected_policy_sha256=a.expected_policy_sha256,expected_successor_sha256=a.expected_successor_sha256,
        expected_mesh_atlas_sha256=a.expected_mesh_atlas_sha256,recipe_source_pins=pins,nut_mesh_policy_path=a.nut_mesh_policy_path,
        output_directory=a.output_directory,owner_authorizes_preparation_write=a.owner_authorizes_preparation_write,
        owner_authorizes_missing_asset_generation=a.owner_authorizes_missing_asset_generation)
    print('RECEIPT_JSON: '+json.dumps(r,sort_keys=True,allow_nan=False))
    print('CANDIDATE DECK ONLY / NO SOLVER / NO TRAINING')
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr)
        sys.exit(1)
