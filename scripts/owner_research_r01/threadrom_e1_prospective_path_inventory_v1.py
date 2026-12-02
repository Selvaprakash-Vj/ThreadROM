"""Read-only candidate-specific path inventory. No evidence contents opened."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

HEAD = 'e75e17c589ddedd4a0d83ff3e3201c22d7a49134'
REVIEW = 'c5ed427c8580abc90d22a6555e785870eccaaa49cb61fb7560ad66a0a878299f'
RUN_IDS = frozenset('trm_fem_'+x for x in (
    '86853fac7b22','ea59afc5f6c8','40c98cca0650','bd02f3acdd50',
    'a73fe7998a31','3a266491e3eb','76a4e08d0ee3','20dcf64ea30b',
    '5b235a907acc','0393a413b407','dedbd6c0b671','0c22a1f167af'))
PATTERN = re.compile(r'(?<![A-Za-z0-9])(?:'+ '|'.join(sorted(RUN_IDS)) + r')(?![A-Za-z0-9])', re.I)

def check(ok, message):
    if not ok: raise RuntimeError(message)

def linked(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st,'st_file_attributes',0)&0x400)

def safe_dir(path):
    for p in (path,*path.parents):
        s=p.lstat()
        check(not linked(s) and stat.S_ISDIR(s.st_mode),'Unsafe or unavailable directory')
    return path

def inventory(simulations):
    safe_dir(simulations)
    counts=Counter(); hits=set(); pending=[(simulations,False)]
    while pending:
        directory,in_scope=pending.pop()
        counts['directories_visited']+=1
        try:
            with os.scandir(directory) as entries:
                for e in entries:
                    try:
                        s=e.stat(follow_symlinks=False)
                    except OSError:
                        counts['unreadable_entries']+=1; continue
                    if linked(s):
                        counts['linked_entries_skipped']+=1; continue
                    match=PATTERN.search(e.name)
                    scoped=in_scope or bool(match)
                    if match:
                        hits.add(match.group(0).lower())
                        counts['matching_path_components']+=1
                    if stat.S_ISDIR(s.st_mode):
                        pending.append((Path(e.path),scoped))
                    elif stat.S_ISREG(s.st_mode):
                        if e.name.lower()=='fem_run_manifest.json':
                            counts['manifest_paths_seen']+=1
                            if scoped: counts['candidate_named_manifest_paths']+=1
                    else:
                        counts['special_entries_skipped']+=1
        except OSError:
            counts['unreadable_directories']+=1
    keys=('directories_visited','manifest_paths_seen','candidate_named_manifest_paths',
          'matching_path_components','unreadable_entries','unreadable_directories',
          'linked_entries_skipped','special_entries_skipped')
    result={k:counts[k] for k in keys}
    result.update({'candidate_run_identity_count':len(RUN_IDS),
        'matching_candidate_identity_count':len(hits),
        'status':('CANDIDATE_PATH_MATCH_REVIEW_REQUIRED' if hits else
                  'NO_CANDIDATE_PATH_MATCH_IN_SCANNED_SCOPE'),
        'scan_has_exclusions':bool(sum(counts[k] for k in keys[4:])),
        'manifest_contents_read':0,'physical_equivalence_search_complete':False,
        'evidence_search_complete':False,'independent_clearance_issued':False,
        'solver_launch_authorized':False,'training_authorized':False})
    return result

def verify_checkpoint(root):
    def git(*args): return subprocess.check_output(['git','-C',str(root),*args])
    check(git('rev-parse','HEAD').decode().strip()==HEAD,'Checkpoint mismatch')
    check(not git('status','--porcelain','--untracked-files=no').strip(),'Tracked changes detected')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--registry-directory',required=True,type=Path)
    a=p.parse_args();root=a.root.absolute();safe_dir(root)
    private=a.registry_directory.absolute();safe_dir(private)
    check(not private.is_relative_to(root),'Private directory must be outside repository')
    proposal=private/f'prospective_case_review_{REVIEW}.json'
    s=proposal.lstat();check(not linked(s) and stat.S_ISREG(s.st_mode),'Unsafe proposal path')
    check(hashlib.sha256(proposal.read_bytes()).hexdigest()==REVIEW,'Proposal identity mismatch')
    verify_checkpoint(root)
    result=inventory(root/'simulations')
    verify_checkpoint(root)
    check(hashlib.sha256(proposal.read_bytes()).hexdigest()==REVIEW,'Proposal changed')
    print('RECEIPT_JSON: '+json.dumps(result,sort_keys=True))
    print('PATH INVENTORY ONLY / NO MANIFEST CONTENTS / NO HOLDOUT QUERY / NO SOLVER / NO TRAINING')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr);sys.exit(1)
