"""Read-only full-case engineering request CLI. No solver or formal ROM release."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.contract import (ThreadROMCase, FastenerSelection, MemberLayerSelection, MembersSelection,
                                     InterfacesSelection, LoadingSelection, AnalysisSelection)
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import canonical_case_payload
from threadrom.engineering.analytical_inputs import ThreadHandedness
from threadrom.engineering_gateway import _file,_sha,_require
from threadrom.engineering_request import route_engineering_request
from threadrom.engineering_preparation import MeshRecipe
from threadrom.engineering_observations import _object,_constant
from threadrom.meshing.complete_joint_mesh_definition import load_complete_joint_mesh_definition
from threadrom.meshing.complete_joint_surface_classification import load_complete_joint_surface_definition
from threadrom.meshing.surface_classification import load_surface_classification_definition
from threadrom.meshing.nut_surface_classification import load_nut_surface_classification_definition
from threadrom.meshing.mesh_levels import load_mesh_level_policy
from threadrom_e1_preparation_preview_v1_1 import historical_nut_recipe_reference,load_pinned_recipe


def read_case(path):
    _require(path.is_file() and path.stat().st_size<=100000,'Invalid case input file')
    x=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=_object,parse_constant=_constant)
    def no_bools(v):
        if isinstance(v,dict): return all(no_bools(x) for x in v.values())
        if isinstance(v,list): return all(no_bools(x) for x in v)
        return type(v) is not bool
    _require(isinstance(x,dict) and no_bools(x),'Invalid case values')
    f=dict(x['fastener']); f['handedness']=ThreadHandedness(f['handedness'])
    _require(type(x['schema_version']) is int and type(f['starts']) is int,'Invalid integer fields')
    a=x['analysis']
    case=ThreadROMCase(fastener=FastenerSelection(**f),members=MembersSelection(tuple(MemberLayerSelection(**l) for l in x['members']['layers'])),
        interfaces=InterfacesSelection(**x['interfaces']),loading=LoadingSelection(**x['loading']),schema_version=x['schema_version'],
        analysis=AnalysisSelection(CalculationMode(a['calculation_mode']),AnalysisFidelity(a['fidelity'])))
    _require(canonical_case_payload(case)==x,'Case input is not the complete canonical schema')
    return case


def historical_recipe(root,wave):
    # Existing verified recipe selector. Other current configuration files are
    # observed local inputs, NOT independent preparation or execution authority.
    pins={}
    def load(relative,loader,expected=None):
        result,pin=load_pinned_recipe(root,relative,loader,expected); pins[relative]=pin; return result
    closure=load('docs/phase3_geometry_mesh_atlas/slice1_closure.json',lambda p:json.loads(p.read_text(encoding='utf-8-sig')))
    nut_path,nut_pin=historical_nut_recipe_reference(wave,closure['source_evidence'][wave])
    mesh=load('config/complete_joint_mesh.toml',load_complete_joint_mesh_definition)
    recipe=MeshRecipe(mesh,load('config/complete_joint_surface_classification.toml',load_complete_joint_surface_definition),
        load('config/surface_classification.toml',load_surface_classification_definition),
        load('config/nut_surface_classification.toml',load_nut_surface_classification_definition),
        load('config/'+mesh.bolt_mesh_level_policy,load_mesh_level_policy),load(nut_path,load_mesh_level_policy,nut_pin))
    return recipe,pins


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True,type=Path)
    mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--case-json',type=Path);mode.add_argument('--reference-case',action='store_true')
    for key in ('expected-atlas-sha256','expected-policy-sha256'):p.add_argument('--'+key,required=True)
    p.add_argument('--expected-successor-sha256',required=True)
    p.add_argument('--historical-recipe-wave');p.add_argument('--expected-mesh-atlas-sha256')
    p.add_argument('--owner-authorizes-read-only-query',required=True,action='store_true')
    p.add_argument('--owner-authorizes-research-query',action='store_true')
    args=p.parse_args();root=args.root.resolve(strict=True)
    _require(Path(__file__).resolve().parent==root/'scripts','CLI origin mismatch')
    case=phase2_certification_case() if args.reference_case else read_case(args.case_json)
    recipe,pins=None,{}
    if args.historical_recipe_wave:
        _require(args.expected_mesh_atlas_sha256 is not None,'Explicit mesh atlas pin required')
        recipe,pins=historical_recipe(root,args.historical_recipe_wave)
    r=route_engineering_request(repo_root=root,case=case,expected_atlas_sha256=args.expected_atlas_sha256,
        expected_policy_sha256=args.expected_policy_sha256,expected_successor_sha256=args.expected_successor_sha256,
        recipe=recipe,expected_mesh_atlas_sha256=args.expected_mesh_atlas_sha256,
        owner_authorizes_research_query=args.owner_authorizes_research_query)
    for rel,sha in pins.items():_require(_sha(_file(root,rel))==sha,'Recipe authority changed')
    # Aggregate receipt. Do not print acceptance paths, anchor rows, or private observations.
    out={k:v for k,v in asdict(r).items() if k not in ('gateway','warm_start')}
    out['gateway_route']=r.gateway.route if r.gateway else None
    out['resolution_hash']=r.gateway.resolution_hash if r.gateway else None
    w=r.warm_start
    out['preparation']=None if w is None else {'disposition':w.preparation.disposition,'warm_start_status':w.status,
        'delta_temperature_c':w.selected_delta_temperature_c,'geometry_bytes_verified':w.preparation.geometry is not None,
        'mesh_bytes_verified':w.preparation.mesh is not None,'mesh_quality_verified':w.preparation.mesh_quality_verified,
        'recipe_source_pins':pins,'mesh_atlas_sha256':w.preparation.mesh_atlas_sha256}
    print(json.dumps(out,sort_keys=True,allow_nan=False))
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('STOP:',type(exc).__name__,file=sys.stderr)
        tb=exc.__traceback__;root=Path(__file__).resolve().parent.parent
        while tb:
            path=Path(tb.tb_frame.f_code.co_filename).resolve()
            if path.is_relative_to(root):print(f'  {path.relative_to(root).as_posix()}:{tb.tb_lineno}',file=sys.stderr)
            tb=tb.tb_next
        sys.exit(1)
