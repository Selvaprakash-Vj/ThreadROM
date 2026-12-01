"""Regression tests for the historical diagnostic recipe selector."""
import hashlib
from pathlib import Path
import pytest
from scripts.threadrom_e1_preparation_preview_v1_1 import (
    historical_nut_recipe_reference, load_pinned_recipe,
)
from threadrom.engineering_gateway import GatewayIntegrityError

WAVE = 'TRM-DDOE-001-W02'
REL = 'simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W02/w02_targeted_nut_mesh_levels.toml'
PIN = hashlib.sha256(b'fixture').hexdigest()


def history(path=REL, pin=PIN):
    return {'nut_mesh_policy_path': path, 'nut_mesh_policy_sha256': pin}


def test_original_builder_layout():
    assert historical_nut_recipe_reference(WAVE, history()) == (REL, PIN)


def test_other_wave_not_hardcoded():
    path = REL.replace('001','042').replace('W02','W17').replace('w02','w17')
    assert historical_nut_recipe_reference('TRM-DDOE-042-W17', history(path)) == (path, PIN)


@pytest.mark.parametrize('path', [REL.replace('W02','W01'), '../secret.toml', 'D:/secret.toml',
                                  REL.replace('/', '\\'), 'config/phase3_production_doe.toml',
                                  REL.replace('/W02/', '/W02/../W02/')])
def test_wrong_path_rejected(path):
    with pytest.raises(RuntimeError):
        historical_nut_recipe_reference(WAVE, history(path))


@pytest.mark.parametrize('pin', [None, '', 'not-a-digest', 'A'*64])
def test_missing_or_invalid_pin(pin):
    with pytest.raises(RuntimeError):
        historical_nut_recipe_reference(WAVE, history(pin=pin))


def test_bad_wave():
    with pytest.raises(RuntimeError):
        historical_nut_recipe_reference('../W02', history())


def test_pinned_load(tmp_path):
    p = tmp_path / REL
    p.parent.mkdir(parents=True)
    p.write_bytes(b'fixture')
    assert load_pinned_recipe(tmp_path, REL, Path.read_bytes, PIN) == (b'fixture', PIN)
    p.write_bytes(b'changed')
    with pytest.raises(RuntimeError, match='SHA drift'):
        load_pinned_recipe(tmp_path, REL, lambda _: pytest.fail('loader called'), PIN)


def test_change_during_load(tmp_path):
    p = tmp_path / REL
    p.parent.mkdir(parents=True)
    p.write_bytes(b'fixture')
    def mutate(path):
        path.write_bytes(b'changed')
    with pytest.raises(RuntimeError, match='changed during load'):
        load_pinned_recipe(tmp_path, REL, mutate, PIN)


def test_linked_path(tmp_path):
    p = tmp_path / REL
    p.parent.mkdir(parents=True)
    other = tmp_path / 'other.toml'
    other.write_bytes(b'fixture')
    try:
        p.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip('host symlink privileges unavailable')
    with pytest.raises(GatewayIntegrityError):
        load_pinned_recipe(tmp_path, REL, lambda _: pytest.fail('loader called'), PIN)
