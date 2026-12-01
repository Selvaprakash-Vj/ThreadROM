"""Synthetic-only learning growth demo; no dataset or model file arguments."""
import argparse
import json
from threadrom.engineering_learning import run_synthetic_growth_demo
from threadrom.rom_v1.independent_release_ingress_v1 import train_from_real_release, ReleaseNotAuthorized


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.parse_args()
    r=run_synthetic_growth_demo()
    if r!=run_synthetic_growth_demo():
        raise RuntimeError('Synthetic deterministic replay failed')
    try:
        train_from_real_release(r)
    except ReleaseNotAuthorized:
        pass
    else:
        raise RuntimeError('Formal training ingress unexpectedly open')
    parent,candidate=r['parent'],r['candidate']
    print(json.dumps({
        'status':r['status'],'parent_rows':parent['content']['row_count'],
        'candidate_rows':candidate['content']['row_count'],'added_rows':r['added_rows'],
        'added_groups':r['added_groups'],'parent_model_sha256':parent['model_sha256'],
        'candidate_model_sha256':candidate['model_sha256'],
        'parent_dataset_sha256':parent['content']['dataset_sha256'],
        'candidate_dataset_sha256':candidate['content']['dataset_sha256'],
        'evaluation_sha256':r['evaluation_sha256'],'policy_sha256':r['policy_sha256'],
        'candidate_alpha':candidate['content']['model']['alpha'],'comparison':r['comparison'],
        'deterministic_replay':True,'real_fem_training_authorized':False,
        'promotion_authorized':False,'active_pointer_changed':False,
        'formal_training_boundary':'BLOCKED'},sort_keys=True,allow_nan=False))
    print('SYNTHETIC ONLY / NO FEM / NO PRIVATE DATA READ / NO MODEL OR DATASET WRITE')

if __name__=='__main__':
    main()
