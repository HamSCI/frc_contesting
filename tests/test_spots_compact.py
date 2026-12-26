"""The compact, streamed /spots answer decodes to what the pre-lean /spots gave."""
import inspect
import json
import os
import random
import sys
import tracemalloc
from datetime import timedelta

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))

import services.spots  # noqa: E402
from reference import spots_ref  # noqa: E402
from compact import DROPPED_KEYS, OLD_KEYS, RX_KEYS, SENT_KEYS, decode, node_decode  # noqa: E402
from reference import psws_ref  # noqa: E402
from spotdb import reference_db, write_spots  # noqa: E402
from test_spots_sqlite import NOW, FixedDatetime  # noqa: E402

FIELDS = ['id', 'ts', 'time', 'band', 'mode', 'frequency', 'snr', 'drift', 'power',
          'tx_sign', 'tx_lat', 'tx_lon']
GRIDS = ['FN31pr', 'IO91wm', 'EM12', 'DM79', 'JO62qm', 'PM95vq', 'QF56od', 'GG66rm', 'FN42', 'KP20le']
FREQS = [(14.0956, 'wspr'), (7.0740, 'ft8'), (14.0800, 'ft4'), (28.0746, 'wspr'), (3.5730, 'ft8'),
         (10.1387, 'wspr'), (21.0740, 'ft8'), (50.313, 'ft8'), (144.489, 'wspr'), (0.4742, 'wspr')]
MALFORMED = ['', 'ZZ99', 'FN4']


def random_spots(n, seed=7, span_min=1500):
    rnd = random.Random(seed)
    rows = []
    for i in range(n):
        ts = NOW - timedelta(seconds=rnd.randrange(span_min * 60))
        mhz, mode = rnd.choice(FREQS)
        snr = rnd.choice([None] + list(range(-30, 20)))
        rows.append((f'K{i}X', ts, rnd.choice(GRIDS), mhz, mode, snr))
    return rows


def make_app(tmp_path, monkeypatch, rows):
    db = tmp_path / 'spots.db'
    write_spots(db, rows)
    monkeypatch.setenv('FRC_SPOTS_DB', str(db))
    monkeypatch.setenv('RECEIVER_GRIDSQUARE', 'FN21ej')
    monkeypatch.setenv('RECEIVER_CALLSIGN', 'W3USR/06')
    monkeypatch.setattr(services.spots, 'datetime', FixedDatetime)
    monkeypatch.setattr(spots_ref, 'datetime', FixedDatetime)
    from app import create_app
    app = create_app()
    app.config['TESTING'] = True
    return app


@pytest.fixture
def app(tmp_path, monkeypatch):
    rows = random_spots(400)
    # Three malformed grids inside every window: both sides put them at 0, 0.
    for k, g in enumerate(MALFORMED):
        rows.append((f'BAD{k}', NOW - timedelta(seconds=10 + k), g, 14.0956, 'wspr', -10))
    return make_app(tmp_path, monkeypatch, rows)


@pytest.mark.parametrize('minutes', [1, 15, 60, 1440])
def test_compact_decodes_to_reference(app, minutes):
    answer = app.test_client().get(f'/spots?lastInterval={minutes}').get_json()
    with reference_db(app):
        ref = spots_ref.fetch_spots_for_map(minutes)
    assert answer['v'] == 1 and answer['fields'] == FIELDS
    assert answer['rx']['sign'] == 'W3USR/06'
    assert len(answer['rows']) == len(ref) > 0
    # last_id: the store's largest id, which the window need not hold (Task 6).
    assert answer['last_id'] == 403 >= max(r[0] for r in answer['rows'])
    assert answer['window_start'] == int((NOW - timedelta(minutes=minutes)).replace(second=0).timestamp())
    for decoded in (node_decode(answer), decode(answer)):
        assert len(decoded) == len(ref)
        for got, want in zip(decoded, ref):
            assert list(got) == list(OLD_KEYS)
            assert {k: got[k] for k in SENT_KEYS + RX_KEYS} == {k: want[k] for k in SENT_KEYS + RX_KEYS}
            assert all(got[k] is None for k in DROPPED_KEYS)
    bad = [s for s in decode(answer) if s['tx_sign'].startswith('BAD')]
    assert len(bad) == 3 and all((s['tx_lat'], s['tx_lon']) == (0, 0) for s in bad)


def test_psws_spot_indicators_equal_reference(app):
    from services import psws
    psws._cache.clear()
    psws_ref._cache.clear()
    got = app.test_client().get('/api/psws').get_json()['spots']
    with reference_db(app):
        want = psws_ref.spot_indicators(
            lambda minutes: spots_ref.query_spots(minutes, 'grid, frequency, date, time'),
            'FN21ej', __import__('maidenhead').to_location, __import__('utils.bands').bands.frequency_to_band)
    psws._cache.clear()
    psws_ref._cache.clear()
    assert got['available'] and got == want


def test_spots_response_is_streamed(app):
    with app.test_request_context('/spots?lastInterval=15'):
        r = app.view_functions['api.spots']()
        assert r.status_code == 200 and r.mimetype == 'application/json'
        assert r.is_streamed and not isinstance(r.response, (list, tuple))
        body = ''.join(c if isinstance(c, str) else c.decode() for c in r.response)
    assert json.loads(body)['v'] == 1


def test_query_spots_iterates_oldest_first(app):
    assert 'fetchall' not in inspect.getsource(services.spots)
    with app.app_context():
        it = services.spots.query_spots(1440, ('id', 'ts'))
        assert not isinstance(it, list)
        rows = list(it)
    assert len(rows) > 100 and rows == sorted(rows, key=lambda r: (r[1], r[0]))


def test_missing_database_gives_empty_answer(tmp_path, monkeypatch):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    from app import create_app
    answer = create_app().test_client().get('/spots?lastInterval=15').get_json()
    assert answer['rows'] == [] and answer['last_id'] == 0 and decode(answer) == []


def _peak(fn):
    tracemalloc.start()
    try:
        fn()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_memory_under_quarter_of_reference(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch, random_spots(20000, seed=11, span_min=1430))

    def reference():
        with reference_db(app):
            json.dumps(spots_ref.fetch_spots_for_map(1440))

    body = []

    def lean():
        # The whole body, joined: more than a streamed answer ever holds.
        with app.app_context():
            body.append(''.join(services.spots.fetch_spots_for_map(1440)))

    ref_peak, lean_peak = _peak(reference), _peak(lean)
    assert len(json.loads(body[0])['rows']) == 20000
    print(f'peak traced memory, 20,000 spots: reference {ref_peak:,} B, lean {lean_peak:,} B, '
          f'ratio {lean_peak / ref_peak:.3f}')
    assert lean_peak < 0.25 * ref_peak
