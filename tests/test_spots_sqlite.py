"""services/spots.py on the SQLite spots database: /spots and /tbspots windows, order and JSON shape."""
import os
import sys
from datetime import datetime, timezone

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
from spotdb import write_spots  # noqa: E402

import services.spots  # noqa: E402

from compact import decode  # noqa: E402

NOW = datetime(2026, 12, 25, 0, 5, 20, tzinfo=timezone.utc)

# (callsign, UTC time, grid, MHz, mode, snr) — around midnight, so the window
# crosses a date change (261224 → 261225).
SPOTS = [
    ('K1OLD', datetime(2026, 12, 24, 22, 0, 0, tzinfo=timezone.utc), 'FN42', 14.0956, 'wspr', -20),
    ('K1EDG', datetime(2026, 12, 24, 23, 49, 59, tzinfo=timezone.utc), 'FN31', 7.0740, 'ft8', None),
    ('K1AAA', datetime(2026, 12, 24, 23, 50, 0, tzinfo=timezone.utc), 'FN31pr', 7.0740, 'ft8', -5),
    ('G4BBB', datetime(2026, 12, 24, 23, 59, 45, tzinfo=timezone.utc), 'IO91wm', 14.0800, 'ft4', 3),
    ('K1CCC', datetime(2026, 12, 25, 0, 0, 0, tzinfo=timezone.utc), 'EM12', 28.0746, 'wspr', -12),
    ('K1DDD', datetime(2026, 12, 25, 0, 4, 30, tzinfo=timezone.utc), 'DM79', 3.5730, 'ft8', -18),
]


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW if tz else NOW.replace(tzinfo=None)


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / 'spots.db'
    write_spots(db, SPOTS)
    monkeypatch.setenv('FRC_SPOTS_DB', str(db))
    monkeypatch.setenv('RECEIVER_GRIDSQUARE', 'FN21ej')
    monkeypatch.setenv('RECEIVER_CALLSIGN', 'W3USR/06')
    monkeypatch.setattr(services.spots, 'datetime', FixedDatetime)
    from app import create_app
    app = create_app()
    app.config['TESTING'] = True
    return app.test_client()


MAP_KEYS = {'drift', 'frequency', 'band', 'mode', 'rx_lat', 'rx_lon', 'rx_sign', 'snr',
            'power', 'dt', 'sync', 'time', 'tx_lat', 'tx_lon', 'tx_sign'}


def test_map_window_crosses_midnight_in_order(client):
    out = decode(client.get('/spots?lastInterval=15').get_json())
    # Window starts at 23:50:00 (00:05:20 - 15 min, floored to the minute).
    assert [s['tx_sign'] for s in out] == ['K1AAA', 'G4BBB', 'K1CCC', 'K1DDD']
    assert [s['time'] for s in out] == ['261224 2350', '261224 2359', '261225 0000', '261225 0004']
    assert all(set(s) == MAP_KEYS for s in out)
    k1aaa, g4bbb, k1ccc = out[0], out[1], out[2]
    assert k1aaa['band'] == '40m' and k1aaa['mode'] == 'ft8' and k1aaa['frequency'] == 7.074
    assert k1aaa['snr'] == -5 and k1aaa['drift'] is None and k1aaa['power'] is None
    # dt and sync: no page reads them, so the compact answer leaves them out.
    assert k1aaa['sync'] is None and k1aaa['dt'] is None
    assert k1aaa['rx_sign'] == 'W3USR/06'
    assert g4bbb['band'] == '20m' and g4bbb['snr'] == 3
    assert k1ccc['band'] == '10m' and k1ccc['power'] == 23 and k1ccc['drift'] == 1
    import maidenhead
    assert (k1aaa['tx_lat'], k1aaa['tx_lon']) == pytest.approx(maidenhead.to_location('FN31pr'))
    assert (k1aaa['rx_lat'], k1aaa['rx_lon']) == pytest.approx(maidenhead.to_location('FN21ej'))


def test_table_window_and_shape(client):
    answer = client.get('/tbspots?lastInterval=15').get_json()
    assert answer['v'] == 1 and answer['fields'] == ['id', 'time', 'band', 'mode', 'cq_zone']
    out = decode(answer)
    assert [s['time'] for s in out] == ['261224 2350', '261224 2359', '261225 0000', '261225 0004']
    assert len({r[0] for r in answer['rows']}) == 4
    assert [s['mode'] for s in out] == ['ft8', 'ft4', 'wspr', 'ft8']
    assert [s['band'] for s in out] == ['40m', '20m', '10m', '80m']
    assert all(isinstance(s['cq_zone'], int) for s in out)


def test_window_edges_and_default(client):
    assert len(client.get('/spots?lastInterval=1').get_json()['rows']) == 1   # 00:04 onward
    assert len(client.get('/spots?lastInterval=16').get_json()['rows']) == 5  # 23:49 onward: K1EDG too
    assert len(client.get('/spots').get_json()['rows']) == 4                  # default 15 min
    assert client.get('/tbspots?lastInterval=bogus').status_code == 400       # bad value: rejected


def test_missing_database_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    from app import create_app
    c = create_app().test_client()
    assert c.get('/spots?lastInterval=15').get_json()['rows'] == []
    assert c.get('/tbspots?lastInterval=15').get_json()['rows'] == []


def test_psws_spot_indicators_read_sqlite(client):
    from services import psws
    psws._cache.clear()
    spots = client.get('/api/psws').get_json()['spots']
    psws._cache.clear()
    assert spots['available'] and spots['bin_sec'] == 900
    # All six spots are inside the 6-hour window; one per band except 40 m (two).
    counts = {b: sum(n for _, n, _ in bins) for b, bins in spots['bands'].items()}
    assert counts == {'20m': 2, '40m': 2, '10m': 1, '80m': 1}


def test_database_replaced_under_the_dashboard(tmp_path, monkeypatch):
    """frc-spot-store sets an old file aside and creates a new one: the next request sees it."""
    db = tmp_path / 'spots.db'
    write_spots(db, SPOTS)
    monkeypatch.setenv('FRC_SPOTS_DB', str(db))
    monkeypatch.setenv('RECEIVER_GRIDSQUARE', 'FN21ej')
    monkeypatch.setattr(services.spots, 'datetime', FixedDatetime)
    from app import create_app
    c = create_app().test_client()
    assert len(c.get('/tbspots?lastInterval=15').get_json()['rows']) == 4
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(f'{db}{ext}'):
            os.replace(f'{db}{ext}', f'{db}.v1-20261224{ext}')
    assert c.get('/tbspots?lastInterval=15').get_json()['rows'] == []        # gone: empty, not an error
    assert c.get('/spots?lastInterval=15').get_json()['rows'] == []
    write_spots(db, SPOTS[-1:])
    assert [s['band'] for s in decode(c.get('/tbspots?lastInterval=15').get_json())] == ['80m']
    assert len(c.get('/spots?lastInterval=15').get_json()['rows']) == 1
