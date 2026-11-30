"""Live M2C source provenance check; read only, non-authorizing."""
from __future__ import annotations
import sys
from pathlib import Path
from threadrom.rom_v1.member_shortening_source_lineage import load_m12_candidates


def main() -> int:
    root = Path(r"D:\ThreadROM")
    print("=" * 88)
    print("THREADROM PHASE 4 M2C - PIN ORIGINAL ENGINEERING SOURCES")
    print("NO FRD - NO SOLVER - NO CERTIFICATE - NO ADMISSION - NO TRAINING")
    print("=" * 88)
    records = load_m12_candidates(root)
    assert records and len({r.case_hash for r in records}) == len(records)
    for r in records:
        print(f"\nS{r.ordinal:02d} | {r.case_id}")
        print("  Source run   :", r.source_run_id)
        print("  Manifest SHA :", r.source_manifest_sha256)
        print("  Prepared SHA :", r.source_preparation_sha256)
        print("  Mesh SHA     :", r.source_mesh_sha256)
        print("  Mesh path SHA verified:", r.source_mesh_verified)
        print("  Explicit unit-value source leaves:", len(r.unit_source_paths))
        for path in r.unit_source_paths[:12]:
            print("   -", ".".join(path))
        if len(r.unit_source_paths) > 12:
            print("   - ... additional explicit source leaves")
        assert r.source_mesh_verified and not r.admitted and not r.training_authorized
    shared = len({r.source_mesh_sha256 for r in records}) < len(records)
    print("\nShared source-mesh identity detected:", shared)
    print("All original source-run, manifest, preparation and mesh identities bound")
    print("Target/feature values extracted for training: ZERO")
    print("DA08 certification / DA01-DA12 dataset admission: NOT AUTHORIZED")
    print("M2C ORIGINAL SOURCE PROVENANCE: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
