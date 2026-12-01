"""Local private manifest publication; aggregate-only output."""
import argparse
import json
from pathlib import Path
import sys
from threadrom.engineering_dataset import publish_candidate_population
from threadrom.engineering_gateway import _require
from threadrom.rom_v1.independent_release_ingress_v1 import train_from_real_release, ReleaseNotAuthorized


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--registry-directory', type=Path, required=True)
    p.add_argument('--expected-atlas-sha256', required=True)
    p.add_argument('--expected-policy-sha256', required=True)
    p.add_argument('--owner-authorizes-private-manifest-write', action='store_true', required=True)
    a = p.parse_args()
    kw = dict(repo_root=a.root, registry_directory=a.registry_directory, expected_atlas_sha256=a.expected_atlas_sha256,
              expected_policy_sha256=a.expected_policy_sha256, owner_authorizes_private_manifest_write=a.owner_authorizes_private_manifest_write)
    first, existed = publish_candidate_population(**kw)
    second, replay = publish_candidate_population(**kw)
    _require(first == second and replay, 'Population replay mismatch')
    try:
        train_from_real_release(first)
    except ReleaseNotAuthorized:
        pass
    else:
        raise RuntimeError('Formal training boundary unexpectedly open')
    print(json.dumps({'snapshot_sha256':first.sha256, 'observation_count':first.observation_count,
          'geometry_group_count':first.geometry_group_count, 'registry_unique_count':first.registry_unique_count,
          'registry_not_in_current_population':first.registry_not_in_current_population,
          'gate_state_counts':dict(first.gate_state_counts), 'status':first.status,
          'already_published':existed, 'exact_replay':replay, 'training_authorized':False,
          'dataset_admission_authorized':False, 'partitions_assigned':False,
          'formal_training_boundary':'BLOCKED'}, sort_keys=True))
    print('PRIVATE MANIFEST ONLY / NO REGISTRY WRITE / NO FEM / NO MODEL FIT')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('STOP:', type(exc).__name__, file=sys.stderr)
        tb = exc.__traceback__
        root = Path(__file__).resolve().parent.parent
        while tb is not None:
            code = tb.tb_frame.f_code
            path = Path(code.co_filename).resolve()
            if path.is_relative_to(root):
                print(f'  {path.relative_to(root).as_posix()} | function={code.co_name} | line={tb.tb_lineno}', file=sys.stderr)
            tb = tb.tb_next
        sys.exit(1)
