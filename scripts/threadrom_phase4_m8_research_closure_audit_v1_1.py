"""M8: freeze a verified research checkpoint and explicit outstanding release gates.
No solver, refit, new evidence admission, blind access, deployment or promotion.
Private local archive is selected evidence only; not a full FEM recovery backup.
"""
from pathlib import Path, PureWindowsPath
import argparse, hashlib, importlib.util, io, json, math, sys, tempfile, zipfile

M7_NAME='threadrom_phase4_m7_model_lifecycle_v1.py'
M7_SHA='b275f824a4aa6e29174bf343238ed762adc7fc48bf676c352a64b81c172c9d0b'
M7_REL='docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json'
M7_HASH='90997e2cdf95e78e53f94c535b89135c48a5e722e0ed38f0cad1c7f5708fdff0'
CANDIDATE='0a025af68e84a97e0ed5a9786be21d550b69595cbe1bd196ad343f7d28f781ef'
OUT='docs/phase4/M8_RESEARCH_CLOSURE_AUDIT_v1.json'
DOC='docs/phase4/PHASE4_RESEARCH_CHECKPOINT_2026-11-30.md'
STATUS='RESEARCH_CHECKPOINT_VERIFIED_FORMAL_RELEASE_OPEN'
OPEN={
 'DA08':'Independent numerical method approval and case/cohort certification outstanding; C04 exploratory 9/9 support is not certification; fine witness equilibrium remains unproven.',
 'FORMAL_ADMISSION':'No formal DA01-DA12 release; original minimum 24 training and 6 protected blind rows remains unchanged.',
 'BLIND_EVALUATION':'Protected blind evaluation and calibrated error/uncertainty criteria not established.',
 'EXPANSION':'M6 routes requests only; full governed case resolution, FEM execution, qualified new-data ingestion and retraining integration are not complete.',
 'PROVENANCE':'One applicable historical case D-INT-010 lacks a uniquely pinned preparation reference; 14 other observations are calibration-only.',
 'ARCHIVE':'Selected archive is not a full FEM backup. Raw solver outputs, protected policy, and historical M4/M5F executable inventory are outside this archive.',
 'PROMOTION':'M7 candidate not promoted; M5L active research model remains unchanged; no production use.'}
# Exact historical record pins from verified Windows runs. No sealed policy or raw outputs copied.
HISTORY={
 'docs/phase3_rom_dataset_admission/member_shortening_v1.da08_execution_reconciliation.json':'ed053c74', # prefix not sufficient; deliberately excluded from exact archive below
 'docs/phase4/M4Z_C04_THREE_SENTINEL_EXPLORATORY_NUMERICAL_CLOSURE_v1.json':'4988f4e2de147572ff6f1c2e9150a6225cd17d4c76b2f538f8695e0b7e5731d8',
 'docs/phase4/M4AA_C04_DA08_V2_INDEPENDENT_METHOD_REVIEW_PACKET_v1.json':'1bb66b25b8f6ef3342f21aa25b7c610ee720fa49e34e651ed420aee7821c3d6b',
 'docs/phase4/M5F_DA11_CLEARED_ATLAS_INPUT_READINESS_PROFILE_v1_1.json':'0915f396e801634b9fb9b0354ba9f211106c71fe608ca629902ebb1178856ce0',
 'docs/phase4/M5H_CACHED_FEM_TARGET_OBSERVATIONS_v1.json':'1f0e9ea28f3f27c3d101a09cbdbd80c3869470c1852947e758397bba56febe36',
 'docs/phase4/M5I_REAL_FEM_TARGET_OBSERVATIONS_v1.json':'6eb1ca1e8b45bc1b54ad3cd0cdcae697ee1bb0fa89049769cd412670d41df596',
 'docs/phase4/M5J_MANIFEST_BOUND_TARGET_OBSERVATIONS_v1.json':'facbbd3faa65396582178c2f140921545b4dfcfa204840f747676555563ba09e'}
HISTORY={k:v for k,v in HISTORY.items() if len(v)==64}
SOURCES={
 'scripts/threadrom_phase4_m5g_recover_atlas_inputs_v1_1.py':'efd29244896dcceeaf347f7d52d2058b1328ce82245019de21b9c9f5a85bb1fe',
 'scripts/threadrom_phase4_m5h_cached_target_binding_v1_1.py':'0370c9b05b877a451539e2fbcd10875352a5e5478d5fdd7526ac91cde6c4bc91',
 'scripts/threadrom_phase4_m5i_legacy_target_recovery_v1.py':'93c94eba21b15c39219a78da35b7659a62941259c0b9219dd1074f07d41a4ce7',
 'scripts/threadrom_phase4_m5j_manifest_target_recovery_v1.py':'0f191d04243e8570b507144cf015a9c53025d14a6b0afe41a39e8b25b1ac7451',
 'scripts/threadrom_phase4_m5k_final_target_recovery_v1.py':'afa7f9e1bc549845c0d633ca06b55305a80caf3dc55c358f86ce0816c4b0f510',
 'scripts/threadrom_phase4_m5l_exploratory_rom_v1.py':'c5c7cc07f486151d4caebe4ea57175f701b33fb88c9908a0dac55378b012876b',
 'scripts/threadrom_phase4_m5m_bounded_research_inference_v1.py':'0174cfcdd68c06bc5da45b1b6e32042b336e2d3683304f68443f6f2133a82ed8',
 'scripts/threadrom_phase4_m5n_local_support_research_v1.py':'48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009',
 'scripts/threadrom_phase4_m5o_research_query_interface_v1.py':'e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79',
 'scripts/threadrom_phase4_m6_expansion_planner_v1.py':'5d78d3a7ce32a7a31bc5f16832dc9e3bc3d240bc63146d78e71e80f2ced38d23',
 'scripts/'+M7_NAME:M7_SHA,
 'src/threadrom/rom_v1/independent_release_ingress_v1.py':'86c249ec553cf0d616667271e8b31ca60d6e21ff56b9218b328c259b91e10448',
 'src/threadrom/rom_v1/member_shortening_training_gate.py':'b4e32a6633c078d595471a63b978473bcc69d10f06bb9def1df53b786583228f',
 'docs/phase4/README.md':'6e701a505e873b1ab256744cc15b10b45081523e9041ee0cf887383fc62b8163',
 'docs/THREADROM_CURRENT_STATUS.md':'48a0025e0bdb380ffa4f9e00c0a2ffc2412e6dc37748ddee21356009ea9df172'}

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(root,rel,h):
    need(len(h)==64,'EXACT_SHA_REQUIRED')
    # Resolve both sides: Windows temp paths may use short names or junctions.
    need(type(rel) is str and bool(rel) and not Path(rel).is_absolute() and not PureWindowsPath(rel).drive and not PureWindowsPath(rel).root and '..' not in PureWindowsPath(rel).parts,'INVALID_RELATIVE_SOURCE_PATH')
    root=Path(root).resolve(strict=True)
    p=(root/rel).resolve(strict=True);need(p.is_relative_to(root) and p.is_file(),'INVALID_SOURCE_PATH: '+rel)
    b=p.read_bytes();need(sha(b)==h,'SOURCE_DRIFT: '+rel);return b

def immutable(p,b):
    if p.exists():need(p.is_file() and p.read_bytes()==b,'IMMUTABLE_OUTPUT_DRIFT: '+str(p))
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(b)

def zip_bytes(entries):
    # Deterministic stored archive, no timestamp dependency or path traversal.
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for k,b in sorted(entries.items()):
            p=Path(k);need(not p.is_absolute() and '..' not in p.parts and '\\' not in k,'UNSAFE_ARCHIVE_PATH')
            zi=zipfile.ZipInfo(k,date_time=(2026,11,30,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(zi,b)
    raw=stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist())==len(entries) and set(z.namelist())==set(entries) and z.testzip() is None,'ARCHIVE_STRUCTURE_DRIFT')
        need(all(z.read(k)==b for k,b in entries.items()),'ARCHIVE_BYTE_DRIFT')
    return raw

def verify_record(m,base,expected_candidate=CANDIDATE):
    need(m['schema']=='threadrom.phase4.m7.research_model_lifecycle.v1' and m['status']=='RESEARCH_CHALLENGER_EVALUATED_NOT_PROMOTED','M7_STATUS_DRIFT')
    need(m['governance']==dict.fromkeys(('solver_launch_authorized','formal_admission_authorized','protected_validation_access_authorized','production_use_authorized','promotion_authorized','active_pointer_changed'),False),'GOVERNANCE_DRIFT')
    need(m['active_research_version']=='research-member-shortening-m5l-v1' and m['active_research_manifest_sha256']==base,'ACTIVE_MODEL_DRIFT')
    need(m['dataset_sha256']==sha(canon(m['dataset']))==m['candidate']['dataset_sha256'],'DATASET_IDENTITY_DRIFT')
    need(m['candidate_id']==sha(canon(m['candidate']))==expected_candidate and m['candidate']['parent_manifest_sha256']==base,'CANDIDATE_IDENTITY_DRIFT')
    need(m['candidate']['alpha']==m['candidate']['model']['alpha']==0.1 and m['dataset']['rows']==20 and m['dataset']['geometry_groups']==16,'CANDIDATE_SCOPE_DRIFT')
    need(m['growth']['new_observations_admitted']==0 and m['benchmark']['independent'] is False and m['benchmark']['primary_ratio']==1.2,'REVIEW_SCOPE_DRIFT')
    p=m['benchmark']['comparisons']['1.2']
    need(p['evaluation_rows']==20 and p['baseline_covered']==p['candidate_covered']==p['common_covered']==16 and p['common_geometry_groups']==14 and p['lost_baseline_coverage']==0 and p['promotion_authorized'] is False and p['review_disposition']=='NO_OBSERVED_REGRESSION_ON_REUSED_BENCHMARK' and p['review_reasons']==[],'PAIRED_REVIEW_DRIFT')
    for key in ('mae_mm','rmse_mm','group_balanced_mae_mm','max_absolute_relative_error_percent','median_absolute_relative_error_percent'):
        a,b=p['baseline_common_metrics'][key],p['candidate_common_metrics'][key]
        need(type(a) in (float,int) and type(b) in (float,int) and math.isfinite(a) and math.isfinite(b) and 0<=b<=a,'METRIC_DRIFT')
    return {k:p[k] for k in ('evaluation_rows','common_covered','common_geometry_groups','baseline_common_metrics','candidate_common_metrics','lost_baseline_coverage','review_disposition')}

def documentation(report):
    p=report['paired_research_metrics'];a=p['baseline_common_metrics'];b=p['candidate_common_metrics']
    lines=['# Phase 4 — Research checkpoint and remaining qualification','', '**30 November 2026 | Research checkpoint only — formal release remains OPEN.**','', '[Previous M5O overview](README.md) · [Phase 3 status](../phase3_rom_dataset_admission/PHASE3_STATUS_UPDATE_2026-11-30.md) · [Current status index](../THREADROM_CURRENT_STATUS.md)','', '## Achievements','', 'M6 executed seven evidence-first routing demonstrations using 35 applicable configurations (20 stronger-evidence, 14 calibration-only, one unresolved). M7 fitted a separate alpha=0.1 candidate against the unchanged 20-row / 16-geometry-group population. M5L alpha=1.0 remains the active research model. M8 verifies the pinned records and renews the 35 source-inspection clearances; it does not refit or approve release.','', '## Paired grouped benchmark (ratio 1.20)','', '| Metric | M5L | M7 challenger |','|---|---:|---:|',f"| MAE (µm) | {a['mae_mm']*1000:.5f} | {b['mae_mm']*1000:.5f} |",f"| RMSE (µm) | {a['rmse_mm']*1000:.5f} | {b['rmse_mm']*1000:.5f} |",f"| Median relative error (%) | {a['median_absolute_relative_error_percent']:.3f} | {b['median_absolute_relative_error_percent']:.3f} |",f"| Maximum relative error (%) | {a['max_absolute_relative_error_percent']:.3f} | {b['max_absolute_relative_error_percent']:.3f} |",'| Coverage | 16/20 | 16/20 |','', 'Matched on 14 geometry groups; reused leave-one-geometry-group-out benchmark, NOT independent blind validation. The candidate was not promoted. No calibrated prediction interval.','', '## Release blockers','']
    lines += [f'- **{k}:** {v}' for k,v in OPEN.items()]
    lines += ['', '## Reproduction and preservation','', 'M6/M7 scripts reside under `scripts/`. Run their `--self-test` fixtures without FEM data. The live M5O, M6 and M7 workflows require the original pinned local evidence and source tree. M8 creates a selected private evidence archive with an internal SHA256 manifest; it excludes protected policy and raw FEM files. Do not publish it. Store the archive on encrypted, access-controlled storage and separately preserve the original FEM outputs and missing historical scripts. ZIP itself is not encrypted. The aggregate M8 audit and this document may be reviewed for source/documentation staging; the private archive is not a Git artifact.','', 'Engineering research checkpoint reached; formal Phase 4 release and complete adaptive execution remain open. No automatic promotion, no certification assertion and no protected blind evaluation.','']
    return '\n'.join(lines).encode()

def live(root,archive,approved):
    need(approved,'EXPLICIT_OWNER_CHECKPOINT_AUTHORIZATION_REQUIRED');root=root.resolve(strict=True)
    archive=archive.resolve();need(not archive.is_relative_to(root) and archive.suffix.lower()=='.zip','ARCHIVE_MUST_BE_OUTSIDE_REPO_ZIP')
    # Pin code before loading, do not inspect sealed policy. M5O invokes existing opaque DA11 oracle.
    for rel,h in SOURCES.items():pin(root,rel,h)
    p=root/'scripts'/M7_NAME;spec=importlib.util.spec_from_file_location('threadrom_m8_m7',p);m7=importlib.util.module_from_spec(spec);spec.loader.exec_module(m7)
    m6=m7.load_module(m7.pin(root,'scripts/'+m7.M6_NAME,m7.M6_SHA),m7.M6_SHA);o,n=m6.module(root)
    model,anchors,evaluate,example=o.authorize_and_load(root,n,True)
    need(model['alpha']==1.0 and len(anchors)==20,'ACTIVE_MODEL_SCOPE_DRIFT')
    baseline=json.loads(pin(root,m7.BASE,m7.BASE_SHA));plan=json.loads(pin(root,m7.PLAN,m7.PLAN_SHA));record=json.loads(pin(root,M7_REL,M7_HASH))
    need(baseline['version']=='research-member-shortening-m5l-v1' and baseline['fitting_observations']==20 and baseline['geometry_groups']==16 and baseline['promotion']=='NOT_AUTHORIZED','BASELINE_DRIFT')
    need(plan['baseline_sha256']==m7.BASE_SHA and plan['catalog_counts']=={'strong':20,'calibration_only':14,'unresolved':1} and len(plan['requests'])==7 and len(plan['counts'])==7 and all(v==1 for v in plan['counts'].values()) and all(v is False for v in plan['governance'].values()),'M6_PLAN_DRIFT')
    metrics=verify_record(record,m7.BASE_SHA)
    need(record['candidate']['code_sha256']==M7_SHA and record['dataset']['source_sha256']==n.PINS[n.OBS],'M7_LINEAGE_DRIFT')
    # Copy only explicit, reviewed research records after DA11 renewal. No policy, blind labels or recursive directory capture.
    pins=SOURCES|HISTORY|{n.INPUT:n.PINS[n.INPUT],n.OBS:n.PINS[n.OBS],n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:o.N_SHA,m7.BASE:m7.BASE_SHA,m7.PLAN:m7.PLAN_SHA,M7_REL:M7_HASH}
    need(n.POLICY not in pins and all(k.startswith(('docs/','scripts/','src/')) for k in pins),'ARCHIVE_SCOPE_DRIFT')
    entries={rel:pin(root,rel,h) for rel,h in pins.items()}
    self_rel='scripts/'+Path(__file__).name;self_b=Path(__file__).read_bytes();need(pin(root,self_rel,sha(self_b))==self_b,'M8_INSTALL_REQUIRED');entries[self_rel]=self_b
    report={'schema':'threadrom.phase4.m8.research_closure_audit.v1','status':STATUS,'active_model':baseline['version'],'candidate_id':CANDIDATE,'candidate_promoted':False,'population':{'applicable':35,'stronger_evidence':20,'calibration_only':14,'unresolved':1,'geometry_groups':16},'fresh_source_clearances':35,'paired_research_metrics':metrics,'source_pins':pins|{self_rel:sha(self_b)},'remaining_release_requirements':OPEN,'archive_scope':'selected private research files; not encrypted; raw FEM and protected policy excluded','governance':{'formal_phase4_closed':False,'production_use_authorized':False,'formal_admission_authorized':False,'blind_evaluation_performed':False,'solver_launch_authorized':False,'model_promotion_authorized':False}}
    rb=canon(report);db=documentation(report);entries[OUT]=rb;entries[DOC]=db;entries[OUT+'.sha256']=(sha(rb)+'\n').encode()
    entries['ARCHIVE_MANIFEST.json']=canon({'schema':'threadrom.private.research.archive.v1','files':{k:sha(b) for k,b in sorted(entries.items())},'excluded':['raw FEM','protected policy','sealed validation content','unarchived historical sources'],'encrypted':False,'full_recovery_backup':False})
    zb=zip_bytes(entries)
    # Refuse all output conflicts before writing any file.
    outputs={archive:zb,archive.with_name(archive.name+'.sha256'):(sha(zb)+'\n').encode(),root/OUT:rb,root/(OUT+'.sha256'):(sha(rb)+'\n').encode(),root/DOC:db}
    for p,b in outputs.items():
        if p.exists():need(p.is_file() and p.read_bytes()==b,'IMMUTABLE_OUTPUT_DRIFT: '+str(p))
    for p,b in outputs.items():immutable(p,b)
    need(sha(archive.read_bytes())==sha(zb),'ARCHIVE_DISK_DRIFT')
    print('PASS: 35 fresh DA11 source clearances; active baseline and M7 candidate identities verified')
    print('PASS: selected archive',len(entries),'entries, exact hashes and ZIP replay')
    print('ARCHIVE:',archive,'SHA256:',sha(zb));print('AUDIT:',OUT,'SHA256:',sha(rb));print('DOCUMENT:',DOC)
    print('STATUS:',STATUS);print('NO SOLVER / NO REFIT / NO FORMAL ADMISSION / NO BLIND EVALUATION / NO PROMOTION')

def test():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);b=b'alpha\r\n';p=root/'file.py';immutable(p,b);immutable(p,b);need(pin(root,'file.py',sha(b))==b,'PIN_TEST')
        # Noncanonical root reproduces the Windows containment failure portably.
        alias=root/'..'/root.name
        need(pin(alias,'file.py',sha(b))==b,'NONCANONICAL_ROOT_TEST')
        for f,expected in ((lambda:immutable(p,b'changed'),'IMMUTABLE_OUTPUT_DRIFT'),(lambda:pin(root,'file.py','0'*64),'SOURCE_DRIFT'),(lambda:pin(root,str(p.resolve()),sha(b)),'INVALID_RELATIVE_SOURCE_PATH'),(lambda:pin(root,'../'+root.name+'/file.py',sha(b)),'INVALID_RELATIVE_SOURCE_PATH'),(lambda:pin(root,'C:relative.py',sha(b)),'INVALID_RELATIVE_SOURCE_PATH'),(lambda:zip_bytes({'../bad':b}),'UNSAFE_ARCHIVE_PATH'),(lambda:live(root,root/'a.zip',False),'EXPLICIT_OWNER_CHECKPOINT_AUTHORIZATION_REQUIRED'),(lambda:live(root,root/'a.zip',True),'ARCHIVE_MUST_BE_OUTSIDE_REPO_ZIP')):
            try:f()
            except RuntimeError as exc:need(str(exc).startswith(expected),'WRONG_GUARD: '+str(exc))
            else:raise AssertionError('guard failed: '+expected)
        z=zip_bytes({'scripts/file.py':b,'docs/a.json':b'{}'});need(z==zip_bytes({'docs/a.json':b'{}','scripts/file.py':b}),'ZIP_DETERMINISM')
    # Exercise exact record validator using fixture, not live labels.
    dataset={'rows':20,'geometry_groups':16};c={'parent_manifest_sha256':'p','dataset_sha256':sha(canon(dataset)),'alpha':.1,'model':{'alpha':.1}}
    a=dict.fromkeys(('mae_mm','rmse_mm','group_balanced_mae_mm','max_absolute_relative_error_percent','median_absolute_relative_error_percent'),2.0);b=dict.fromkeys(a,1.0)
    p={'evaluation_rows':20,'baseline_covered':16,'candidate_covered':16,'common_covered':16,'common_geometry_groups':14,'lost_baseline_coverage':0,'promotion_authorized':False,'review_disposition':'NO_OBSERVED_REGRESSION_ON_REUSED_BENCHMARK','review_reasons':[],'baseline_common_metrics':a,'candidate_common_metrics':b}
    m={'schema':'threadrom.phase4.m7.research_model_lifecycle.v1','status':'RESEARCH_CHALLENGER_EVALUATED_NOT_PROMOTED','governance':dict.fromkeys(('solver_launch_authorized','formal_admission_authorized','protected_validation_access_authorized','production_use_authorized','promotion_authorized','active_pointer_changed'),False),'active_research_version':'research-member-shortening-m5l-v1','active_research_manifest_sha256':'p','dataset':dataset,'dataset_sha256':sha(canon(dataset)),'candidate':c,'candidate_id':sha(canon(c)),'growth':{'new_observations_admitted':0},'benchmark':{'independent':False,'primary_ratio':1.2,'comparisons':{'1.2':p}}}
    r=verify_record(m,'p',sha(canon(c)));need(b'formal release remains OPEN' in documentation({'paired_research_metrics':r}),'DOC_STATUS')
    m['governance']['promotion_authorized']=True
    try:verify_record(m,'p',sha(canon(c)))
    except RuntimeError:pass
    else:raise AssertionError('promotion bypass')
    print('PASS: canonical and noncanonical root paths, relative-path containment, hash drift, immutable output, deterministic byte-exact archive, unsafe paths, external archive requirement, candidate identity and promotion lock fixtures')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path);p.add_argument('--archive',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--owner-authorizes-research-checkpoint',action='store_true');a=p.parse_args()
    try:
        if a.self_test:test()
        else:need(a.root is not None and a.archive is not None,'ROOT_AND_ARCHIVE_REQUIRED');live(a.root,a.archive,a.owner_authorizes_research_checkpoint)
    except (RuntimeError,ValueError,TypeError,KeyError,OSError) as exc:print('STOP:',exc,file=sys.stderr);sys.exit(1)
