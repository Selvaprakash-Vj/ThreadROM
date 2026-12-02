"""Read exact prior growth report, verify saved paired errors, publish private disposition only."""
import argparse,json,subprocess,sys
from pathlib import Path
from hashlib import sha256
HEAD='acd41787701295d93dd882f795c9370c78915254'
GROWTH='a70453fb097f2e253b3f943fa96966051706478bc2a5f947bc48875b4501394b'
MODEL='76c885414386652d88f89342e17c0c5fd09011497ca2023d6a7b89ac83df237c'
PINS={'src/threadrom/engineering_response_lifecycle.py': 'd672227ccb7b3b6633569933d42e8703a02138b64f679091a2b9fcec9d4d8c24', 'src/threadrom/engineering_owner_response_extraction.py': '8bd6242cdcd1ab16cf025ef5af75e1d980001ca13636ec3c2497b25881245ce5', 'src/threadrom/engineering_response_growth.py': '9b111386eb49223629605c179f1c0fa84ff42d142638b1db20ccb98e8313aa85', 'src/threadrom/engineering_response_model.py': '9c806f166601b40569aa5be42f42cf161a1eb5fafd991b8ae28d8ca36184cdfc', 'src/threadrom/engineering_response_trajectory.py': '6287354321978347fd59134de8413b9e173bea731ec89f99d7118a2876d4efa3', 'src/threadrom/engineering_response_selection.py': 'a34c9aa4e05e45f21c133371446f7113e1d7fb4c0922771cbdaae12d4bb026d8', 'src/threadrom/engineering_response_screening.py': '60d04eb47b8fbd9f35cb53afc0c85569694bebc7cdde053d1dd93811f82d2ba5', 'src/threadrom/engineering_response_population.py': '1b8f1014b8ead5a4a8734cef815a65e23e9c9980cc9f7c0a2e814c23b38aba6a', 'src/threadrom/engineering_response_history_v1_1.py': 'cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d', 'src/threadrom/engineering_owner_registration.py': '579eeb219832edc4ed0286957fbdacd3b53a19104b15e02df0f75a7ef391b8b0', 'src/threadrom/engineering_owner_handoff.py': '9352513730f9ad3da8a8b58d55edc6f4b7bb7c32d3e3cae6251dabb29cc583c5', 'src/threadrom/engineering_owner_evidence.py': '0210d0e0ea4dc2808c3f341c9e9f88c3bd689df36b4224ac04f834fb2d3c4e6f', 'src/threadrom/engineering_observation_registry.py': 'c9bca94c5e9bfd81920f6f032b9f80807e6ec47b414c7be8faf4aa3c7db3e146', 'src/threadrom/engineering_gateway.py': 'b31b186812858b6d1b19e4af0e903cfd446274250c35cb56318e184cc0c7684f', 'scripts/e3_recovery_v1/threadrom_e3_nodal_response_history_v1.py': 'fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff', 'scripts/e3_recovery_v1/threadrom_e3_evidence_inventory_v1.py': '6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--report-directory',type=Path,required=True);ap.add_argument('--owner-authorizes-private-receipt',action='store_true');ap.add_argument('--owner-confirms-exclusive-window',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_private_receipt and a.owner_confirms_exclusive_window,'Explicit private receipt/exclusive-window consent required')
    root=a.root.resolve(strict=True);directory=a.report_directory.absolute()
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Tracked source changes')
    def sources():
        out={}
        for rel,h in PINS.items():
            p=root/rel;raw=p.read_bytes();need(sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel);out[rel]=sha256(raw).hexdigest()
        return out
    before=sources();sys.path.insert(0,str(root/'src'))
    from threadrom import engineering_response_lifecycle as L
    from threadrom import engineering_owner_response_extraction as E
    from threadrom.engineering_observation_registry import _check_path
    _check_path(directory,directory=True);directory=directory.resolve(strict=True)
    need(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private directory boundary')
    # Validate the reusable extraction implementation and original parser contract
    # with synthetic data only. Do not reread any accepted raw FEM output.
    E.parser(root).self_test()
    paths=[directory/f'ThreadROM_E3_response_growth_{GROWTH}.json',directory/f'ThreadROM_E3_frozen_response_candidate_{MODEL}.json']
    life=root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json'
    for p in paths:_check_path(p,directory=False)
    _check_path(life,directory=False,missing_leaf=True)
    def snapshot():return {str(p):sha256(p.read_bytes()).hexdigest() if p.exists() else None for p in [*paths,life]}
    protected=snapshot();drafts=sorted(directory.glob('ThreadROM_E3_private_growth_draft_*.json'))
    result,h,replay=L.review(root,directory,growth_sha256=GROWTH,model_sha256=MODEL,owner_authorizes_private_receipt=True)
    need(result['disposition']=='RETAIN_BASELINE' and set(result['reasons'])=={'ENDPOINT_AGGREGATE_NOT_IMPROVED','PATH_AGGREGATE_NOT_IMPROVED'} and result['matched_cases']==16 and result['matched_groups']==14,'Unexpected R01 disposition')
    need(sources()==before and snapshot()==protected and sorted(directory.glob('ThreadROM_E3_private_growth_draft_*.json'))==drafts,'Protected snapshot drift')
    result.update(status='PRIVATE_GROWTH_DISPOSITION_VERIFIED',receipt_sha256=h,receipt_replay=replay,raw_frd_read=False,source_pins_checked=len(before),generic_extractor_synthetic_test=True)
    print('RECEIPT_JSON: '+json.dumps(result,sort_keys=True,allow_nan=False))
    print('RETAIN BASELINE / NO REFIT / NO RAW FEM READ / NO PROMOTION')
if __name__=='__main__':main()
