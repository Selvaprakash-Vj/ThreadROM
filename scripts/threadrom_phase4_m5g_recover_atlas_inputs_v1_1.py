"""M5G v1.1: coordinate-basis reconciliation; reuse the existing Phase 3 input resolver on the pinned public atlas.
Input-only replay; no new DA11 queries, FEM response reads, training or admission.
The prior M5F v1.1 zero-denial inspection is not a training clearance.
"""
from __future__ import annotations
import argparse, hashlib, importlib, json, math, re, sys, tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from enum import Enum

PINS = {
 'docs/phase3_fem_atlas/atlas.json':'2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515',
 'docs/phase4/M5F_DA11_CLEARED_ATLAS_INPUT_READINESS_PROFILE_v1_1.json':'0915f396e801634b9fb9b0354ba9f211106c71fe608ca629902ebb1178856ce0',
 'src/threadrom/factory/rom_dataset_input_resolution.py':'988b076f408800336c43bb3009b40db8bd4a76709c84d299da401fc3c0597284',
 'src/threadrom/factory/rom_dataset_applicability.py':'7ae9aaafe2efa8ebcca4cd7ec3dafe19fef7f7e1224a82593f87334e8d401d82',
 'src/threadrom/factory/rom_dataset_holdout_protection.py':'7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2',
 'docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json':'8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6',
 'docs/phase3_rom_dataset_admission/member_shortening_v1.da10_applicability_closure.json':'0603722f6c3558808f55b19e2b29d695412c00f75565333a22c3491a9871c30d',
 'config/phase3_diversified_doe.toml':'6d0e45c109b1ba0a279ec0f06467ea91392760171b9a91bf0467d763896108d9',
 # Opaque byte-integrity check only; never parse this policy or query membership.
 'config/phase3_production_doe.toml':'43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1',
}
ATLAS = 'docs/phase3_fem_atlas/atlas.json'
DOMAIN = 'docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json'
OUT = 'docs/phase4/M5G_RECOVERED_PUBLIC_ATLAS_INPUT_SNAPSHOT_v1_1.json'
MISSING = 'NEW_CAMPAIGN_INPUT_ADAPTER_REQUIRED'
CATS = ('thread_designation','bolt_material_id','nut_material_id','head_member_material_id','nut_member_material_id')
NUMS = ('head_member_thickness_mm','nut_member_thickness_mm','member_outer_diameter_mm','member_clearance_hole_diameter_mm','thread_friction_coefficient','head_bearing_friction_coefficient','nut_bearing_friction_coefficient','member_interface_friction_coefficient','target_preload_n','external_axial_load_n')
FIELDS = CATS + NUMS
HEX = re.compile(r'[0-9a-f]{64}\Z')

def need(ok, msg):
    if not ok: raise RuntimeError('STOP: M5G '+msg)

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def safe(root, rel):
    p=(root/rel).resolve(strict=True)
    need(p.is_relative_to(root) and p.is_file(),'unsafe or missing source')
    return p

def pin(root, rel, expected):
    p=safe(root,rel); need(sha(p)==expected,'SHA drift: '+rel); return p

def load(root, rel):
    return json.loads(pin(root,rel,PINS[rel]).read_text('utf-8-sig'))

def validsha(value): return type(value) is str and HEX.fullmatch(value) is not None

def clean(values, coordinates=None):
    need(isinstance(values,Mapping),'invalid input mapping')
    out={}
    for key in FIELDS:
        v=values.get(key)
        if key in CATS:
            need(type(v) is str and bool(v) and v==v.strip(),'invalid categorical field '+key)
        else:
            need(type(v) in (int,float) and math.isfinite(v),'invalid numeric field '+key)
        out[key]=v
    prev=values.get('normalized_coordinates')
    if coordinates is not None and prev is not None:
        need(tuple(prev)==tuple(coordinates),'normalized coordinate mismatch')
    coords=coordinates if coordinates is not None else prev
    if coords is not None:
        need(type(coords) in (tuple,list) and len(coords)==3 and all(type(v) in (int,float) and math.isfinite(v) for v in coords),'invalid normalized coordinates')
        out['normalized_coordinates']=list(coords)
    return out

def evaluate_coordinate_bases(values, origin, domain, evaluate):
    # Campaign coordinates describe the design generator, not necessarily DA10's
    # normalized physical space. Preserve them in source evidence. DA10 explicitly
    # supports deriving coordinates from physical values when absent.
    raw=dict(values)
    derived=dict(values)
    if origin=='recovered':
        derived.pop('normalized_coordinates',None)
    first=evaluate(engineering_inputs=raw,supported_domain=domain)
    second=evaluate(engineering_inputs=derived,supported_domain=domain)
    a,b=first.decision.value,second.decision.value
    need(a in ('PASS','REJECTED','DEFERRED') and b in ('PASS','REJECTED','DEFERRED'),'unsupported applicability decision')
    return derived,a,b

def reconciliation(records,counts,closure):
    p=closure['population']
    need(closure.get('record_status')=='FINAL' and closure.get('disposition')=='CLOSED','closure status drift')
    need(p['fem_atlas_cases_evaluated']==43 and p['da04_native_inputs']==22 and p['da04_resolver_completed_inputs']==21 and p['da10_pass']==35 and p['da10_rejected']==8 and p['da10_deferred']==0,'frozen population drift')
    raw=Counter();transitions=Counter(); basis=Counter()
    for r in records:
        origin=r['input_origin']; a=r['da10_v1_replay']; b=r['da10_replay']
        raw[origin+'_'+a]+=1
        transitions[origin+'_'+a+'_TO_'+b]+=1
        basis['native' if 'normalized_coordinates' in r['engineering_inputs'] else 'derived_requested']+=1
    print('Original coordinate replay:',dict(sorted(raw.items())))
    print('Physical-coordinate replay:',counts)
    print('Transitions:',dict(sorted(transitions.items())))
    print('Coordinate basis:',dict(sorted(basis.items())))
    expected={'existing_PASS':20,'existing_REJECTED':2,'recovered_PASS':15,'recovered_REJECTED':6}
    expected_raw={'existing_PASS':20,'existing_REJECTED':2,'recovered_PASS':5,'recovered_REJECTED':16}
    expected_transitions={'existing_PASS_TO_PASS':20,'existing_REJECTED_TO_REJECTED':2,'recovered_PASS_TO_PASS':5,'recovered_REJECTED_TO_PASS':10,'recovered_REJECTED_TO_REJECTED':6}
    need(len(records)==43 and dict(raw)==expected_raw and counts==expected and dict(transitions)==expected_transitions,'coordinate hypothesis not reconciled; no snapshot written')
    need(basis['native']==p['native_normalized_coordinates'] and basis['derived_requested']==p['derived_normalized_coordinates'],'historical coordinate basis counts differ; no snapshot written')
    return dict(raw),dict(transitions),dict(basis)

def build(root, rows, domain, resolve, evaluate, verify_source):
    need(type(rows) is list and bool(rows),'invalid atlas rows')
    need(set(domain['required_engineering_fields'])==set(FIELDS)|{'normalized_coordinates'},'frozen field contract mismatch')
    seen_hash=set(); seen_id=set(); output=[]; counts=Counter()
    for row in rows:
        cid,h,run=row['case_id'],row['case_hash'],row['case_run_id']
        need(type(cid) is str and bool(cid) and validsha(h) and type(run) is str and bool(run),'invalid public case identity')
        need(h not in seen_hash and cid not in seen_id,'duplicate case identity')
        seen_hash.add(h); seen_id.add(cid)
        inputs=row['engineering_inputs']
        need(type(inputs) is dict,'missing engineering input object')
        if inputs.get('configuration_status')==MISSING:
            need(all(inputs.get(k) is None for k in FIELDS),'contradictory adapter-required record')
            r=resolve(repo_root=root,case_id=cid,expected_case_hash=h)
            need(r.case_id==cid and r.case_hash==h,'resolved case identity drift')
            need(validsha(r.source_sha256) and r.policy_sha256==PINS['config/phase3_diversified_doe.toml'],'resolved source or policy digest invalid')
            verify_source(r.source_relative_path,r.source_sha256)
            vals=clean(r.engineering_inputs,r.normalized_coordinates)
            src={'kind':r.source_kind,'path':r.source_relative_path,'sha256':r.source_sha256,'policy_sha256':r.policy_sha256}
            origin='recovered'
        else:
            vals=clean(inputs)
            src={'kind':'PINNED_ATLAS_INPUTS','path':ATLAS,'sha256':PINS[ATLAS]}
            origin='existing'
        evaluated,original,verdict=evaluate_coordinate_bases(vals,origin,domain,evaluate)
        counts[origin+'_'+verdict]+=1
        output.append({'case_id':cid,'case_hash':h,'case_run_id':run,'engineering_inputs':evaluated,'original_source_normalized_coordinates':vals.get('normalized_coordinates'),'input_origin':origin,'input_source':src,'da10_v1_replay':original,'da10_replay':verdict})
    return sorted(output,key=lambda row:row['case_hash']),dict(sorted(counts.items()))

def canonical(obj): return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False,ensure_ascii=True)+'\n').encode()

def write_once(path, raw):
    digest=hashlib.sha256(raw).hexdigest(); side=Path(str(path)+'.sha256')
    if path.exists() or side.exists():
        need(path.is_file() and side.is_file() and path.read_bytes()==raw and side.read_text('ascii').strip()==digest,'existing record conflict or partial write')
    else:
        with path.open('xb') as f:f.write(raw)
        with side.open('x',encoding='ascii',newline='\n') as f:f.write(digest+'\n')
    return digest

def import_pinned(root,name,rel):
    path=pin(root,rel,PINS[rel])
    mod=importlib.import_module(name)
    need(Path(mod.__file__).resolve()==path,'import origin mismatch: '+name)
    return mod

def live(root):
    root=root.resolve(strict=True)
    for rel,h in PINS.items():pin(root,rel,h)
    print('PASS: atlas, M5F v1.1, historical resolver, DA10 closure and policy byte-integrity pins')
    print('No DA11 oracle invocation or policy membership parsing in M5G')
    sys.path.insert(0,str(root/'src'))
    res=import_pinned(root,'threadrom.factory.rom_dataset_input_resolution','src/threadrom/factory/rom_dataset_input_resolution.py')
    app=import_pinned(root,'threadrom.factory.rom_dataset_applicability','src/threadrom/factory/rom_dataset_applicability.py')
    atlas=load(root,ATLAS); domain=load(root,DOMAIN)
    need(domain.get('normalized_coordinate_semantics',{}).get('derivation_policy','').startswith('If normalized_coordinates are absent, derive them deterministically'),'frozen coordinate derivation policy not recognized')
    need(type(atlas['cases']) is list and len(atlas['cases'])==43,'frozen atlas population drift')
    try:
        records,counts=build(root,atlas['cases'],domain,res.resolve_rom_engineering_inputs,app.evaluate_rom_case_applicability,lambda rel,h:pin(root,rel,h))
    except Exception as exc:
        # Do not expose case identity or source values in diagnostics.
        print('STOP: source reconstruction/replay failed; exception type:',type(exc).__name__)
        if type(exc) is RuntimeError and str(exc).startswith('STOP: M5G '): print(str(exc))
        return 1
    closure=load(root,'docs/phase3_rom_dataset_admission/member_shortening_v1.da10_applicability_closure.json')
    raw,transitions,basis=reconciliation(records,counts,closure)
    report={'schema':'threadrom.phase4.m5g.public_atlas_input_snapshot.v1_1','status':'QUARANTINED_INPUTS_ONLY_NOT_ADMITTED','source_pins':PINS,'counts':counts,'original_replay_counts':raw,'coordinate_transition_counts':transitions,'coordinate_basis_counts':basis,'rows':records,'governance':{'training_authorized':False,'dataset_admitted':False,'partitions_assigned':False,'new_da11_queries':0,'target_labels_loaded':False,'model_deployable':False},'scope':'Public accepted atlas design inputs; M5F prior inspection replay basis only; no training eligibility or blind assignment implied. Aggregate DA10 reconciliation only; historical case-level equivalence and independent physical rejection reasons not established by this report. Recovered campaign coordinates preserved separately; DA10 derives physical coordinates itself.'}
    print('PASS: 21/21 missing configurations recovered; 43/43 input records; aggregate 35 DA10 PASS / 8 REJECTED reproduced')
    print('NOTE: aggregate reconciliation is not historical case-level equivalence or admission.')
    digest=write_once(root/OUT,canonical(report))
    print('SNAPSHOT:',OUT);print('SHA256:',digest)
    print('NO FEM TARGETS / NO SOLVER / NO CERTIFICATE / NO ADMISSION / NO TRAINING')
    return 0

def self_test():
    class D(Enum): PASS='PASS'; REJECTED='REJECTED'
    values={k:'fixture' for k in CATS}|{k:1.0 for k in NUMS}
    domain={'required_engineering_fields':list(FIELDS)+['normalized_coordinates']}
    row={'case_id':'A','case_hash':'a'*64,'case_run_id':'RUN-A','engineering_inputs':values}
    missing={'case_id':'B','case_hash':'b'*64,'case_run_id':'RUN-B','engineering_inputs':{k:None for k in FIELDS}|{'configuration_status':MISSING}}
    calls=[]
    def resolver(**kw):
        calls.append(kw);return SimpleNamespace(case_id=kw['case_id'],case_hash=kw['expected_case_hash'],engineering_inputs=values,normalized_coordinates=(0.,0.,0.),source_sha256='c'*64,policy_sha256=PINS['config/phase3_diversified_doe.toml'],source_kind='FIXTURE',source_relative_path='fixture.json')
    def evaluation(**kw):return SimpleNamespace(decision=D.PASS)
    checks=[]
    def verify(rel,h):checks.append((rel,h))
    root=Path('/fixture')
    output,counts=build(root,[row,missing],domain,resolver,evaluation,verify)
    need(counts=={'existing_PASS':1,'recovered_PASS':1} and len(calls)==len(checks)==1,'fixture recovery failed')
    need(output[1]['original_source_normalized_coordinates']==[0.,0.,0.] and 'normalized_coordinates' not in output[1]['engineering_inputs'],'coordinate provenance/derivation separation lost')
    native=values|{'normalized_coordinates':[0.,0.,0.]}
    def coordinate_sensitive(**kw):return SimpleNamespace(decision=D.REJECTED if 'normalized_coordinates' in kw['engineering_inputs'] else D.PASS)
    v,a,b=evaluate_coordinate_bases(native,'recovered',domain,coordinate_sensitive)
    need((a,b)==('REJECTED','PASS') and 'normalized_coordinates' not in v and 'normalized_coordinates' in native,'coordinate regression failed')
    v,a,b=evaluate_coordinate_bases(native,'existing',domain,coordinate_sensitive)
    need((a,b)==('REJECTED','REJECTED') and v==native,'native coordinates changed')
    def rejects(fn):
        try:fn()
        except RuntimeError:return
        raise AssertionError('unsafe fixture accepted')
    rejects(lambda:build(root,[row,row],domain,resolver,evaluation,verify))
    rejects(lambda:clean(values|{'target_preload_n':float('nan')}))
    rejects(lambda:clean(values|{'target_preload_n':True}))
    rejects(lambda:clean(values|{'normalized_coordinates':[1,1,1]},[0,0,0]))
    rejects(lambda:build(root,[missing],domain,lambda **kw:SimpleNamespace(case_id='wrong',case_hash='b'*64),evaluation,verify))
    rejects(lambda:build(root,[missing|{'engineering_inputs':values|{'configuration_status':MISSING}}],domain,resolver,evaluation,verify))
    fixture_records=[]
    for origin,a,b,n in [('existing','PASS','PASS',20),('existing','REJECTED','REJECTED',2),('recovered','PASS','PASS',5),('recovered','REJECTED','PASS',10),('recovered','REJECTED','REJECTED',6)]:
        fixture_records.extend({'input_origin':origin,'da10_v1_replay':a,'da10_replay':b,'engineering_inputs':{'normalized_coordinates':[0.,0.,0.]} if origin=='existing' and a=='PASS' else {}} for _ in range(n))
    closure={'record_status':'FINAL','disposition':'CLOSED','population':{'fem_atlas_cases_evaluated':43,'da04_native_inputs':22,'da04_resolver_completed_inputs':21,'da10_pass':35,'da10_rejected':8,'da10_deferred':0,'native_normalized_coordinates':20,'derived_normalized_coordinates':23}}
    c={'existing_PASS':20,'existing_REJECTED':2,'recovered_PASS':15,'recovered_REJECTED':6}
    reconciliation(fixture_records,c,closure)
    rejects(lambda:reconciliation(fixture_records,c|{'recovered_PASS':14},closure))
    print('PASS: synthetic population reconciliation and mismatched-count rejection')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'sample.json'; raw=canonical(output); need(write_once(p,raw)==write_once(p,raw),'idempotence failed');rejects(lambda:write_once(p,b'other'))
    print('PASS: fixture recovery, exact identity, source hash binding, coordinate-basis separation, six negative checks, write-once/idempotence')
    print('No live repository, FEM, policy or oracle used in self-test')

def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True);g.add_argument('--root',type=Path);g.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test:self_test();return 0
    try:return live(a.root)
    except (RuntimeError,ValueError,OSError,KeyError,ImportError) as e:
        print('STOP:',str(e) if str(e).startswith('STOP: M5G ') else type(e).__name__);return 1
if __name__=='__main__':raise SystemExit(main())
