"""Private offline analytical and exact cleared FEM history interface.

Novel ROM predictions require the original governed connected session. A pinned
snapshot is historical research evidence, not live clearance or qualification.
"""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.contract import (ThreadROMCase, FastenerSelection, MembersSelection,
    MemberLayerSelection, InterfacesSelection, LoadingSelection, AnalysisSelection)
from threadrom.case.serialization import canonical_case_payload, case_sha256
from threadrom.engineering.analytical_inputs import ThreadHandedness
from threadrom.engineering_assessment import analytical_assessment
from threadrom import engineering_response_history_v1_1 as H

SCHEMA='threadrom.e3.private_portable_evidence.v1'
LIMIT=4*1024*1024
KEYS=tuple(sorted(H.ResponseKey(r,q,s) for r in H.REGIONS for q in H.UNITS for s in H.STATISTICS))

def encode(obj):
    return (json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()

def decode(raw):
    return json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)

def shape(d,keys):
    H.require(type(d) is dict and set(d)==set(keys.split()),'Unexpected input fields')
    return d

def number(d,k):
    H.require(H.numeric(d[k]),'Invalid numeric input: '+k)

def strings(d,keys):
    H.require(all(type(d[k]) is str and bool(d[k].strip()) for k in keys.split()),'Invalid text field')

def parse_case(d):
    """Strict inverse of canonical engineering payload; no defaults or ignored fields."""
    shape(d,'schema_version fastener members interfaces loading analysis')
    H.require(type(d['schema_version']) is int and d['schema_version']==1,'Unsupported case schema')
    f=shape(d['fastener'],'bolt_standard thread_designation bolt_length_mm bolt_material_id bolt_property_class nut_standard nut_material_id nut_property_class handedness starts')
    strings(f,'bolt_standard thread_designation bolt_material_id bolt_property_class nut_standard nut_material_id nut_property_class handedness');number(f,'bolt_length_mm')
    H.require(type(f['starts']) is int,'Invalid thread starts')
    m=shape(d['members'],'layers')['layers'];H.require(type(m) is list and 0<len(m)<=64,'Invalid member layers')
    layers=[]
    for layer in m:
        shape(layer,'layer_id thickness_mm material_id outer_diameter_mm clearance_hole_diameter_mm');strings(layer,'layer_id material_id')
        for k in ('thickness_mm','outer_diameter_mm','clearance_hole_diameter_mm'):number(layer,k)
        layers.append(MemberLayerSelection(**layer))
    i=shape(d['interfaces'],'thread_friction_coefficient head_bearing_friction_coefficient nut_bearing_friction_coefficient member_interface_friction_coefficient')
    l=shape(d['loading'],'target_preload_n external_axial_load_n')
    for obj in (i,l):
        for k in obj:number(obj,k)
    a=shape(d['analysis'],'calculation_mode fidelity');strings(a,'calculation_mode fidelity')
    return ThreadROMCase(fastener=FastenerSelection(**(f|{'handedness':ThreadHandedness(f['handedness'])})),members=MembersSelection(tuple(layers)),interfaces=InterfacesSelection(**i),loading=LoadingSelection(**l),analysis=AnalysisSelection(CalculationMode(a['calculation_mode']),AnalysisFidelity(a['fidelity'])))

def safe(root,rel):
    H.require(type(rel) is str and rel and '\\' not in rel and ':' not in rel,'Invalid relative path')
    p=Path(rel);H.require(not p.is_absolute() and '..' not in p.parts,'Unsafe relative path')
    root=Path(root).absolute();path=root/p
    H.require(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (path,*path.parents)),'Linked path rejected')
    H.require(path.is_file() and path.resolve().is_relative_to(root.resolve()),'Missing or unsafe snapshot file')
    return path

def checked(root,rel,pin,limit=LIMIT):
    H.require(H.digest(pin),'External SHA256 pin required')
    with safe(root,rel).open('rb') as f:raw=f.read(limit+1)
    H.require(len(raw)<=limit and sha256(raw).hexdigest()==pin,'Snapshot file drift: '+rel)
    return raw

class PortableSession:
    def __init__(self,root,expected_manifest_sha256):
        root=Path(root).absolute();raw=checked(root,'manifest.json',expected_manifest_sha256)
        doc=shape(decode(raw),'schema catalog_sha256 model_sha256 atlas_sha256 policy_sha256 successor_sha256 domain_sha256 source_checkpoint cases files production_use_authorized formal_numerical_qualification training_authorized')
        H.require(doc['schema']==SCHEMA and all(doc[k] is False for k in ('production_use_authorized','formal_numerical_qualification','training_authorized')),'Snapshot authority drift')
        H.require(all(H.digest(doc[k]) for k in ('catalog_sha256','model_sha256','atlas_sha256','policy_sha256','successor_sha256','domain_sha256')),'Invalid provenance pin')
        H.require(type(doc['source_checkpoint']) is str and len(doc['source_checkpoint'])==40 and all(c in '0123456789abcdef' for c in doc['source_checkpoint']),'Invalid checkpoint')
        files=doc['files'];H.require(type(files) is dict and len(files)<=256,'Invalid snapshot files')
        for rel,pin in files.items():checked(root,rel,pin)
        rows=doc['cases'];H.require(type(rows) is list and 0<len(rows)<=100,'Invalid case population')
        histories={};cases={}
        for r in rows:
            shape(r,'case history_pin path');c=parse_case(r['case']);h=case_sha256(c)
            pin=H.HistoryPin(**r['history_pin']);path=f'histories/{pin.report_sha256}.json'
            H.require(h==pin.case_hash and h not in histories and r['path']==path and files.get(path)==pin.report_sha256,'History binding drift')
            v=H.load_nodal_history(safe(root,path),pin)
            H.require(v.keys==KEYS and len(v.checkpoints)==20 and abs(v.checkpoints[-1][2]-1)<=5e-6,'History contract drift')
            histories[h]=v;cases[h]=c
        H.require({p for p in files if p.startswith('histories/')}=={r['path'] for r in rows},'Unexpected history file')
        self._histories=MappingProxyType(histories);self._cases=MappingProxyType(cases)
        self.manifest_sha256=expected_manifest_sha256;self.catalog_sha256=doc['catalog_sha256']
    def cases(self):return tuple((h,canonical_case_payload(c)) for h,c in sorted(self._cases.items()))
    def query(self,case,*,keys=KEYS,trajectory=False,owner_authorizes_exact_evidence=False):
        H.require(isinstance(case,ThreadROMCase) and type(trajectory) is bool and type(owner_authorizes_exact_evidence) is bool,'Invalid query')
        keys=tuple(keys);H.require(bool(keys) and len(keys)==len(set(keys)) and all(type(k) is H.ResponseKey and k in KEYS for k in keys),'Invalid response keys')
        h=case_sha256(case);v=self._histories.get(h)
        status='EXACT_EVIDENCE_NOT_REQUESTED';rows=[];pin=None;grid=None
        if owner_authorizes_exact_evidence:
            if case.analysis.calculation_mode not in (CalculationMode.AUTO,CalculationMode.ROM) or case.analysis.fidelity is AnalysisFidelity.CERTIFICATION:
                status='EXACT_EVIDENCE_REQUEST_MODE_UNSUPPORTED'
            elif v is None:status='NO_EXACT_CLEARED_SNAPSHOT_MATCH'
            else:
                status='EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY';pin=asdict(v.pin)
                grid=list(v.checkpoints) if trajectory else None
                for k in keys:
                    s=v.query(k);rows.append({'key':asdict(k),'unit':s.unit,'method':s.method,'value':list(s.values) if trajectory else s.values[-1]})
        out={'schema':'threadrom.engineering.portable_assessment.v1','case_hash':h,'snapshot_sha256':self.manifest_sha256,'catalog_sha256':self.catalog_sha256,'analytical':analytical_assessment(case),'exact_fem':{'status':status,'source_pin':pin,'checkpoints':grid,'responses':rows,'raw_artifacts_reverified':False,'clearance_scope':'historical owner-cleared snapshot; no live authority check'},'research_rom':{'status':'CONNECTED_GOVERNED_SESSION_REQUIRED','prediction':None},'production_use_authorized':False,'formal_numerical_qualification':False,'solver_launch_authorized':False,'design_adequacy_established':False}
        json.dumps(out,allow_nan=False);return out

def main(root):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest-sha256',required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list-cases',action='store_true');mode.add_argument('--case-json',type=Path);mode.add_argument('--case-hash')
    p.add_argument('--owner-authorizes-exact-evidence',action='store_true');p.add_argument('--trajectory',action='store_true')
    p.add_argument('--response',action='append',help='REGION:quantity:statistic; default all 192')
    a=p.parse_args();s=PortableSession(root,a.manifest_sha256)
    if a.list_cases:
        H.require(a.owner_authorizes_exact_evidence,'Explicit owner authorization required to list cleared research cases')
        result={'cases':[{'case_hash':h,'case':c} for h,c in s.cases()]}
    else:
        if a.case_hash:
            H.require(a.owner_authorizes_exact_evidence and a.case_hash in dict(s.cases()),'Unknown or unauthorized historical case')
            c=parse_case(dict(s.cases())[a.case_hash])
        else:
            with a.case_json.open('rb') as f:raw=f.read(LIMIT+1)
            H.require(len(raw)<=LIMIT,'Case JSON too large');c=parse_case(decode(raw))
        keys=KEYS if not a.response else tuple(H.ResponseKey(*k.split(':')) for k in a.response)
        result=s.query(c,keys=keys,trajectory=a.trajectory,owner_authorizes_exact_evidence=a.owner_authorizes_exact_evidence)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
