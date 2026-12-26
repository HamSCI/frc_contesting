"""Configs rendered from the pre-lean template: its exact defaults give way
to the new ones, with one warning each; any other value stays."""
import logging

import pytest

from frc_spot_store.config import load_config


def load(tmp_path, text):
    p = tmp_path / 'c.toml'
    p.write_text(text)
    return load_config(p)


def warnings(caplog, key):
    """The old-default warnings that name key ([section] key = ...)."""
    return [r for r in caplog.records
            if r.levelno == logging.WARNING and r.getMessage().split(' = ')[0].endswith(' ' + key)]


@pytest.mark.parametrize('text', ['[store]\nretention_days = 30\n',
                                  '[mongodb]\nretention_days = 30\n'])
def test_old_default_retention_becomes_7(tmp_path, caplog, text):
    with caplog.at_level(logging.WARNING):
        cfg = load(tmp_path, text)
    assert cfg['store']['retention_days'] == 7
    assert len(warnings(caplog, 'retention_days')) == 1


@pytest.mark.parametrize('value', [5.0, 5])
def test_old_default_poll_becomes_15(tmp_path, caplog, value):
    with caplog.at_level(logging.WARNING):
        cfg = load(tmp_path, f'[sink]\npoll_interval_sec = {value}\n')
    assert cfg['sink']['poll_interval_sec'] == 15.0
    assert len(warnings(caplog, 'poll_interval_sec')) == 1


def test_old_template_whole(tmp_path, caplog):
    text = ('[sink]\npath = "/var/lib/sigmond/sink.db"\npoll_interval_sec = 5.0\n'
            'batch_size = 2000\nstart_at = "oldest"\n\n[store]\n'
            'path = "/var/lib/frc/spots.db"\nretention_days = 30\n')
    with caplog.at_level(logging.WARNING):
        cfg = load(tmp_path, text)
    assert (cfg['store']['retention_days'], cfg['sink']['poll_interval_sec']) == (7, 15.0)
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2


@pytest.mark.parametrize('text,section,key,want', [
    ('[store]\nretention_days = 14\n', 'store', 'retention_days', 14),
    ('[store]\nretention_days = 0\n', 'store', 'retention_days', 0),
    ('[mongodb]\nretention_days = 3\n', 'store', 'retention_days', 3),
    ('[sink]\npoll_interval_sec = 5.5\n', 'sink', 'poll_interval_sec', 5.5),
    ('[sink]\npoll_interval_sec = 2\n', 'sink', 'poll_interval_sec', 2),
])
def test_operator_values_are_kept_silently(tmp_path, caplog, text, section, key, want):
    with caplog.at_level(logging.WARNING):
        cfg = load(tmp_path, text)
    assert cfg[section][key] == want
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]


def test_new_defaults_without_a_file(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        cfg = load_config(tmp_path / 'absent.toml')
    assert (cfg['store']['retention_days'], cfg['sink']['poll_interval_sec']) == (7, 15.0)
    assert not caplog.records
