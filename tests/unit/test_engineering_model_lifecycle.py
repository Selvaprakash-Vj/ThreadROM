import copy
import sqlite3
import pytest
from threadrom import engineering_model_lifecycle as L

@pytest.fixture
def store(tmp_path):
    s=L.SyntheticModelLifecycle(tmp_path)
    s.initialize()
    return s


def switch(s,action,model,revision,auth=True):
    return s.switch(action=action,expected_model=model,expected_revision=revision,authorize_synthetic_switch=auth)


def test_persist_promote_reopen_rollback(store):
    s=store; a=s.status()
    b=switch(s,'PROMOTE_SANDBOX',s.parent,0)
    assert b['synthetic_active_model_sha256']==s.candidate
    reopened=L.SyntheticModelLifecycle(s.path.parent)
    assert reopened.status()==b
    c=switch(reopened,'ROLLBACK_SANDBOX',s.candidate,1)
    assert c['synthetic_active_model_sha256']==s.parent and c['revision']==2
    assert c['model_count']==2 and c['event_count']==3
    assert not c['production_pointer_changed'] and not c['production_promotion_authorized']
    assert L.SyntheticModelLifecycle(s.path.parent).status()==c
    assert a['event_head_sha256']!=c['event_head_sha256']


def test_stale_generation_even_after_rollback(store):
    s=store; switch(s,'PROMOTE_SANDBOX',s.parent,0); switch(s,'ROLLBACK_SANDBOX',s.candidate,1)
    with pytest.raises(RuntimeError,match='STALE_SANDBOX_POINTER'): switch(s,'PROMOTE_SANDBOX',s.parent,0)
    assert s.status()['revision']==2


def test_unauthorized_and_wrong_action(store):
    s=store; a=s.status()
    with pytest.raises(RuntimeError,match='NOT_AUTHORIZED'): switch(s,'PROMOTE_SANDBOX',s.parent,0,False)
    with pytest.raises(RuntimeError,match='INVALID_ROLLBACK'): switch(s,'ROLLBACK_SANDBOX',s.parent,0)
    with pytest.raises(RuntimeError,match='INVALID_SYNTHETIC_ACTION'): switch(s,'DELETE',s.parent,0)
    assert s.status()==a


def test_failed_comparison_retains_baseline(tmp_path,monkeypatch):
    r=L.run_synthetic_growth_demo(); r['comparison']['reasons']=['BASELINE_COVERAGE_LOST']
    r['comparison']['lost_coverage']=1; r['comparison']['disposition']='RETAIN_SYNTHETIC_BASELINE'
    monkeypatch.setattr(L,'run_synthetic_growth_demo',lambda:copy.deepcopy(r))
    s=L.SyntheticModelLifecycle(tmp_path); a=s.initialize()
    with pytest.raises(RuntimeError,match='NOT_ELIGIBLE'): switch(s,'PROMOTE_SANDBOX',s.parent,0)
    assert s.status()==a


def test_atomic_failure_rolls_back(store,monkeypatch):
    s=store; a=s.status()
    def fail(*args): raise RuntimeError('injected failure after pointer update')
    monkeypatch.setattr(s,'_append',fail)
    with pytest.raises(RuntimeError,match='injected failure'): switch(s,'PROMOTE_SANDBOX',s.parent,0)
    assert s.status()==a


@pytest.mark.parametrize('sql,error',[
    ("UPDATE models SET payload=X'00'",'MODEL_ARTIFACT_DRIFT'),
    ("UPDATE evaluation SET payload=X'00'",'EVALUATION_RECEIPT_DRIFT'),
    ("UPDATE events SET digest='bad'",'EVENT_HISTORY_DRIFT'),
    ('UPDATE pointer SET revision=7','POINTER_HISTORY_DRIFT'),
    ('CREATE TABLE unexpected (x INTEGER)','SANDBOX_SCHEMA_DRIFT'),
])
def test_corruption_rejected(store,sql,error):
    with sqlite3.connect(store.path) as c: c.execute(sql)
    with pytest.raises(RuntimeError,match=error): store.status()


def test_no_overwrite_and_foreign_db(tmp_path):
    s=L.SyntheticModelLifecycle(tmp_path)
    with sqlite3.connect(s.path) as c: c.execute('CREATE TABLE unrelated (x INTEGER)')
    before=s.path.read_bytes()
    with pytest.raises(FileExistsError): s.initialize()
    with pytest.raises(RuntimeError,match='FOREIGN_SANDBOX_DATABASE'): s.status()
    assert s.path.read_bytes()==before


def test_uninitialized_does_not_create(tmp_path):
    s=L.SyntheticModelLifecycle(tmp_path)
    with pytest.raises(FileNotFoundError): s.status()
    assert not s.path.exists()
