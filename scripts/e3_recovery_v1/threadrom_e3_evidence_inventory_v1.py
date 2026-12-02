"""Read-only output-schema inventory of the accepted R01 case, not a result extractor.
No protected historical source access, no FEM, no training, no artifact writes.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

HEAD = '937b9cef93ee3b4c17e4a777187f037ed1c09d6b'
CASE = '1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c'
RUN = 'trm_fem_ea59afc5f6c8_cal_02'
BASE = Path('simulations/staging/phase3_diversified_doe/TRM-OWNER-R01/W01')
COMPLETION_SHA = 'c94869f73184b685bddffde5dee901049dbcbdcfb8f3ad7dc2f57c784611cb45'
CERT_SHA = 'd0fe38ee2658c524ddd75b5bc336fa26e25e55d789ea515e99528f32fc902930'
RUN_DIR = BASE / 'solver_preparation' / 'trm_fem_ea59afc5f6c8' / RUN
CERT = RUN_DIR / 'diversified_governed_physics_certificate.json'
FLOAT = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?'
STA_RE = re.compile(r'^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(' + FLOAT + r')\s+(' + FLOAT + r')\s+(' + FLOAT + r')\s*$')
OUTPUT_CARDS = {'NODE FILE', 'EL FILE', 'CONTACT FILE', 'NODE PRINT', 'EL PRINT', 'CONTACT PRINT'}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def checked(root, relative):
    need(not relative.is_absolute() and '..' not in relative.parts, 'Unsafe path')
    p = root
    for part in relative.parts:
        p = p / part
        need(not p.is_symlink() and not getattr(p, 'is_junction', lambda: False)(), f'Linked path: {p}')
    need(p.is_file(), f'Missing file: {p}')
    return p


def pinned_bytes(p, pin):
    raw = p.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == pin, f'SHA mismatch: {p.name}')
    return raw


def deck_schema(stream):
    h = hashlib.sha256()
    cards = Counter()
    card = None
    fields = []
    def finish():
        if card is not None:
            cards[(card, tuple(fields))] += 1
    for raw in stream:
        h.update(raw)
        line = raw.strip()
        if not line or line.startswith(b'**'):
            continue
        if line.startswith(b'*'):
            finish()
            keyword = line[1:].split(b',', 1)[0].decode('ascii', errors='replace').upper().strip()
            card = line.decode('ascii', errors='replace') if keyword in OUTPUT_CARDS else None
            fields = []
        elif card is not None:
            fields.append(line.decode('ascii', errors='replace'))
    finish()
    return h.hexdigest(), [{'keyword': k[0], 'variables': list(k[1]), 'occurrences': n} for k, n in sorted(cards.items())]


def frd_schema(stream, accepted):
    """Scan ASCII result headers only; digest every byte including numeric rows."""
    h = hashlib.sha256()
    records = defaultdict(list)
    active = None
    context = None
    time_seen = False
    for raw in stream:
        h.update(raw)
        if raw.startswith(b'    1PSTEP'):
            need(active is None, 'Unterminated FRD dataset before PSTEP')
            tokens = raw.split()
            need(len(tokens) >= 4 and tokens[0] == b'1PSTEP', 'Invalid PSTEP')
            seq, inc, step = map(int, tokens[-3:])
            need(min(seq, inc, step) > 0, 'Nonpositive PSTEP identity')
            context = (seq, step, inc)
            time_seen = False
        elif raw.startswith(b'  100CL'):
            time_seen = True
        elif raw.startswith(b' -4'):
            need(active is None and context is not None and time_seen, 'Unexpected FRD dataset header')
            tokens = raw.split()
            need(len(tokens) >= 3, 'Malformed FRD dataset header')
            active = [tokens[1].decode('ascii'), int(tokens[2]), []]
        elif raw.startswith(b' -5') and active is not None:
            tokens = raw.split()
            need(len(tokens) >= 2, 'Malformed component descriptor')
            active[2].append(tokens[1].decode('ascii'))
        elif raw.startswith(b' -3') and active is not None:
            name, declared, components = active
            seq, step, inc = context
            records[(name, declared, tuple(components))].append((seq, step, inc))
            active = None
    need(active is None, 'Unterminated final FRD dataset')
    need(records, 'No ASCII FRD result datasets found')
    out = []
    for (name, declared, components), ids in sorted(records.items()):
        pairs = {(step, inc) for _, step, inc in ids}
        out.append({'dataset': name, 'declared_components': declared, 'descriptors': list(components),
                    'complete_blocks': len(ids), 'distinct_step_increment_pairs': len(pairs),
                    'accepted_pairs_present': len(pairs & accepted),
                    'accepted_pairs_missing': [list(p) for p in sorted(accepted-pairs)],
                    'other_pairs': [list(p) for p in sorted(pairs-accepted)],
                    'descriptor_count_matches_header': declared == len(components)})
    return h.hexdigest(), out


def accepted_pairs(raw):
    rows = [m.groups() for line in raw.decode('ascii').splitlines() if (m := STA_RE.fullmatch(line))]
    pairs = {(int(r[0]), int(r[1])) for r in rows}
    need(len(rows) == len(pairs) == 20, 'Expected 20 distinct accepted increments')
    return pairs


def git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args])


def audit(root):
    root = root.absolute()
    need(root.is_dir() and not root.is_symlink() and not getattr(root, 'is_junction', lambda: False)(), 'Invalid repository root')
    need(git(root, 'rev-parse', 'HEAD').decode().strip() == HEAD, 'Unexpected checkpoint')
    need(not git(root, 'status', '--porcelain', '--untracked-files=no'), 'Tracked worktree not clean')
    tracked = [p.decode('utf-8', errors='replace') for p in git(root, 'ls-files', '-z').split(b'\0') if p]
    print('=== TRACKED SOURCE INVENTORY ===', flush=True)
    groups = Counter('/'.join(p.split('/')[:3]) if p.startswith('src/threadrom/') and len(p.split('/'))>3 else p.split('/')[0] for p in tracked)
    print(json.dumps({'head': HEAD, 'tracked_paths':len(tracked), 'groups':dict(sorted(groups.items()))}, sort_keys=True), flush=True)
    completion = json.loads(pinned_bytes(checked(root, BASE/'owner_research_completion.json'), COMPLETION_SHA))
    need(completion['case_hash'] == CASE and completion['accepted_run_id'] == RUN and completion['certificate_sha256'] == CERT_SHA and completion['certificate_relative_path'] == CERT.as_posix(), 'Completion binding mismatch')
    need(completion['status'] == 'OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED' and completion['formal_numerical_qualification'] is False and completion['training_authorized'] is False, 'Unexpected research scope')
    cert = json.loads(pinned_bytes(checked(root, CERT), CERT_SHA))
    need(cert['case_hash'] == CASE and cert['run_id'] == RUN and cert['assessment']['full_physics_passed'] is True, 'Certificate binding mismatch')
    pins = cert['artifact_sha256']
    paths = {k: checked(root, RUN_DIR/(RUN+ext)) for k,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]}
    sizes = {k:p.stat().st_size for k,p in paths.items()}
    print('=== PINNED OWNER R01 OUTPUT INVENTORY ===', flush=True)
    print('Artifact sizes (bytes):', json.dumps(sizes), flush=True)
    pairs = accepted_pairs(pinned_bytes(paths['sta'], pins['sta']))
    with paths['input_deck'].open('rb') as f:
        digest, cards = deck_schema(f)
    need(digest == pins['input_deck'], 'Deck SHA mismatch')
    print('PASS: deck and accepted increment metadata verified.', flush=True)
    print('Scanning the accepted FRD stream; no numeric fields retained.', flush=True)
    with paths['frd'].open('rb', buffering=4*1024*1024) as f:
        digest, fields = frd_schema(f, pairs)
    need(digest == pins['frd'], 'FRD SHA mismatch')
    need(all(p.stat().st_size==sizes[k] for k,p in paths.items()), 'Artifact size changed during audit')
    need(not git(root, 'status', '--porcelain', '--untracked-files=no'), 'Tracked worktree changed during audit')
    out = {'status':'OWNER_R01_OUTPUT_SCHEMA_INVENTORIED', 'case_hash':CASE, 'run_id':RUN,
           'accepted_increment_count':len(pairs), 'verified_artifact_sha256':{k:pins[k] for k in paths},
           'requested_output_cards':cards, 'frd_result_headers':fields,
           'scope':'ASCII output inventory only; no tensor or nodal-value extraction; no historical case access',
           'formal_numerical_qualification':False, 'training_authorized':False}
    print('RECEIPT_JSON:', json.dumps(out, sort_keys=True, allow_nan=False))
    print('READ ONLY / NO SOLVER / NO TRAINING / NO DELETION')


def self_test():
    deck=b'*NODE FILE\nU, RF\n** comment\n*EL FILE\nS, E\n*NODE FILE\nU, RF\n*END STEP\n'
    digest,cards=deck_schema(io.BytesIO(deck))
    assert digest==hashlib.sha256(deck).hexdigest()
    assert next(c for c in cards if c['keyword']=='*NODE FILE')['occurrences']==2
    frd=b'    1PSTEP 1 1 1\n  100CL  1\n -4 STRESS 2\n -5 SXX\n -5 SYY\n -1 1234\n -3\n    1PSTEP 2 1 2\n  100CL  1\n -4 STRESS 2\n -5 SXX\n -5 SYY\n -3\n'
    digest,fields=frd_schema(io.BytesIO(frd),{(1,1),(2,1)})
    assert digest==hashlib.sha256(frd).hexdigest()
    assert fields[0]['complete_blocks']==2 and fields[0]['accepted_pairs_present']==2
    _,fields=frd_schema(io.BytesIO(frd),{(1,1),(2,1),(3,1)})
    assert fields[0]['accepted_pairs_missing']==[[3,1]]
    try:
        frd_schema(io.BytesIO(frd[:-4]),{(1,1)})
    except RuntimeError:
        pass
    else:
        raise AssertionError('Truncated FRD accepted')
    raw='\n'.join(f'{i} 1 1 6 {i/20} 0.05 0.05' for i in range(1,21)).encode()
    assert len(accepted_pairs(raw))==20
    print('PASS: synthetic deck, FRD header, missing-increment, truncation and STA checks.')


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path)
    p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    if a.self_test:
        self_test()
    else:
        need(a.root is not None, '--root required')
        audit(a.root)
