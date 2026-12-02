"""E3 research-only nodal response history; one pinned accepted R01 case.
No solver, source mutation, model fit or formal admission. Report is opt-in.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, io, json, math, os, re, sys
from pathlib import Path
import numpy as np

INVENTORY_SHA = '6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'
SCHEMAS = {'DISP': ('D1','D2','D3','ALL'), 'STRESS': ('SXX','SYY','SZZ','SXY','SYZ','SZX'), 'TOSTRAIN': ('EXX','EYY','EZZ','EXY','EYZ','EZX')}
FLOAT_PATTERNS = tuple(re.compile(rb'[+-]?(?:\d+\.\d+|\d+)[Ee][+-]\d{' + str(k).encode() + rb'}') for k in (3,2))

def need(ok, msg):
    if not ok: raise RuntimeError(msg)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def inventory_module():
    p = Path(__file__).with_name('threadrom_e3_evidence_inventory_v1.py')
    need(p.is_file() and sha(p.read_bytes())==INVENTORY_SHA,'Original inventory utility missing or changed')
    spec=importlib.util.spec_from_file_location('e3_inventory_pinned',p)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def deck_regions(stream):
    """Use explicit C3D4 solid connectivity; preserve exact solver set labels."""
    h=hashlib.sha256(); regions={}; counts={}; card=None; solid=None; nodes=set(); element_ids=set()
    for raw in stream:
        h.update(raw); line=raw.strip()
        if not line or line.startswith(b'**'): continue
        if line.startswith(b'*'):
            tokens=[x.strip().upper() for x in line.split(b',')]
            card=tokens[0]; solid=None
            if card==b'*ELEMENT':
                opts=dict(x.split(b'=',1) for x in tokens[1:] if b'=' in x)
                typ=opts.get(b'TYPE')
                if typ==b'C3D4':
                    need(b'ELSET' in opts,'Solid element set missing')
                    solid=opts[b'ELSET'].decode('ascii')
                    regions.setdefault(solid,set());counts.setdefault(solid,0)
                elif typ!=b'DCOUP3D':
                    raise RuntimeError(f'Unsupported element type: {typ!r}')
            continue
        if card==b'*NODE':
            fields=line.split(b',');need(len(fields)==4,'Unexpected node row')
            i=int(fields[0]);need(i>0 and i not in nodes,'Duplicate/invalid deck node')
            need(all(math.isfinite(float(x)) for x in fields[1:]),'Invalid coordinate')
            nodes.add(i)
        elif solid is not None:
            v=tuple(map(int,line.split(b',')));need(len(v)==5 and min(v)>0 and len(set(v[1:]))==4,'Invalid C3D4 row')
            need(v[0] not in element_ids,'Duplicate solid element');element_ids.add(v[0]);regions[solid].update(v[1:]);counts[solid]+=1
    need(len(regions)==4 and all(regions.values()),'Expected four nonempty C3D4 solid sets')
    seen=set()
    for name,ids in regions.items():
        need(ids<=nodes,'Solid references unknown deck nodes');need(not (seen&ids),'Solid sets share nodes; cannot isolate nodal fields');seen.update(ids)
    return h.hexdigest(),{k:np.asarray(sorted(v),dtype=np.int64) for k,v in sorted(regions.items())},counts

def parse_values(line,n):
    need(len(line)>=13,'Short nodal record')
    node=int(line[3:13]);need(node>0,'Invalid nodal ID')
    text=line[13:].strip(); candidates=[]
    # The existing ThreadROM parser uses three exponent digits. Also accept
    # two-digit ASCII records only if the entire record parses unambiguously.
    for pattern in FLOAT_PATTERNS:
        matches=list(pattern.finditer(text))
        if len(matches)!=n:continue
        pos=0;valid=True
        for m in matches:
            if text[pos:m.start()].strip():valid=False;break
            pos=m.end()
        if not valid or text[pos:].strip():continue
        vals=tuple(float(m.group()) for m in matches)
        if all(math.isfinite(v) for v in vals):candidates.append(vals)
    need(candidates and all(v==candidates[0] for v in candidates),'Invalid or ambiguous nodal components')
    vals=candidates[0]
    return node,vals

def stats(values):
    need(values.size and np.isfinite(values).all(),'Invalid summary values')
    return {'min':float(values.min()),'mean':float(values.mean()),'p95':float(np.percentile(values,95)),'max':float(values.max())}

def summarize(name,a):
    if name=='DISP':
        return {'displacement_magnitude_mm':stats(np.linalg.norm(a,axis=1)), 'axial_displacement_mm':stats(a[:,2])}
    if name=='TOSTRAIN':
        return {f'{c}_reported_total_strain':stats(a[:,i]) for i,c in enumerate(SCHEMAS[name])}
    x,y,z,xy,yz,zx=a.T
    vm=np.sqrt(0.5*((x-y)**2+(y-z)**2+(z-x)**2)+3*(xy**2+yz**2+zx**2))
    tensor=np.empty((len(a),3,3));tensor[:,0,0]=x;tensor[:,1,1]=y;tensor[:,2,2]=z
    tensor[:,0,1]=tensor[:,1,0]=xy;tensor[:,1,2]=tensor[:,2,1]=yz;tensor[:,2,0]=tensor[:,0,2]=zx
    principal=np.linalg.eigvalsh(tensor)
    return {'axial_stress_mpa':stats(z),'von_mises_stress_mpa':stats(vm),'minimum_principal_stress_mpa':stats(principal[:,0]),'maximum_principal_stress_mpa':stats(principal[:,2])}

def frd_history(stream,regions,times):
    """One block in memory at a time; hash entire stream, validate all target nodes."""
    h=hashlib.sha256(); ids=np.sort(np.concatenate(list(regions.values())))
    # Dict indexing keeps memory bounded by physical nodes, not maximum ID.
    lookup={int(k):i for i,k in enumerate(ids)}
    region_idx={k:np.searchsorted(ids,v) for k,v in regions.items()}
    out={}; context=None; time=None; active=None; descriptors=[]; data=None; seen=None; seqs=set()
    for raw in stream:
        h.update(raw);line=raw.rstrip(b'\r\n')
        if line.startswith(b'    1PSTEP'):
            need(active is None,'Unterminated dataset');parts=line.split();need(len(parts)>=4,'Malformed PSTEP')
            seq,inc,step=map(int,parts[-3:]);need(min(seq,inc,step)>0,'Invalid PSTEP')
            context=(seq,step,inc);time=None
        elif line.startswith(b'  100CL'):
            need(active is None and context is not None and len(line)>=24,'Invalid 100CL')
            time=float(line[12:24]);need(math.isfinite(time),'Invalid result time')
        elif line.startswith(b' -4'):
            need(active is None and context is not None and time is not None,'Dataset missing metadata')
            fields=line.split();need(len(fields)>=3,'Malformed dataset header');active=fields[1].decode('ascii');descriptors=[]
            if active in SCHEMAS:
                need(int(fields[2])==len(SCHEMAS[active]),'Declared component count differs')
                seq,step,inc=context; pair=(step,inc)
                need(pair in times and abs(time-times[pair])<=5e-6,'STA/FRD identity or time mismatch')
                need(seq not in seqs and (pair,active) not in out,'Duplicate target dataset');seqs.add(seq)
                n=3 if active=='DISP' else 6
                data=np.empty((len(ids),n));seen=np.zeros(len(ids),dtype=bool)
        elif line.startswith(b' -5') and active in SCHEMAS:
            fields=line.split();need(len(fields)>=2,'Malformed descriptor');descriptors.append(fields[1].decode('ascii'))
        elif line.startswith(b' -3') and active is not None:
            if active in SCHEMAS:
                need(tuple(descriptors)==SCHEMAS[active],f'Unexpected {active} component order')
                need(seen.all(),f'Missing {active} physical nodes: {int((~seen).sum())}')
                seq,step,inc=context
                out[((step,inc),active)]={'sequence':seq,'time':time,'sets':{k:summarize(active,data[v]) for k,v in region_idx.items()}}
                data=seen=None
            active=None
        elif active in SCHEMAS:
            need(line.startswith(b' -1'),f'Unsupported {active} result record')
            node,vals=parse_values(line,data.shape[1]);idx=lookup.get(node)
            if idx is not None:
                need(not seen[idx],'Duplicate physical nodal record');seen[idx]=True;data[idx]=vals
    need(active is None,'Truncated dataset')
    need(set(out)=={(p,n) for p in times for n in SCHEMAS},'Missing or extra response datasets')
    return h.hexdigest(),[{'step':p[0],'increment':p[1],'sta_total_time':times[p], 'fields':{n:out[(p,n)] for n in SCHEMAS}} for p in sorted(times)]

def audit(root,report_directory):
    inv=inventory_module();root=root.absolute()
    need(root.is_dir() and not root.is_symlink() and not getattr(root,'is_junction',lambda:False)(),'Invalid root')
    need(inv.git(root,'rev-parse','HEAD').decode().strip()==inv.HEAD,'Unexpected checkpoint')
    need(not inv.git(root,'status','--porcelain','--untracked-files=no'),'Tracked worktree not clean')
    completion=json.loads(inv.pinned_bytes(inv.checked(root,inv.BASE/'owner_research_completion.json'),inv.COMPLETION_SHA))
    need(completion['case_hash']==inv.CASE and completion['accepted_run_id']==inv.RUN and completion['certificate_sha256']==inv.CERT_SHA and completion['certificate_relative_path']==inv.CERT.as_posix(),'Completion identity mismatch')
    need(completion['status']=='OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED' and completion['training_authorized'] is False and completion['formal_numerical_qualification'] is False,'Invalid research scope')
    cert=json.loads(inv.pinned_bytes(inv.checked(root,inv.CERT),inv.CERT_SHA));need(cert['case_hash']==inv.CASE and cert['run_id']==inv.RUN and cert['assessment']['full_physics_passed'] is True,'Certificate mismatch')
    pins=cert['artifact_sha256'];paths={k:inv.checked(root,inv.RUN_DIR/(inv.RUN+ext)) for k,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]}
    raw=inv.pinned_bytes(paths['sta'],pins['sta']);pairs=inv.accepted_pairs(raw)
    rows=[m.groups() for line in raw.decode('ascii').splitlines() if (m:=inv.STA_RE.fullmatch(line))]
    times={(int(r[0]),int(r[1])):float(r[4].replace('D','E').replace('d','e')) for r in rows}
    need(set(times)==pairs and all(math.isfinite(v) for v in times.values()),'Invalid STA times')
    with paths['input_deck'].open('rb') as f: digest,regions,counts=deck_regions(f)
    need(digest==pins['input_deck'],'Deck SHA mismatch')
    print('SOLID_SETS:',json.dumps({k:{'nodes':len(v),'elements':counts[k]} for k,v in regions.items()}),flush=True)
    print('Extracting 60 nodal datasets across 20 accepted increments.',flush=True)
    with paths['frd'].open('rb',buffering=4*1024*1024) as f:digest,history=frd_history(f,regions,times)
    need(digest==pins['frd'],'FRD SHA mismatch')
    need(not inv.git(root,'status','--porcelain','--untracked-files=no'),'Tracked worktree changed')
    report={'schema':'threadrom.e3.nodal_response_history.v1','case_hash':inv.CASE,'run_id':inv.RUN,'certificate_sha256':inv.CERT_SHA,'source_artifact_sha256':{k:pins[k] for k in paths},'extractor_sha256':sha(Path(__file__).read_bytes()),'inventory_sha256':INVENTORY_SHA,'solid_sets':{k:{'nodes':len(v),'elements':counts[k]} for k,v in regions.items()},'history':history,'method':'unweighted statistics of physical nodal values, grouped by explicit deck C3D4 set; STRESS extrapolated nodal tensors; TOSTRAIN reported components, no shear conversion or mechanical/plastic inference; no contact or integration-point fields','formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}
    payload=(json.dumps(report,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode();digest=sha(payload)
    # User-specified report path outside repository; no overwrite, exact replay only.
    directory=report_directory.resolve(strict=True);need(directory.is_dir() and not directory.is_relative_to(root.resolve()),'Report directory must exist outside repository')
    p=directory/f'ThreadROM_E3_R01_nodal_history_{digest}.json'
    if p.exists():need(not p.is_symlink() and p.read_bytes()==payload,'Conflicting existing report')
    else:
        temp=directory/f'.{p.name}.{os.getpid()}.pending'
        with temp.open('xb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
        # hardlink avoids replacement of existing evidence; preserve pending on failure
        os.link(temp,p);temp.unlink()
    need(p.read_bytes()==payload,'Published report drift')
    final=history[-1];summary={k:{'von_mises_max_mpa':final['fields']['STRESS']['sets'][k]['von_mises_stress_mpa']['max'],'axial_mean_mpa':final['fields']['STRESS']['sets'][k]['axial_stress_mpa']['mean'],'displacement_max_mm':final['fields']['DISP']['sets'][k]['displacement_magnitude_mm']['max'],'reported_ezz_min':final['fields']['TOSTRAIN']['sets'][k]['EZZ_reported_total_strain']['min'],'reported_ezz_max':final['fields']['TOSTRAIN']['sets'][k]['EZZ_reported_total_strain']['max']} for k in regions}
    print('RECEIPT_JSON:',json.dumps({'status':'PINNED_R01_NODAL_RESPONSE_HISTORY_EXTRACTED_RESEARCH_ONLY','report':str(p),'report_sha256':digest,'increments':len(history),'solid_sets':report['solid_sets'],'final_time':final['sta_total_time'],'final_nodal_summary':summary,'training_authorized':False,'formal_numerical_qualification':False},sort_keys=True,allow_nan=False))
    print('NO SOLVER / NO TRAINING / NO REPOSITORY MUTATION / REPORT ONLY')

def self_test():
    deck=b'*NODE\n'+b''.join(f'{i},0,0,0\n'.encode() for i in range(1,17))
    for k in range(4):deck+=f'*ELEMENT, TYPE=C3D4, ELSET=SET{k}\n{k+1}, {4*k+1},{4*k+2},{4*k+3},{4*k+4}\n'.encode()
    digest,regions,counts=deck_regions(io.BytesIO(deck));assert digest==sha(deck) and sum(counts.values())==4
    def block(name,seq,values):
        b=f'    1PSTEP {seq} 1 1\n'.encode()+b'  100CL     '+f'{1.0:12.5E}\n'.encode()+f' -4 {name} {len(SCHEMAS[name])}\n'.encode()
        b+=b''.join(f' -5 {c}\n'.encode() for c in SCHEMAS[name])
        for i in range(1,17):b+=f' -1{i:10d}'.encode()+b''.join(f'{v: .5E}'.encode() for v in values)+b'\n'
        return b+b' -3\n'
    raw=block('DISP',1,[3,4,0])+block('STRESS',2,[100,0,0,0,0,0])+block('TOSTRAIN',3,[.001,0,0,0,0,0]);digest,h=frd_history(io.BytesIO(raw),regions,{(1,1):1.0});assert digest==sha(raw)
    assert h[0]['fields']['DISP']['sets']['SET0']['displacement_magnitude_mm']['max']==5
    assert h[0]['fields']['STRESS']['sets']['SET0']['von_mises_stress_mpa']['max']==100
    assert h[0]['fields']['TOSTRAIN']['sets']['SET0']['EXX_reported_total_strain']['max']==.001
    a=np.array([[0,0,0,10,0,0],[20,20,20,0,0,0]],float);s=summarize('STRESS',a);assert np.isclose(s['von_mises_stress_mpa']['max'],math.sqrt(300)) and s['von_mises_stress_mpa']['min']==0
    assert parse_values(b' -1         1 1.00000E+000-2.00000E+0003.00000E+000',3)[1]==(1,-2,3)
    for broken in (raw[:-4],raw.replace(b' -5 SXX',b' -5 SYY'),raw.replace(b' -1         1 ',b' -1         2 ',1),raw.replace(b' 1.00000E+00\n',b' 2.00000E+00\n',1)):
        try:frd_history(io.BytesIO(broken),regions,{(1,1):1.0})
        except (RuntimeError,ValueError):pass
        else:raise AssertionError('Malformed FRD accepted')
    print('PASS: synthetic deck, tensor invariants, total strain, fixed record identity, missing/truncated/duplicate/time/component rejection.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--report-directory',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:self_test()
    else:
        need(a.root is not None and a.report_directory is not None,'Explicit root and report directory required');audit(a.root,a.report_directory)
