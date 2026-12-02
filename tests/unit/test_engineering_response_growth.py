from dataclasses import replace
from types import MappingProxyType
import pytest
from threadrom import engineering_response_growth as G
from test_engineering_response_trajectory import pop,History
from test_engineering_response_screening import case


def extra(base):
    r=base.cases[0];x=dict(r.inputs);x['target_preload_n']*=1.01
    return replace(r,case_hash='f'*64,inputs=MappingProxyType(x),history=History(case(0,load=x['target_preload_n']).history))


def test_paired_growth():
    b=pop();a=extra(b);r=G.compare(b,(a,))
    assert r['baseline_rows']==6 and r['challenger_rows']==7 and r['baseline_groups']==r['challenger_groups']==6
    assert a.case_hash not in r['evaluation_cases'] and len(r['matched_cases'])==6
    assert len(r['per_response'][0]['metrics'])==192 and not r['promotion_authorized']
    for f in r['folds']:
        assert not set(f['evaluation'])&set(f['challenger_training'])
        assert (a.case_hash in f['challenger_training'])==(f['group']!=a.group)


def test_duplicates():
    b=pop();r=b.cases[0]
    with pytest.raises(ValueError,match='Duplicate case'):G.compare(b,(r,))
    with pytest.raises(ValueError,match='Duplicate compact'):G.compare(b,(replace(r,case_hash='f'*64),))


def test_bad_group():
    b=pop()
    with pytest.raises(ValueError,match='group identity'):G.compare(b,(replace(extra(b),group='0'*64),))


def test_explicit_intake_consent():
    with pytest.raises(ValueError,match='consent'):G.intake(None,None,registry_directory=None,catalog_sha256=None,history_path=None,history_pin=None)


def test_join_rejects_artifact_alias(monkeypatch):
    from types import SimpleNamespace
    h='a'*64;pin=G.H.HistoryPin(h,h,'run',h,h,h,h,h,h)
    record={'case_hash':h,'accepted_run_id':'run','certificate':{'sha256':h},'artifact_sha256':{'input_deck':h,'frd':'b'*64,'sta':h}}
    monkeypatch.setattr(G.C,'case_sha256',lambda _:h)
    with pytest.raises(ValueError,match='artifact mismatch'):G.bind_history(None,record,pin,None)
