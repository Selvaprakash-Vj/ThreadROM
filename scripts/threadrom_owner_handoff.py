"""Register a completed owner-research campaign and publish a private catalog pin."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from threadrom.engineering_owner_handoff import complete_owner_handoff


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--registry-directory', required=True, type=Path)
    p.add_argument('--campaign', required=True)
    p.add_argument('--wave', required=True)
    p.add_argument('--completion-sha', required=True)
    p.add_argument('--previous-catalog-sha256')
    p.add_argument('--owner-authorizes-private-write', required=True, action='store_true')
    p.add_argument('--owner-confirms-exclusive-window', required=True, action='store_true')
    a = p.parse_args()
    r = complete_owner_handoff(**vars(a))
    print('RECEIPT_JSON: '+json.dumps(asdict(r), sort_keys=True, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
