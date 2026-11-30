"""Inspect a non-deployable, internally-generated synthetic training run."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
from threadrom.rom_core.synthetic_training_sandbox import (
    STATUS, canonical, run_internal_synthetic_demo,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    ns = parser.parse_args()
    root = Path(ns.root).resolve(strict=True)
    expected = root / "src/threadrom/rom_core/synthetic_training_sandbox.py"
    if not expected.is_file():
        raise RuntimeError("STOP: sandbox source is absent")
    out = root / "docs/phase4/M5A_SYNTHETIC_TRAINING_SANDBOX_v1.json"
    side = out.with_suffix(".json.sha256")
    report = run_internal_synthetic_demo()
    if report["status"] != STATUS or report["model_deployable"] or report["training_authorized"]:
        raise RuntimeError("STOP: synthetic-only guard drift")
    raw = canonical(report)
    digest = hashlib.sha256(raw).hexdigest()
    if out.exists() or side.exists():
        if not (out.is_file() and side.is_file() and out.read_bytes() == raw and
                side.read_text(encoding="ascii").strip() == f"{digest}  {out.name}"):
            raise RuntimeError("STOP: write-once report conflict")
        print("PASS: Existing identical synthetic report verified")
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            stream.write(raw)
        with side.open("xb") as stream:
            stream.write(f"{digest}  {out.name}\n".encode("ascii"))
        print("PASS: write-once synthetic report created")
    print("=" * 78)
    print("THREADROM PHASE4 M5A / SYNTHETIC TRAINING SANDBOX")
    print("NO REAL FEM DATASET - NO CERTIFICATION - NO ROM DEPLOYMENT")
    print("=" * 78)
    print("Target:", report["target_id"])
    print("Synthetic samples:", sum(v["count"] for v in report["metrics"].values()))
    for name, metrics in report["metrics"].items():
        print(f"{name:>14}: {metrics['count']:3} rows | MAE={metrics['mae_mm']:.8f} mm | RMSE={metrics['rmse_mm']:.8f} mm")
    print("Leakage: NONE (disjoint synthetic case groups)")
    print("Scaler fitted: synthetic training partition only")
    print("Report:", out.relative_to(root))
    print("SHA256:", digest)
    print("CERTIFICATES: 0 | ADMISSION: 0 | REAL TRAINING: BLOCKED")
    print("M5A SYNTHETIC DEMONSTRATION VERIFIED")


if __name__ == "__main__":
    main()
