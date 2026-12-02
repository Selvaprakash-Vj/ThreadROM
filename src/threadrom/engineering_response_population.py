"""Join explicitly cleared physical inputs to pinned compact FEM histories.
No training, admission or deployment authority. All checkpoints stay in their geometry group.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_learning as L

@dataclass(frozen=True)
class ResponseCase:
    case_hash: str
    group: str
    inputs: MappingProxyType
    history: H.NodalHistory

@dataclass(frozen=True)
class ResponsePopulation:
    catalog_sha256: str
    cases: tuple[ResponseCase, ...]

    @property
    def groups(self):
        return tuple(sorted({r.group for r in self.cases}))

    def folds(self):
        """Leave one entire geometry group out; no history/checkpoint splitting."""
        for g in self.groups:
            yield g, tuple(r for r in self.cases if r.group != g), tuple(r for r in self.cases if r.group == g)

    def final_matrix(self, keys):
        """Final-state statistics only, ordered exactly as cases and requested keys."""
        keys=tuple(keys)
        H.require(bool(keys) and len(set(keys))==len(keys),'Empty or duplicate response keys')
        return tuple(tuple(r.history.query(k).values[-1] for k in keys) for r in self.cases)


def load_population(directory: Path, catalog_sha256: str, *, checkpoint: str,
                    extractor_sha256: str, inventory_sha256: str, core_sha256: str,
                    cleared_rows, verified_features):
    """Caller supplies fresh clearance results, not arbitrary discovery of raw files.
    Exact catalog pin is external to the catalog. No raw artifacts are reread here.
    """
    for digest in (catalog_sha256,extractor_sha256,inventory_sha256,core_sha256):
        H.require(H.digest(digest),'Malformed pin')
    directory=Path(directory).absolute()
    for p in (directory,*directory.parents):
        H.require(not p.is_symlink() and not getattr(p,'is_junction',lambda:False)(),'Linked population path')
    H.require(directory.is_dir(),'Missing directory')
    path=directory/f'ThreadROM_E3_historical_response_catalog_{catalog_sha256}.json'
    H.require(path.is_file() and not path.is_symlink() and not getattr(path,'is_junction',lambda:False)(),'Unsafe catalog path')
    with path.open('rb') as f:raw=f.read(4*1024*1024+1)
    H.require(len(raw)<=4*1024*1024 and sha256(raw).hexdigest()==catalog_sha256,'Catalog digest mismatch')
    c=json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)
    H.require(c['schema']=='threadrom.e3.historical_response_catalog.v1_1' and c['source_checkpoint']==checkpoint and c['blocked']==[],'Incomplete or unsupported catalog')
    H.require(all(c[k] is False for k in ('formal_numerical_qualification','training_authorized','production_use_authorized')),'Catalog authority drift')
    H.require((c['extractor_sha256'],c['inventory_sha256'],c['response_core_sha256'])==(extractor_sha256,inventory_sha256,core_sha256),'Extraction implementation drift')
    rows=tuple(cleared_rows); verified=tuple(verified_features)
    lookup={r['case_hash']:r for r in rows}; features={r['id']:r for r in verified}
    H.require(len(rows)==len(lookup)==len(verified)==len(features)>0 and set(lookup)==set(features),'Cleared population mismatch')
    reports=c['reports'];H.require(len(reports)==len(lookup) and {r['case_hash'] for r in reports}==set(lookup),'Catalog cohort drift')
    out=[]
    for x in sorted(reports,key=lambda r:r['case_hash']):
        case=x['case_hash'];r=lookup[case];v=features[case]
        H.require(all(x[k]==r[k] for k in ('case_id','case_hash','run_id','engineering_inputs','input_source','physics_evidence_grade')),'Physical input or run binding drift')
        H.require(x['certificate_sha256']==r['source']['sha256'] and x['source_kind']==r['source']['kind'],'Evidence binding drift')
        if 'manifest_sha256' in x:
            H.require(x['manifest_sha256']==r.get('replay_provenance',{}).get('manifest_sha256'),'Manifest binding drift')
        inputs={k:r['engineering_inputs'][k] for k in L.FIELDS}
        q,z,cat,g=L.features(inputs)
        H.require(g==v['g'] and H.digest(g),'Geometry grouping drift')
        name=f'ThreadROM_E3_history_{case}_{x["report_sha256"]}.json'
        H.require(x['report_filename']==name,'Report filename drift')
        p=x['source_artifact_sha256'];pin=H.HistoryPin(x['report_sha256'],case,x['run_id'],x['certificate_sha256'],extractor_sha256,inventory_sha256,p['input_deck'],p['frd'],p['sta'])
        h=H.load_nodal_history(directory/name,pin)
        H.require(len(h.keys)==x['response_series']==192 and len(h.checkpoints)==x['increments']==20 and x['scalar_values']==3840 and abs(h.checkpoints[-1][2]-1)<=5e-6,'History count or final time drift')
        out.append(ResponseCase(case,g,MappingProxyType(inputs),h))
    return ResponsePopulation(catalog_sha256,tuple(out))
