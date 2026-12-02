"""Numerical candidate comparison and consent boundaries, synthetic fixtures."""
import copy
import pytest
from threadrom import engineering_learning as L
from threadrom import engineering_research_challenger as c


def test_group_disjoint_growth_and_replay():
    base=L._fixture_rows(range(16));new=L._fixture_rows((16,))
    r=c.compare_new_evidence(base,new)
    assert r==c.compare_new_evidence(base[::-1],new[::-1])
    assert r['baseline_rows']==32 and r['candidate_rows']==34 and r['new_geometry_groups']==1
    assert len(r['folds'])==16 and all(f['additional_training_rows']==2 for f in r['folds'])
    assert not r['new_case_used_as_evaluation'] and not r['promotion_authorized']


def test_shared_geometry_excluded_from_evaluation_fold():
    base=L._fixture_rows(range(16));new=copy.deepcopy(base[:1]);new[0]['id']='new-load'
    new[0]['inputs']['target_preload_n']+=99
    g=L.features(new[0]['inputs'])[3];r=c.compare_new_evidence(base,new)
    f=next(f for f in r['folds'] if f['evaluation_group']==g)
    assert f['additional_training_rows']==0 and f['base_fit_sha256']==f['candidate_fit_sha256']
    assert r['new_geometry_groups']==0 and r['new_rows']==1
    assert all(f['additional_training_rows']==1 for f in r['folds'] if f['evaluation_group']!=g)


def test_duplicate_compact_input_and_id_blocked():
    base=L._fixture_rows(range(16));new=copy.deepcopy(base[:1]);new[0]['id']='new-alias'
    with pytest.raises(RuntimeError,match='Duplicate compact'):c.compare_new_evidence(base,new)
    with pytest.raises(RuntimeError,match='DUPLICATE_ROW'):c.compare_new_evidence(base,base[:1])


def test_no_leakage_from_held_out_truth():
    base=L._fixture_rows(range(16));new=L._fixture_rows((16,));r=c.compare_new_evidence(base,new)
    g=r['folds'][0]['evaluation_group'];altered=copy.deepcopy(base)
    for a in altered:
        if L.features(a['inputs'])[3]==g:a['target_mm']*=2
    q=c.compare_new_evidence(altered,new)
    assert q['folds'][0]==r['folds'][0]


@pytest.mark.parametrize('flag',['owner_authorizes_physics_only_exploratory_fit','owner_accepts_unqualified_numerics_and_incomplete_equivalence','owner_authorizes_private_write','owner_confirms_exclusive_window'])
def test_separate_authorization_required(flag):
    args=dict(root=None,registry_directory=None,cases=(),expected_catalog_sha256=None,expected_successor_sha256=None,
              owner_authorizes_physics_only_exploratory_fit=True,owner_accepts_unqualified_numerics_and_incomplete_equivalence=True,
              owner_authorizes_private_write=True,owner_confirms_exclusive_window=True)
    args[flag]=False
    with pytest.raises(RuntimeError,match='Explicit separate'):c.run_owner_challenger(**args)

# Real certificate recovery, gateway and private publication; synthetic historical
# baseline and supported-domain authority used to isolate the integration.
from test_owner_research_evidence import evidence
from test_owner_evidence_gateway import query


def test_research_challenger_private_replay(query,evidence,monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    import shutil
    from threadrom.engineering_owner_handoff import complete_owner_handoff
    kw,*_=evidence;q,path,*_=query
    root=kw['root'];directory=kw['registry_directory']
    handoff=complete_owner_handoff(**kw,owner_confirms_exclusive_window=True)
    adapter=root/'src/threadrom/engineering_research_challenger.py';adapter.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(Path(c.__file__),adapter);monkeypatch.setattr(c,'__file__',str(adapter))
    (root/'docs/phase4').mkdir(parents=True,exist_ok=True)
    lifecycle=root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json';lifecycle.write_bytes(b'protected active model')
    db=directory/'observations_v1.sqlite3';db.write_bytes(b'protected observations')
    old=L._fixture_rows(range(16));n=SimpleNamespace(ATLAS='atlas',POLICY='policy',DOMAIN='domain',
        PINS={'atlas':q['expected_atlas_sha256'],'policy':q['expected_policy_sha256']},compact=lambda x:{k:x[k] for k in L.FIELDS},load=lambda *a:{})
    monkeypatch.setattr(c,'_baseline',lambda root:(old,n,{}))
    monkeypatch.setattr(c,'evaluate_rom_case_applicability',lambda **k:SimpleNamespace(passed=True))
    args=dict(root=root,registry_directory=directory,
        cases=(c.OwnerCaseRef(q['case'],kw['campaign'],kw['wave'],kw['completion_sha']),),
        expected_catalog_sha256=handoff.catalog_sha256,expected_successor_sha256=q['expected_successor_sha256'],
        owner_authorizes_physics_only_exploratory_fit=True,owner_accepts_unqualified_numerics_and_incomplete_equivalence=True,
        owner_authorizes_private_write=True,owner_confirms_exclusive_window=True)
    first=c.run_owner_challenger(**args);second=c.run_owner_challenger(**args)
    assert first['challenger_sha256']==second['challenger_sha256'] and second['candidate_replay']
    assert first['review']['new_rows']==1 and first['review']['candidate_rows']==33
    assert not first['promotion_authorized'] and not first['formal_training_authorized']
    assert db.read_bytes()==b'protected observations' and lifecycle.read_bytes()==b'protected active model'
    assert c._sha(path)==handoff.evidence_sha256
    assert len(list(directory.glob('owner_research_challenger_*.json')))==1


def test_declared_source_pins_match_actual_repository_bytes():
    from pathlib import Path
    import re
    root = Path(c.__file__).resolve().parents[2]
    assert set(c.SOURCES) == {c.MATH, c.M5O, c.M5N}
    for rel, expected in c.SOURCES.items():
        assert re.fullmatch(r"[0-9a-f]{64}", expected), rel
        assert c._pinned(root, rel, expected) == (root / rel).resolve()
