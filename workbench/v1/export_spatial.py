"""Explicit, post-campaign read-only export of one registered historical FEM case.
Uses pinned portable history + fresh case-bound DA11 clearance before raw access.
Only final checkpoint, four C3D4 solids, actual coordinates and sampled nodal values.
"""
import argparse,hashlib,importlib.util,json,math,os,re,shutil,subprocess,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import workbench as W
import spatial as S
HEAD='f8652ad7499d4af47a8c36880f3c5dc8040442a0'
ATLAS='2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515'
POLICY='43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1'
ORACLE='7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2'
EX='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff'
INV='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'
need=S.need

def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,pin,limit=32*1024*1024):
    with W.safe(path).open('rb') as f:raw=f.read(limit+1)
    need(len(raw)<=limit and sha(raw)==pin,'Artifact fingerprint drift: '+path.name);return raw

def module(path,pin,name):
    read(path,pin);spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m

def coordinate_rows(stream):
    h=hashlib.sha256();out={};active=False
    for raw in stream:
        h.update(raw);line=raw.strip()
        if not line or line.startswith(b'**'):continue
        if line.startswith(b'*'):active=line.split(b',')[0].upper()==b'*NODE';continue
        if active:
            v=line.split(b',');need(len(v)==4,'Invalid node record');i=int(v[0]);xyz=[float(x) for x in v[1:]];need(i>0 and i not in out and all(math.isfinite(x) for x in xyz),'Invalid coordinate record');out[i]=xyz
    return h.hexdigest(),out

def final_fields(stream,ex,regions,times):
    """Digest entire FRD; parse only target final-checkpoint arrays, no interpolation."""
    ids=np.sort(np.concatenate(list(regions.values())));lookup={int(n):i for i,n in enumerate(ids)}
    last=sorted(times)[-1];context=None;time=None;active=None;data=None;seen=None;desc=[];out={};seqs=set();h=hashlib.sha256()
    for raw in stream:
        h.update(raw);line=raw.rstrip(b'\r\n')
        if line.startswith(b'    1PSTEP'):
            need(active is None,'Unterminated dataset');seq,inc,step=map(int,line.split()[-3:]);need(min(seq,inc,step)>0,'Invalid checkpoint identity');context=(seq,step,inc);time=None
        elif line.startswith(b'  100CL'):
            need(active is None and context is not None and len(line)>=24,'Invalid FRD time');time=float(line[12:24]);need(math.isfinite(time),'Invalid FRD time')
        elif line.startswith(b' -4'):
            need(active is None and context is not None and time is not None,'Missing FRD metadata');p=line.split();active=p[1].decode('ascii');desc=[]
            if active in ex.SCHEMAS:
                seq,step,inc=context;pair=(step,inc);need(pair in times and abs(time-times[pair])<=5e-6,'STA/FRD identity mismatch');need(int(p[2])==len(ex.SCHEMAS[active]) and seq not in seqs,'Invalid component count or sequence');seqs.add(seq)
                if pair==last:
                    need(active not in out,'Duplicate final dataset');data=np.empty((len(ids),3 if active=='DISP' else 6));seen=np.zeros(len(ids),dtype=bool)
        elif line.startswith(b' -5') and data is not None:desc.append(line.split()[1].decode('ascii'))
        elif line.startswith(b' -3') and active is not None:
            if data is not None:
                need(tuple(desc)==ex.SCHEMAS[active] and seen.all(),'Incomplete final nodal dataset');out[active]=data;data=seen=None
            active=None
        elif data is not None:
            need(line.startswith(b' -1'),'Unsupported target field record');node,vals=ex.parse_values(line,data.shape[1]);idx=lookup.get(node)
            if idx is not None:need(not seen[idx],'Duplicate physical node');seen[idx]=True;data[idx]=vals
    need(active is None and set(out)==set(ex.SCHEMAS),'Incomplete final fields');return h.hexdigest(),ids,out

def quantities(data):
    d=data['DISP'];s=data['STRESS'];e=data['TOSTRAIN'];x,y,z,xy,yz,zx=s.T
    vm=np.sqrt(.5*((x-y)**2+(y-z)**2+(z-x)**2)+3*(xy**2+yz**2+zx**2))
    t=np.empty((len(s),3,3));t[:,0,0]=x;t[:,1,1]=y;t[:,2,2]=z;t[:,0,1]=t[:,1,0]=xy;t[:,1,2]=t[:,2,1]=yz;t[:,2,0]=t[:,0,2]=zx
    pr=np.linalg.eigvalsh(t)
    return {'displacement_magnitude_mm':np.linalg.norm(d,axis=1),'axial_displacement_mm':d[:,2],'axial_stress_mpa':z,'von_mises_stress_mpa':vm,'minimum_principal_stress_mpa':pr[:,0],'maximum_principal_stress_mpa':pr[:,2],**{k+'_reported_total_strain':e[:,i] for i,k in enumerate(('EXX','EYY','EZZ','EXY','EYZ','EZX'))}}

def make_bundle(a,regions,coords,ids,data):
    q=quantities(data);out={};refs={(r['key']['region'],r['key']['quantity'],r['key']['statistic']):r['value'][-1] for r in a['exact_fem']['responses']}
    for name,node_ids in regions.items():
        ix=np.searchsorted(ids,node_ids);n=len(ix);need(n>0 and np.array_equal(ids[ix],node_ids),'Node binding mismatch');local={k:v[ix] for k,v in q.items()};ext={}
        # Cross-check ALL 48 final statistics for this region before downsampling.
        selected=set(np.linspace(0,n-1,min(n,S.MAX_NODES-24),dtype=int).tolist())
        for k,v in local.items():
            need(np.isfinite(v).all(),'Invalid field values');stats={'min':float(v.min()),'max':float(v.max()),'mean':float(v.mean()),'p95':float(np.percentile(v,95))}
            need(all(math.isclose(x,refs[(name,k,st)],rel_tol=1e-8,abs_tol=1e-12) for st,x in stats.items()),'Final nodal statistics disagree with frozen history: '+name+' '+k)
            ext[k]=[stats['min'],stats['max']];selected.update((int(v.argmin()),int(v.argmax())))
        keep=sorted(selected);chosen=node_ids[keep].tolist();out[name]={'node_count':n,'node_ids':chosen,'coordinates_mm':[coords[i] for i in chosen],'fields':{k:v[keep].tolist() for k,v in local.items()},'full_extrema':ext}
    b={'schema':S.SCHEMA,'case_hash':a['case_hash'],'snapshot_sha256':a['snapshot_sha256'],'catalog_sha256':a['catalog_sha256'],'source_pin':a['exact_fem']['source_pin'],'checkpoint':list(a['exact_fem']['checkpoints'][-1]),'checkpoint_index':20,'sampling':'sorted_node_id_uniform_plus_field_extrema','regions':out,'quantities':S.QUANTITIES,'production_use_authorized':False,'formal_numerical_qualification':False}
    return S.validate(b,a)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path(r'D:\ThreadROM'));ap.add_argument('--snapshot',type=Path,default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TRM_Eng'/('E3_'+W.PIN));ap.add_argument('--output',type=Path,default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ThreadROM_Workbench_Fields');ap.add_argument('--owner-confirms-exclusive-window',action='store_true');ap.add_argument('--owner-authorizes-spatial-export',action='store_true');a=ap.parse_args()
    need(a.owner_confirms_exclusive_window and a.owner_authorizes_spatial_export,'Explicit authorization and exclusive window required')
    root=W.safe(a.root.absolute()).resolve(strict=True);git=shutil.which('git');need(git is not None,'Git not found');git=str(Path(git).resolve(strict=True));env=dict(os.environ)
    def stable():
        def g(*args):return subprocess.check_output([git,'-C',str(root),*args],cwd=root,env=env)
        need(g('rev-parse','HEAD').decode().strip()==HEAD and not g('status','--porcelain','--untracked-files=no'),'Repository source drift')
        if os.name=='nt':
            t=subprocess.check_output(['tasklist.exe','/FI','IMAGENAME eq ccx.exe','/FO','CSV','/NH'],text=True,env=env);need('ccx.exe' not in t.lower(),'Active CalculiX process; export deferred')
    stable();P,provider=W.load(a.snapshot);manifest=json.loads(read(a.snapshot/'manifest.json',W.PIN));need(manifest['atlas_sha256']==ATLAS and manifest['policy_sha256']==POLICY,'Snapshot authority drift')
    atlasfile=root/'docs/phase3_fem_atlas/atlas.json';atlas=json.loads(read(atlasfile,ATLAS));policy=root/'config/phase3_production_doe.toml';read(policy,POLICY)
    rows={r['case_hash']:r for r in atlas['cases']};choices=[]
    # Only identities already in the historically cleared snapshot; no raw discovery.
    for h,c in provider.cases():
        r=rows.get(h);pin=provider.query(P.parse_case(c),trajectory=True,owner_authorizes_exact_evidence=True)['exact_fem']['source_pin']
        if r is None or pin is None:continue
        matches=[e for e in r['evidence'] if e['path']==r['primary_evidence_path'] and e['sha256']==pin['certificate_sha256'] and e['accepted_run_id']==pin['run_id'] and Path(e['path']).name=='diversified_governed_physics_certificate.json']
        if len(matches)==1:choices.append((h,c,r,matches[0],pin))
    need(choices,'No matching diversified certificate metadata')
    print('Eligible snapshot cases (metadata only):')
    for i,(h,c,r,e,pin) in enumerate(choices,1):print(f"{i:2d}. {r['case_id']} | {c['fastener']['thread_designation']} | {c['members']['layers'][0]['material_id']} | {c['loading']['target_preload_n']/1000:.3f} kN")
    i=int(input('Select one case number to export: '));need(1<=i<=len(choices),'Invalid selection');h,c,r,e,pin=choices[i-1];stable()
    oracle=module(root/'src/threadrom/factory/rom_dataset_holdout_protection.py',ORACLE,'spatial_oracle');need(oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=ATLAS,expected_policy_sha256=POLICY,case_id=r['case_id'],case_hash=h) is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'Source inspection unavailable')
    rel=Path(e['path']);need(not rel.is_absolute() and not rel.drive and '..' not in rel.parts and rel.as_posix().startswith(('simulations/staging/','simulations/archive/')),'Invalid evidence path');certpath=root/rel;run=pin['run_id'];need(re.fullmatch(r'trm_fem_[0-9a-f]{12}_cal_[0-9]{2}',run) and certpath.parent.name==run,'Run path mismatch')
    cert=json.loads(read(certpath,pin['certificate_sha256']));ass=cert['assessment'];gates=[x for x in ass['physics_checks'] if x['kind']=='hard_gate'];need(cert['case_hash']==h and cert['case_id']==r['case_id'] and cert['run_id']==run and cert['record_status']=='FINAL' and ass['full_physics_passed'] is True and ass['accepted_increment_count']==20 and len(gates)==13 and all(x['passed'] is True for x in gates),'Full physics evidence mismatch')
    for k in ('input_deck','frd','sta'):need(cert['artifact_sha256'][k]==pin[k+'_sha256'],'Raw artifact pin mismatch')
    helper=root/'scripts/e3_recovery_v1';ex=module(helper/'threadrom_e3_nodal_response_history_v1.py',EX,'spatial_ex');inv=module(helper/'threadrom_e3_evidence_inventory_v1.py',INV,'spatial_inv')
    folder=certpath.parent;sta=read(folder/(run+'.sta'),pin['sta_sha256']);pairs=inv.accepted_pairs(sta);times={(int(m[1]),int(m[2])):float(m[5].replace('D','E').replace('d','e')) for line in sta.decode('ascii').splitlines() if (m:=inv.STA_RE.fullmatch(line))}
    a0=provider.query(P.parse_case(c),trajectory=True,owner_authorizes_exact_evidence=True);need(set(times)==pairs and len(times)==20 and all(list(k)+[times[k]]==list(v) for k,v in zip(sorted(times),a0['exact_fem']['checkpoints'])),'Checkpoint grid mismatch')
    print('PASS: case-bound clearance, exact certificate and checkpoints.',flush=True)
    deck=W.safe(folder/(run+'.inp'));frd=W.safe(folder/(run+'.frd'))
    with deck.open('rb') as f:d,regions,_=ex.deck_regions(f)
    need(d==pin['input_deck_sha256'] and set(regions)==set(S.REGIONS),'Deck identity or region mismatch')
    with deck.open('rb') as f:d,coords=coordinate_rows(f)
    need(d==pin['input_deck_sha256'],'Coordinate deck digest mismatch')
    print('Extracting final checkpoint from exact FRD (read-only full-stream SHA verification)...',flush=True)
    with frd.open('rb',buffering=4*1024*1024) as f:d,ids,data=final_fields(f,ex,regions,times)
    need(d==pin['frd_sha256'],'FRD digest mismatch');b=make_bundle(a0,regions,coords,ids,data)
    stable();read(certpath,pin['certificate_sha256']);read(atlasfile,ATLAS);read(policy,POLICY)
    need(oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=ATLAS,expected_policy_sha256=POLICY,case_id=r['case_id'],case_hash=h) is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'Clearance changed')
    raw=P.encode(b);need(len(raw)<=S.MAX_BYTES,'Field package exceeds size bound');digest=sha(raw);output=W.safe(a.output.absolute());need(not output.is_relative_to(root) and not output.is_relative_to(a.snapshot.absolute()) and not a.snapshot.absolute().is_relative_to(output),'Output must be separate from repo and snapshot');output.mkdir(parents=True,exist_ok=True);p=W.safe(output/f'field_{h}_{digest}.json')
    if p.exists():need(p.read_bytes()==raw,'Existing bundle conflict')
    else:
        with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==raw,'Publication drift')
    print('PASS: 192 final response statistics reconciled. Sample includes all field extrema.')
    print('FIELD_RECEIPT_JSON:',json.dumps({'path':str(p),'sha256':digest,'case_hash':h,'run_id':run,'checkpoint':20,'sample_nodes':sum(len(v['node_ids']) for v in b['regions'].values()),'full_nodes':sum(v['node_count'] for v in b['regions'].values()),'no_solver':True,'no_training':True},sort_keys=True))
if __name__=='__main__':main()
