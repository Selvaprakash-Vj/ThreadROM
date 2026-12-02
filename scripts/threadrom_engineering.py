"""Pinned private Engineering Mode launcher for source-compatible successor commits.
No solver, promotion, refit or automatic authority expansion.
"""
import hashlib
from pathlib import Path
import subprocess
import sys

BASE = 'acd41787701295d93dd882f795c9370c78915254'
PINS = {'scripts/e3_recovery_v1/test_response_history_v1_1.py': '3913093eee2e7d4ce9dbcdb87d97b1a17dcc7ae57393e64010913abb8adbea10', 'scripts/e3_recovery_v1/threadrom_e3_evidence_inventory_v1.py': '6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686', 'scripts/e3_recovery_v1/threadrom_e3_historical_response_batch_v1.py': '4d733542d50e493346c11d692199271532c55dd5033b7f642dfae29155d0f432', 'scripts/e3_recovery_v1/threadrom_e3_legacy_response_batch_v1.py': 'a50cd04f77476f7eb59c3d4a951d1bc51b36cd20b60ea9237b96b0ef2ff6ca27', 'scripts/e3_recovery_v1/threadrom_e3_nodal_response_history_v1.py': 'fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff', 'scripts/e3_recovery_v1/threadrom_e3_response_history_v1_1.py': 'cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d', 'scripts/e3_recovery_v1/threadrom_e3_resume_legacy.py': '9855bb4d41052d7b521b8af6958c8bce10424ec19ac4b32bf5058b48951aac1a', 'scripts/threadrom_e3_export_portable.py': 'db52be71084d77047f0d2c39e0395ee9196337ae5d1c6f1f63e5dbb95480c5d4', 'scripts/threadrom_e3_freeze_response_model.py': 'ce82ab23d596bc8c70a01bb48a0738d14906c822e440c902421cf299b50fb1d6', 'scripts/threadrom_e3_query.py': '00412f5c426e3a8fdc4c6f9f47b627c004b144be69cbe7bf98d9cc2f86e43b98', 'scripts/threadrom_e3_review_excluded_r01.py': '89aa44efc1be01d8f52d6e8a1288a6d81eb27cd44f0b0144540f37b0f9f20201', 'scripts/threadrom_e3_review_growth_disposition.py': 'b6a90b64a844b292617d72d7c78f7509ff40072e502307652e70de6ec6b06277', 'scripts/threadrom_e3_review_response_growth.py': 'ed04064d18d83852e17f98f5308b6f394df6a61244e099c2789815ad0e46f31f', 'scripts/threadrom_e3_review_response_quality.py': 'e842be928a446cd4d9ef97f63922784b14c5dcf0f94aa7144fa8be33eff5f042', 'scripts/threadrom_e3_review_trajectories.py': '523af1b08f09fb534c743338101351c7b1881ec1fa1d31ec09a7f0bc9dba430c', 'scripts/threadrom_e3_screen_responses.py': '3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1', 'scripts/threadrom_e3_select_responses.py': 'a087afdc56b580846a9dee4a743f878b90a564bc6671d1edeffe8b03bf16ee54', 'scripts/threadrom_e3_verify_canonical_response.py': '082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41', 'scripts/threadrom_e3_verify_engineering_assessment.py': '571467f1f0c70ffc726a9582977954868c2886a275a0f880d77c7a42901a0fe5', 'scripts/threadrom_e3_verify_population.py': '5bc9aeb7fa3a03a93824c3b893707c7887a75d5b34f5498c83bfd4c02640e604', 'scripts/threadrom_e3_verify_response_history.py': '3a153f6b559def45b619f2eda9d8061dc16f97e5faca89b5a1c574cfb3fdd713', 'scripts/threadrom_e3_verify_screened_assessment.py': '741a39d0001dacf3bfcc431172a1cfa2f65d44fa7e03a1d628e84daacfbb96b2', 'src/threadrom/engineering_assessment.py': '8aa4803dd8ab31f48446fadb48d0c0d7b2ad25f70c691d93f768780b335f5e5d', 'src/threadrom/engineering_gateway.py': 'b31b186812858b6d1b19e4af0e903cfd446274250c35cb56318e184cc0c7684f', 'src/threadrom/engineering_owner_response_extraction.py': '8bd6242cdcd1ab16cf025ef5af75e1d980001ca13636ec3c2497b25881245ce5', 'src/threadrom/engineering_portable.py': '13360ae8ee831c1170dbbc5f5f12f99b805a7bf99f46cf7edc8b01b02cd97a7e', 'src/threadrom/engineering_query.py': 'ce49f0ba37f8e3c24a7684b0f4739e4ee32f599137f8e1a5bbb44dcde8722396', 'src/threadrom/engineering_response_canonical.py': 'c5deba53d16761fb7728aac5ed768bb6552893773a188fc791678a696ebd3257', 'src/threadrom/engineering_response_growth.py': '9b111386eb49223629605c179f1c0fa84ff42d142638b1db20ccb98e8313aa85', 'src/threadrom/engineering_response_history.py': 'de4b66a83a5e7f5963f28dd27377aafeae2635328121f9ced97c11f3ebef2892', 'src/threadrom/engineering_response_history_v1_1.py': 'cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d', 'src/threadrom/engineering_response_lifecycle.py': 'd672227ccb7b3b6633569933d42e8703a02138b64f679091a2b9fcec9d4d8c24', 'src/threadrom/engineering_response_model.py': '9c806f166601b40569aa5be42f42cf161a1eb5fafd991b8ae28d8ca36184cdfc', 'src/threadrom/engineering_response_population.py': '1b8f1014b8ead5a4a8734cef815a65e23e9c9980cc9f7c0a2e814c23b38aba6a', 'src/threadrom/engineering_response_quality.py': 'c1855c04f7a636350482620e1a1ed05b9d1bda740305824d1720110a6b690382', 'src/threadrom/engineering_response_screening.py': '60d04eb47b8fbd9f35cb53afc0c85569694bebc7cdde053d1dd93811f82d2ba5', 'src/threadrom/engineering_response_selection.py': 'a34c9aa4e05e45f21c133371446f7113e1d7fb4c0922771cbdaae12d4bb026d8', 'src/threadrom/engineering_response_trajectory.py': '6287354321978347fd59134de8413b9e173bea731ec89f99d7118a2876d4efa3', 'src/threadrom/engineering_screened_assessment.py': 'c1bedfa7192a21548553cdfc326b44116ff5fd6e1cb2d1704bcbc499aab50b5e', 'tests/unit/test_e3_excluded_r01_review.py': '378b250310b3ecb2571ee5b760d2cd26652f05c8e21e9260d2505a0e02e2c3a0', 'tests/unit/test_engineering_assessment.py': '19528e6e17a56a6c8740d0335e8590fdc6eaed63c9dbb0014fd9493fa5a59a96', 'tests/unit/test_engineering_owner_response_extraction.py': '8a66b90e308ef9f76a7e5578e071774a6403c1617aa502a57501db6f4734e83c', 'tests/unit/test_engineering_portable.py': '0e7ec70dcc01fecfc190fe0c825c7d87a21c73b7a8f680120b1820209298037c', 'tests/unit/test_engineering_prediction_boundary.py': '81aa3f2da881f233d4a98b37819b1bfb2bed503eaca4f7a8b8db17ccda554db9', 'tests/unit/test_engineering_query.py': '760451c230f92485ad1b34372bec84194bb7099989fe7019472aca4c54351f3d', 'tests/unit/test_engineering_response_canonical.py': 'fac6fd7695c2d538c6fff5aa58f17e2ace324b9a223b7d61e7902baddd09a21c', 'tests/unit/test_engineering_response_growth.py': '3979cfdc6e5fe1f1d343c10f6b65720876f2bf3f687c6e730eb420f43c69e704', 'tests/unit/test_engineering_response_history.py': '0babbe8ca6f9bd7798549b9b494ace79d53bba82190485f36d08fe9b4ac4815c', 'tests/unit/test_engineering_response_lifecycle.py': '0c3ced98d1795915b34b60c0effc2af5d7982f709420a240c20742b9b8c838ad', 'tests/unit/test_engineering_response_model.py': '136fa8a918272adcf30e7bc96f486615d7533a6a6e7c66db0e1460360f387c9a', 'tests/unit/test_engineering_response_population.py': 'd10ba413101680e118f6f6512a83e90b364b115be6aefd0803da3309931cf705', 'tests/unit/test_engineering_response_quality.py': 'ce73a397253bdd65c17a207a69294948a109ed9f2aba40b6b94edd376ec065bc', 'tests/unit/test_engineering_response_screening.py': 'ad84df6280b50d5fa03fc9193dbed1d1e31f87309f7bbc2c4a8745488ef67c96', 'tests/unit/test_engineering_response_selection.py': '497f297fe067680f63123896c5ae88d4327ac304d51655cc11873983b44443ff', 'tests/unit/test_engineering_response_trajectory.py': '81fd29158a70c1f7d7d90cf66773c192a9f57a23a71855fe30c00bcf8c61b8cd', 'tests/unit/test_engineering_screened_assessment.py': '7a5b818c0a0d206edb5c714ada5aed73d44f097ee5f9a9dda8c5ee1e5039d4c9'}

def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])

def require(ok,message):
    if not ok: raise RuntimeError(message)

def verified_head(root, *, base=BASE, pins=None):
    root=Path(root).resolve(strict=True)
    pins=PINS if pins is None else pins
    require(Path(git(root,'rev-parse','--show-toplevel').decode().strip()).resolve()==root,'Expected repository root')
    head=git(root,'rev-parse','HEAD').decode().strip()
    require(subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',base,head],capture_output=True).returncode==0,'Unreviewed source ancestry')
    require(not git(root,'diff','HEAD','--name-only','-z'),'Tracked changes present')
    for rel,expected in pins.items():
        p=root/rel
        require(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked source: '+rel)
        raw=p.read_bytes();blob=git(root,'cat-file','blob',head+':'+rel)
        require(hashlib.sha256(blob).hexdigest()==expected,'Committed source drift: '+rel)
        require(raw==blob or raw.replace(b'\r\n',b'\n')==blob,'Worktree source drift: '+rel)
    require(git(root,'rev-parse','HEAD').decode().strip()==head and not git(root,'diff','HEAD','--name-only','-z'),'Git state changed')
    return head

def main():
    # The original CLI keeps every existing evidence and request check. Only its
    # expected source checkpoint is rebound for this explicitly verified process.
    import argparse
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--root',required=True,type=Path)
    a,_=p.parse_known_args();root=a.root.resolve(strict=True)
    require(Path(__file__).resolve().parent==root/'scripts','Launcher origin mismatch')
    head=verified_head(root)
    import threadrom_e3_query as Q
    require(Path(Q.__file__).resolve()==root/'scripts/threadrom_e3_query.py','Query module origin mismatch')
    require(Q.HEAD==BASE,'Unexpected original CLI contract')
    original=Q.open_sessions
    def guarded(*args,**kwargs):
        require(verified_head(root)==head,'Source checkpoint changed before session')
        result=original(*args,**kwargs)
        verify=result[-1]
        def stable():
            require(git(root,'rev-parse','HEAD').decode().strip()==head,'Source checkpoint changed during session')
            verify()
        return (*result[:-1],stable)
    Q.HEAD=head;Q.open_sessions=guarded
    try:Q.main()
    finally:Q.HEAD=BASE;Q.open_sessions=original

if __name__=='__main__':main()
