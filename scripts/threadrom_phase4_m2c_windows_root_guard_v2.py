from pathlib import Path
import hashlib
import os

root = Path.cwd()
target = root / "src/threadrom/rom_core/source_lineage.py"
archive = root / "docs/phase4/M2C_SOURCE_LINEAGE_V1_BACKUP.py.txt"
note = root / "docs/phase4/M2C_WINDOWS_PATH_GUARD_V2.md"
old_sha = "b990aa95d01f9a665a37b04ef3e8ee9f5fc4a36700c227c1c226956021f5f793"
new_sha = "56594995b6a1eb7c2e1e9003c30f3d9127c92cf3c505b7cff9b81a3e1986d8e1"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(ok, reason):
    if not ok:
        raise RuntimeError("STOP: " + reason)

old = '''def confined(root: Path, relative: str) -> Path:
    require(type(relative) is str and relative and "\\\\" not in relative,
            "only repository-relative POSIX paths allowed")
    p = Path(relative)
    require(not p.is_absolute() and not any(v in (".", "..") for v in p.parts),
            "absolute/traversal path refused")
    rr = root.resolve(strict=True)
    pp = (rr / p).resolve(strict=True)
    require(pp.is_relative_to(rr) and pp.is_file(), "file outside repository or missing")
    return pp
'''

new = '''def confined(root: Path, relative: str) -> Path:
    require(type(relative) is str and relative and "\\\\" not in relative,
            "only repository-relative POSIX paths allowed")
    p = Path(relative)
    # Windows treats rooted paths without drives as non-absolute: reject anchors.
    require(not p.anchor and not any(v in (".", "..") for v in p.parts),
            "absolute/traversal path refused")
    try:
        rr = root.resolve(strict=True)
        pp = (rr / p).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SourceLineageError("STOP: repository source path cannot be resolved") from exc
    require(pp.is_relative_to(rr) and pp.is_file(), "file outside repository or missing")
    return pp
'''

require(target.is_file(), "M2C module absent")
current = target.read_bytes()
require(sha(current) in (old_sha, new_sha), "Unexpected source_lineage.py SHA; refusing blind patch")

if sha(current) == old_sha:
    text = current.decode("utf-8")
    require(text.count(old) == 1, "Expected exact confined() implementation not found uniquely")
    updated = text.replace(old, new, 1).encode("utf-8")
    require(sha(updated) == new_sha, "Replacement digest mismatch")
else:
    updated = current

require(archive.parent.is_dir(), "Expected docs/phase4 folder missing")
if archive.exists():
    require(archive.is_file() and sha(archive.read_bytes()) == old_sha,
            "Original archive differs")
else:
    require(sha(current) == old_sha, "Patched module exists but original archive is missing")

note_content = f"""# ThreadROM M2C — Windows rooted-path guard V2

Scope: source-path validation only; no FEM, certification, dataset admission or training.

- Original M2C module SHA256: `{old_sha}`
- Patched M2C module SHA256: `{new_sha}`
- Original source retained as: `{archive.relative_to(root).as_posix()}`
- V2 rejects any rooted/drive-anchored path before joining to repository.
- V2 maps failed strict path resolution to `SourceLineageError` (fail closed).
- Existing symlink escape and file-existence validation remain active.
- V1 installer remains immutable; V2 supersedes its source_lineage.py hash.
""".encode("utf-8")
if note.exists():
    require(note.read_bytes() == note_content, "Existing V2 change record differs")

if sha(current) == old_sha:
    if not archive.exists():
        with archive.open("xb") as f:
            f.write(current)
    require(sha(archive.read_bytes()) == old_sha, "Backup verification failed")
    temp = target.with_name(target.name + ".m2c_v2.pending")
    require(not temp.exists(), "Stale temporary patch file exists; inspect before proceeding")
    with temp.open("xb") as f:
        f.write(updated)
    require(sha(temp.read_bytes()) == new_sha, "Staged patch verification failed")
    os.replace(temp, target)
    print("PATCHED: Windows-robust confined() in original import location")
else:
    print("PASS: Identical V2 code already installed")

require(sha(target.read_bytes()) == new_sha, "Final source code SHA mismatch")
if not note.exists():
    with note.open("xb") as f:
        f.write(note_content)
print("PASS: M2C V1 original archived and V2 change recorded")
print("V2 source SHA256:", new_sha)
print("No FEM/FRD read, solver launch, admission or training")
