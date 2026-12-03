"""ThreadROM local workbench. Offline snapshot with optional governed ROM query bridge; no solver, fitting or writes to repository."""
import argparse, hashlib, json, os, sys, time, secrets, webbrowser
from dataclasses import asdict
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit
PIN='c092e7d5cbb6419e36b08262e04ab788cfbd129b205ec09b9c95bfb90cbe942e'
HERE=Path(__file__).resolve().parent

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(p):
    require(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)), 'Linked path rejected')
    return p

def load(snapshot):
    snapshot=safe(snapshot.absolute()).resolve(strict=True)
    manifest=safe(snapshot/'manifest.json')
    require(digest(manifest)==PIN,'Snapshot manifest fingerprint mismatch')
    doc=json.loads(manifest.read_bytes())
    actual={p.relative_to(snapshot).as_posix() for p in snapshot.rglob('*') if p.is_file()}
    require(actual==set(doc['files'])|{'manifest.json'},'Unexpected snapshot files')
    for rel,h in doc['files'].items():
        p=safe(snapshot/rel)
        require(p.resolve(strict=True).is_relative_to(snapshot) and digest(p)==h,'Snapshot file drift: '+rel)
    sys.path.insert(0,str(snapshot/'src'))
    from threadrom import engineering_portable as P
    require(Path(P.__file__).resolve().is_relative_to(snapshot/'src'),'Provider origin mismatch')
    provider=P.PortableSession(snapshot,PIN)
    return P,provider

def sizing_catalog():
    from threadrom.case.standards import (resolve_metric_thread_standard, resolve_bolt_standard, resolve_nut_standard)
    from threadrom.engineering.metric_thread import calculate_metric_thread_basic_dimensions
    from threadrom.materials.diversified_candidate_catalog import DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG as material_catalog
    from threadrom.materials.fastener_classes import FastenerComponentKind
    proof={v.property_class:v.proof_stress_mpa for v in material_catalog.fastener_property_classes if v.component_kind is FastenerComponentKind.BOLT and v.proof_stress_mpa is not None}
    rows={}
    for designation in ('M8x1.25','M10x1.5','M12x1.75'):
        t=resolve_metric_thread_standard(designation)
        b=resolve_bolt_standard('ISO 4017:2022',designation)
        n=resolve_nut_standard('ISO 4032:2023',designation)
        rows[designation]={'diameter':t.nominal_diameter_mm,'pitch':t.pitch_mm,'head_af':b.head_across_flats_mm,'head_height':b.head_height_mm,'nut_af':n.across_flats_mm,'nut_height':n.thickness_mm,'bolt_standard':b.product_standard,'nut_standard':n.product_standard,'clearance_default':round(1.1*t.nominal_diameter_mm,3),'proof_loads_n':{k:v*calculate_metric_thread_basic_dimensions(t.nominal_diameter_mm,t.pitch_mm).tensile_stress_area_mm2 for k,v in proof.items()}}
    return rows

def material_options():
    from threadrom.materials.diversified_candidate_catalog import DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG as C
    from threadrom.materials.fastener_classes import FastenerComponentKind as K
    # Current research product roles, not a generic material compatibility standard.
    families={m.material_id:{'name':m.display_name,'E_mpa':m.youngs_modulus_mpa,'nu':m.poissons_ratio} for m in C.material_families}
    return {'families':families,'fastener_materials':['fastener_steel'],
            'member_materials':['steel_member','member_aluminium_en_aw_6082_t6'],
            'bolt_classes':[v.property_class for v in C.fastener_property_classes if v.component_kind is K.BOLT],
            'nut_classes':[v.property_class for v in C.fastener_property_classes if v.component_kind is K.NUT]}

def geometry_check(case,sizes,materials):
    f=case.fastener; layers=case.members.layers
    require(f.thread_designation in sizes,'No governed dimensional record for this thread')
    r=sizes[f.thread_designation]
    require(f.bolt_standard==r['bolt_standard'] and f.nut_standard==r['nut_standard'],'Unsupported fastener standard combination')
    require(len(layers)==2,'Two clamped members required')
    require(f.bolt_material_id in materials['fastener_materials'] and f.nut_material_id in materials['fastener_materials'],'Unsupported fastener material for current research product')
    require(f.bolt_property_class in materials['bolt_classes'] and f.nut_property_class in materials['nut_classes'],'Unsupported fastener property class')
    require(all(m.material_id in materials['member_materials'] for m in layers),'Unsupported clamped-member material')
    require(case.loading.external_axial_load_n>=0,'Current analytical backend supports non-negative separating external axial load only')
    for m in layers:
        require(m.clearance_hole_diameter_mm>r['diameter'],'Clearance diameter must exceed nominal bolt diameter')
        require(m.outer_diameter_mm>m.clearance_hole_diameter_mm,'Outer diameter must exceed clearance diameter')
    require(layers[0].outer_diameter_mm==layers[1].outer_diameter_mm and layers[0].clearance_hole_diameter_mm==layers[1].clearance_hole_diameter_mm,'Current joint model requires equal outer and clearance diameters')
    require(f.bolt_length_mm>=sum(m.thickness_mm for m in layers)+r['nut_height'],'Bolt length insufficient for grip and nut')

def app(P,provider,field=None,rom=None):
    sizes=sizing_catalog()
    materials=material_options()
    token=secrets.token_urlsafe(24)
    page=(HERE/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',token).encode()
    cases=[{'case_hash':h,'case':c} for h,c in provider.cases()]
    from dataclasses import asdict
    keys=[asdict(k)|{'unit':P.H.UNITS[k.quantity]} for k in P.KEYS]
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,data,mime='application/json'):
            if mime=='application/json': data=json.dumps(data,allow_nan=False).encode()
            self.send_response(status);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(data)
        def authorized(self): return self.headers.get('X-Workbench-Token')==token
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}': return self.send(403,{'error':'Local host required'})
            if self.path=='/':return self.send(200,page,'text/html')
            if self.path=='/api/catalog' and self.authorized():return self.send(200,{'cases':cases,'sizes':sizes,'materials':materials,'keys':keys,'snapshot_sha256':PIN,'catalog_sha256':provider.catalog_sha256,'mode':'OFFLINE_HISTORICAL_SNAPSHOT','rom_connected':rom is not None,'field_case_hash':field['case_hash'] if field else None})
            self.send(404,{'error':'Not found'})
        def do_POST(self):
            if self.path not in ('/api/assess','/api/compare','/api/field','/api/rom') or not self.authorized() or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.send(403,{'error':'Unauthorized request'})
            try:
                n=int(self.headers.get('Content-Length','0'));require(0<n<=65536,'Invalid request size')
                d=P.decode(self.rfile.read(n))
                if self.path=='/api/rom':
                    require(rom is not None,'Connected ROM is not activated; offline evidence remains available')
                    P.shape(d,'case case_hash key tolerance exploratory')
                    c=P.parse_case(d['case']);geometry_check(c,sizes,materials)
                    h=P.case_sha256(c);require(h==d['case_hash'],'Assessed case identity mismatch')
                    from rom_bridge import make_request
                    req=make_request(P,c,d['key'],d['tolerance'],d['exploratory'])
                    return self.send(200,rom.query(req,h))
                if self.path=='/api/field':
                    P.shape(d,'case_hash');require(field is not None and d['case_hash']==field['case_hash'],'No matching verified spatial bundle');return self.send(200,field)
                if self.path=='/api/compare':
                    P.shape(d,'case_hash');h=d['case_hash']
                    require(type(h) is str and len(h)==64,'Invalid comparison identity')
                    match=[q for q in cases if q['case_hash']==h];require(len(match)==1,'Comparison case not in pinned snapshot')
                    c=P.parse_case(match[0]['case'])
                    from threadrom.case.serialization import case_sha256
                    require(case_sha256(c)==h,'Comparison identity drift')
                else:
                    P.shape(d,'case');c=P.parse_case(d['case'])
                geometry_check(c,sizes,materials);start=time.perf_counter_ns()
                r=provider.query(c,trajectory=True,owner_authorizes_exact_evidence=True)
                self.send(200,{'assessment':r,'compute_ms':(time.perf_counter_ns()-start)/1e6})
            except Exception as e:self.send(400,{'error':str(e)})
    return Handler

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--snapshot',type=Path,default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TRM_Eng'/('E3_'+PIN));ap.add_argument('--owner-authorizes-exact-evidence',action='store_true');ap.add_argument('--port',type=int,default=8765);ap.add_argument('--no-browser',action='store_true');ap.add_argument('--check',action='store_true');ap.add_argument('--field-bundle',type=Path);ap.add_argument('--field-sha256');ap.add_argument('--connect-rom',action='store_true');ap.add_argument('--owner-confirms-exclusive-window',action='store_true');ap.add_argument('--repo-root',type=Path,default=Path(r'D:\ThreadROM'));ap.add_argument('--report-directory',type=Path,default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ThreadROM_E3_Research_Histories');a=ap.parse_args()
    require(a.owner_authorizes_exact_evidence,'Explicit owner authorization required')
    P,s=load(a.snapshot)
    require(len(s.cases())==20 and len(P.KEYS)==192,'Expected frozen snapshot population')
    h,c=s.cases()[0];r=s.query(P.parse_case(c),trajectory=True,owner_authorizes_exact_evidence=True)
    require(r['case_hash']==h and len(r['exact_fem']['responses'])==192 and all(len(v['value'])==20 for v in r['exact_fem']['responses']),'Exact history startup check failed')
    print('PASS: pinned snapshot; 20 cases; 192 series; 20 checkpoints. OFFLINE ONLY.',flush=True)
    require(bool(a.field_bundle)==bool(a.field_sha256),'Provide both field bundle and SHA256 or neither')
    field=None
    if a.field_bundle:
        sys.path.insert(0,str(HERE))
        from spatial import load_bundle
        field=load_bundle(a.field_bundle,a.field_sha256,P,s)
        print('PASS: spatial bundle bound to exact snapshot, final checkpoint and original history extrema.',flush=True)
    rom=None
    if a.connect_rom:
        require(a.owner_confirms_exclusive_window,'Exclusive writer-free window must be explicitly confirmed')
        # Do not activate during the current R02 wave, including gaps between solves.
        sys.path.insert(0,str(HERE))
        from rom_bridge import Bridge,make_request,MODEL,CATALOG
        terminal=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ThreadROM_R02_Research_Results'
        reports=list(terminal.glob('ThreadROM_R02_campaign_results_*.json'))
        require(len(reports)==1,'R02 terminal campaign receipt required before live ROM activation')
        report=safe(reports[0]);raw=report.read_bytes();doc=json.loads(raw)
        require(report.name=='ThreadROM_R02_campaign_results_'+hashlib.sha256(raw).hexdigest()+'.json' and doc.get('schema')=='threadrom.engineering.parallel_research_results.v1' and doc.get('campaign_id')=='TRM-OWNER-R02' and doc.get('status') in ('COMPLETE','PARTIAL_OR_BLOCKED') and doc.get('source_checkpoint')=='f8652ad7499d4af47a8c36880f3c5dc8040442a0','R02 terminal report identity drift')
        require(doc.get('prospective_baseline_sha256')=='5d4991ff23dab7736b8d0dde895478be8f68488ce20a8b8a9ea3a2d45e3a8d27' and doc.get('factory_preparation_sha256')=='4cb64e248e46d4fb960a465a41e7642539d4ad3cda370cc1f6bd86bb4dccbbd0','R02 report authority drift')
        require(s.catalog_sha256==CATALOG,'ROM catalog mismatch')
        rom=Bridge(a.repo_root,a.snapshot,a.report_directory,exclusive=True)
        try:
            probe=rom.query(make_request(P,P.parse_case(c),asdict(P.KEYS[0]),None,False),h)
            require(probe['research_rom']['responses'][0]['value'] is None,'Startup query unexpectedly disclosed a prediction')
        except Exception:
            rom.close();raise
        print('PASS: live governed ROM connected; frozen model; startup evidence-only query.',flush=True)
    if a.check:
        if rom:rom.close()
        return
    try:server=HTTPServer(('127.0.0.1',a.port),app(P,s,field,rom))
    except Exception:
        if rom:rom.close()
        raise
    url=f'http://127.0.0.1:{server.server_port}/';print('THREADROM WORKBENCH:',url,flush=True)
    if not a.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        if rom:rom.close()
if __name__=='__main__':main()
