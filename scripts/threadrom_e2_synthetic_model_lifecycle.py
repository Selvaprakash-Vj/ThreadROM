"""Create an isolated synthetic model registry and rehearse promotion and rollback."""
import argparse
import json
import tempfile
from pathlib import Path
from threadrom.engineering_model_lifecycle import SyntheticModelLifecycle
from threadrom.rom_v1.independent_release_ingress_v1 import train_from_real_release, ReleaseNotAuthorized


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--owner-authorizes-synthetic-sandbox-write',action='store_true',required=True)
    parser.parse_args()
    # Only a freshly allocated temporary directory. No user-supplied DB path.
    directory=Path(tempfile.mkdtemp(prefix='ThreadROM_Synthetic_Model_Lifecycle_'))
    s=SyntheticModelLifecycle(directory)
    before=s.initialize()
    promoted=s.switch(action='PROMOTE_SANDBOX', expected_model=s.parent, expected_revision=0,
                      authorize_synthetic_switch=True)
    reopened=SyntheticModelLifecycle(directory)
    if reopened.status()!=promoted: raise RuntimeError("Persisted promotion replay mismatch")
    try:
        reopened.switch(action='ROLLBACK_SANDBOX', expected_model=s.candidate, expected_revision=0,
                        authorize_synthetic_switch=True)
    except RuntimeError as exc:
        if str(exc)!='STALE_SANDBOX_POINTER': raise
    else: raise RuntimeError('Stale pointer not rejected')
    restored=reopened.switch(action='ROLLBACK_SANDBOX', expected_model=s.candidate, expected_revision=1,
                             authorize_synthetic_switch=True)
    if SyntheticModelLifecycle(directory).status()!=restored: raise RuntimeError("Persisted rollback replay mismatch")
    if restored['synthetic_active_model_sha256']!=before['synthetic_active_model_sha256']: raise RuntimeError('Parent restoration mismatch')
    try:
        train_from_real_release(s.result)
    except ReleaseNotAuthorized: pass
    else: raise RuntimeError('Formal training boundary open')
    print(json.dumps({'status':'SYNTHETIC_PROMOTION_AND_ROLLBACK_VERIFIED','initial':before,
                      'promoted':promoted,'restored':restored,'reopen_verified':True,
                      'stale_pointer_rejected':True,'formal_training_boundary':'BLOCKED',
                      'sandbox_database':str(s.path)},sort_keys=True))
    print('SYNTHETIC SANDBOX ONLY / NO FEM / NO PRIVATE DATA READ / NO PRODUCTION POINTER CHANGE')

if __name__=='__main__': main()
