"""parse_window bounds the lastInterval query parameter to 1..1440 minutes."""
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)

from services.spots import parse_window  # noqa: E402

BODY = {"error": "lastInterval must be an integer from 1 to 1440"}


@pytest.mark.parametrize('raw,minutes', [('1', 1), ('15', 15), ('1440', 1440)])
def test_parse_window_accepts(raw, minutes):
    assert parse_window(raw) == minutes


@pytest.mark.parametrize('raw', ['0', '-5', '1441', 'abc', '', '1.5', '99999999999999999999', None])
def test_parse_window_rejects(raw):
    with pytest.raises(ValueError):
        parse_window(raw)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    monkeypatch.setenv('RECEIVER_GRIDSQUARE', 'FN21ej')
    monkeypatch.setenv('RECEIVER_CALLSIGN', 'W3USR/06')
    from app import create_app
    return create_app().test_client()


@pytest.mark.parametrize('url', ['/spots?lastInterval=abc', '/tbspots?lastInterval=2000',
                                 '/spots?lastInterval=0', '/tbspots?lastInterval='])
def test_routes_reject_bad_window(client, url):
    r = client.get(url)
    assert r.status_code == 400
    assert r.get_json() == BODY


def test_routes_default_window_ok(client):
    assert client.get('/spots').status_code == 200
    assert client.get('/tbspots?lastInterval=1440').status_code == 200
