import hashlib, subprocess, importlib.util
from pathlib import Path
import pytest
spec=importlib.util.spec_from_file_location('e3_engineering_launcher',Path(__file__).resolve().parents[2]/'scripts/threadrom_engineering.py')
L=importlib.util.module_from_spec(spec);spec.loader.exec_module(L)
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a]).decode().strip()
@pytest.fixture
def repo(tmp_path):
    git(tmp_path,'init');git(tmp_path,'config','user.name','QA');git(tmp_path,'config','user.email','qa@example.invalid');git(tmp_path,'config','core.autocrlf','false');git(tmp_path,'config','commit.gpgsign','false')
    f=tmp_path/'source.py';f.write_bytes(b'pass\n');git(tmp_path,'add','source.py');git(tmp_path,'commit','-m','base');base=git(tmp_path,'rev-parse','HEAD');pins={'source.py':hashlib.sha256(f.read_bytes()).hexdigest()};return tmp_path,base,pins

def test_compatible_successor(repo):
    r,b,p=repo;git(r,'commit','--allow-empty','-m','successor');assert L.verified_head(r,base=b,pins=p)==git(r,'rev-parse','HEAD')
def test_worktree_drift(repo):
    r,b,p=repo;(r/'source.py').write_bytes(b'changed\n')
    with pytest.raises(RuntimeError,match='Tracked changes'):L.verified_head(r,base=b,pins=p)
def test_committed_drift(repo):
    r,b,p=repo;(r/'source.py').write_bytes(b'changed\n');git(r,'add','source.py');git(r,'commit','-m','drift')
    with pytest.raises(RuntimeError,match='Committed source drift'):L.verified_head(r,base=b,pins=p)
def test_unrelated_base(repo):
    r,b,p=repo
    with pytest.raises(RuntimeError,match='ancestry'):L.verified_head(r,base='0'*40,pins=p)
