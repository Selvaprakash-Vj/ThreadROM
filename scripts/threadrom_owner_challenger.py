"""Run the reusable private challenger on the verified R01 case. No solver."""
import argparse
from dataclasses import replace
from pathlib import Path
import json
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import case_sha256
from threadrom.engineering_research_challenger import OwnerCaseRef, run_owner_challenger


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path);p.add_argument('--registry-directory',required=True,type=Path)
    flags=('owner-authorizes-physics-only-exploratory-fit','owner-accepts-unqualified-numerics-and-incomplete-equivalence','owner-authorizes-private-write','owner-confirms-exclusive-window')
    for flag in flags:p.add_argument('--'+flag,required=True,action='store_true')
    a=p.parse_args();case=phase2_certification_case();case=replace(case,loading=replace(case.loading,target_preload_n=18000.))
    if case_sha256(case)!='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c':raise RuntimeError('R01 case drift')
    r=run_owner_challenger(root=a.root,registry_directory=a.registry_directory,
        cases=(OwnerCaseRef(case,'TRM-OWNER-R01','W01','c94869f73184b685bddffde5dee901049dbcbdcfb8f3ad7dc2f57c784611cb45'),),
        expected_catalog_sha256='8e773517c2ce0bf0f13e2872d1160f894f82afceb65bc6f6ceeab2b25e09de56',
        expected_successor_sha256='f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b',
        **{flag.replace('-','_'):getattr(a,flag.replace('-','_')) for flag in flags})
    print('RECEIPT_JSON: '+json.dumps(r,sort_keys=True,allow_nan=False))
    print('PRIVATE EXPLORATORY FIT ONLY / NO FORMAL ADMISSION / NO PROMOTION / NO SOLVER')

if __name__=='__main__':main()
