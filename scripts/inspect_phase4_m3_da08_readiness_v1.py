"""Execute pinned M3A numerical-readiness review; write only a non-authorizing packet."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
from threadrom.rom_v1.member_shortening_da08_readiness import (
    build_readiness, canonical_json_bytes,
)

ROOT=Path(os.environ.get("THREADROM_ROOT", r"D:\ThreadROM"))
OUT=ROOT/"docs/phase4/M3A_DA08_CERTIFICATION_READINESS_v1.json"


def main():
    print("="*86)
    print("THREADROM PHASE4 / M3A / FROZEN DA08 DIRECT NUMERICAL READINESS")
    print("19 SENTINELS / 11 COHORTS - NO CERTIFICATES - NO TRAINING - NO SOLVER")
    print("="*86)
    report=build_readiness(ROOT)
    raw=canonical_json_bytes(report)
    digest=hashlib.sha256(raw).hexdigest()
    side=OUT.with_suffix(".json.sha256")
    if OUT.exists() or side.exists():
        if not (OUT.is_file() and side.is_file() and OUT.read_bytes()==raw and
                side.read_text(encoding="ascii").strip()==f"{digest}  {OUT.name}"):
            raise RuntimeError("STOP: Existing M3A readiness record differs; no overwrite permitted")
        print("PASS: identical write-once readiness report verified")
    else:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        # No updates to Phase3 evidence or dataset/ROM stores.
        with OUT.open("xb") as output:output.write(raw)
        with side.open("xb") as output:output.write(f"{digest}  {OUT.name}\n".encode("ascii"))
        if hashlib.sha256(OUT.read_bytes()).hexdigest()!=digest:
            raise RuntimeError("STOP: M3A readback SHA mismatch")
        print("PASS: non-authorizing readiness report created")
    for c in report["cohorts"]:
        print(f"C{c['cohort_number']:02d}: {c['frozen_review_disposition']:<40} | {c['formal_review_readiness']} | sentinels {c['selected_sentinel_ordinals']}")
    print("Review-ready ordinals:",report["certification_review_candidate_ordinals"])
    print("Sentinels:",report["sentinel_count"],"Cohorts:",report["cohort_count"])
    print("Report:",OUT.relative_to(ROOT))
    print("SHA256:",digest)
    print("FORMAL DA08 CERTIFICATES ISSUED: 0")
    print("COHORT TRANSFER / DATA ADMISSION / TRAINING: BLOCKED")
    print("M3A FROZEN NUMERICAL READINESS COMPLETE")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
