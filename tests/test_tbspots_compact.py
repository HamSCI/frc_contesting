"""The compact /tbspots answer: equal to the pre-lean one, one zone lookup per grid, clean failures."""
import json
import os
import sys
from datetime import timedelta
from unittest import mock

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))

import maidenhead  # noqa: E402
import services.geo  # noqa: E402
from reference import spots_ref  # noqa: E402
from compact import decode, node_decode  # noqa: E402
from spotdb import reference_db  # noqa: E402
from test_spots_compact import MALFORMED, make_app, random_spots  # noqa: E402
from test_spots_sqlite import NOW  # noqa: E402

TABLE_FIELDS = ['id', 'time', 'band', 'mode', 'cq_zone']
TABLE_KEYS = ('time', 'band', 'mode', 'cq_zone')      # table_ft.js reads these; not id or grid


@pytest.mark.parametrize('minutes', [1, 15, 60, 1440])
def test_table_equals_reference(tmp_path, monkeypatch, minutes):
    app = make_app(tmp_path, monkeypatch, random_spots(600))
    answer = app.test_client().get(f'/tbspots?lastInterval={minutes}').get_json()
    with reference_db(app):
        want = spots_ref.fetch_spots_for_table(minutes)
    assert answer['v'] == 1 and answer['fields'] == TABLE_FIELDS
    assert len(want) > 0
    for decoded in (node_decode(answer), decode(answer)):
        assert len(decoded) == len(want)
        for got, ref in zip(decoded, want):
            assert {k: got[k] for k in TABLE_KEYS} == {k: ref[k] for k in TABLE_KEYS}


def test_table_reads_only_sent_keys():
    src = open(os.path.join(ROOT, 'static', 'js', 'table_ft.js')).read()
    assert 'new SpotFeed("tbspots"' in src       # decodes through SpotFeed (Task 6)
    assert 's.grid' not in src and 's.id' not in src


def test_table_page_loads_decoder_first():
    html = open(os.path.join(ROOT, 'templates', 'table_ft.html')).read()
    assert 0 <= html.index('js/spotfeed.js') < html.index('js/table_ft.js')


def test_malformed_grid_skips_spot_and_answers_200(tmp_path, monkeypatch):
    rows = random_spots(50, span_min=1400)
    for k, g in enumerate(MALFORMED):
        rows.append((f'BAD{k}', NOW - timedelta(seconds=10 + k), g, 14.0956, 'wspr', -10))
    app = make_app(tmp_path, monkeypatch, rows)
    r = app.test_client().get('/tbspots?lastInterval=1440')
    assert r.status_code == 200
    assert len(r.get_json()['rows']) == len(rows) - len(MALFORMED)


def test_zone_lookups_once_per_grid(tmp_path, monkeypatch):
    import random
    rnd = random.Random(3)
    grids = [f'{chr(65 + a)}{chr(65 + b)}{c}{d}' for a in range(10, 18) for b in range(10, 18)
             for c in range(0, 6) for d in range(0, 6)][:2000]
    assert len(set(grids)) == 2000
    rows = [(f'K{i}X', NOW - timedelta(seconds=rnd.randrange(1400 * 60)), rnd.choice(grids), 14.0956, 'ft8', 1)
            for i in range(20000)]
    app = make_app(tmp_path, monkeypatch, rows)
    services.geo._zone_memo.clear()
    with mock.patch('services.geo.get_cq_zone', wraps=services.geo.get_cq_zone) as m:
        r = app.test_client().get('/tbspots?lastInterval=1440')
        assert len(r.get_json()['rows']) == 20000
        first = m.call_count
        app.test_client().get('/tbspots?lastInterval=1440')
    assert 0 < first <= 2000
    assert m.call_count == first                   # the memo outlives the request


def test_zone_for_grid_matches_get_cq_zone(app):
    cq = app.config['CQ_ZONES']
    services.geo._zone_memo.clear()
    for g in ['FN31', 'FN31pr', 'IO91wm', 'PM95vq', 'AA00', 'RR99']:
        want = services.geo.get_cq_zone(*maidenhead.to_location(g), cq)
        assert services.geo.zone_for_grid(g, cq) == want == services.geo.zone_for_grid(g, cq)
    assert services.geo.zone_for_grid('ZZ99', cq) is None
    assert services.geo.zone_for_grid('', cq) is None


def test_zone_memo_is_bounded(app, monkeypatch):
    cq = app.config['CQ_ZONES']
    monkeypatch.setattr(services.geo, '_ZONE_MEMO_MAX', 5)
    services.geo._zone_memo.clear()
    for g in ['FN31', 'FN32', 'FN33', 'FN34', 'FN35', 'FN36', 'FN37']:
        services.geo.zone_for_grid(g, cq)
    assert len(services.geo._zone_memo) <= 5


@pytest.fixture
def app(tmp_path, monkeypatch):
    return make_app(tmp_path, monkeypatch, random_spots(50))


@pytest.mark.parametrize('url', ['/spots?lastInterval=15', '/tbspots?lastInterval=15'])
def test_unreadable_database_gives_500_not_cut_off_200(tmp_path, monkeypatch, url):
    bad = tmp_path / 'spots.db'
    bad.write_bytes(b'this is not a sqlite database' * 200)
    monkeypatch.setenv('FRC_SPOTS_DB', str(bad))
    from app import create_app
    app = create_app()
    app.config['TESTING'] = False
    app.config['PROPAGATE_EXCEPTIONS'] = False
    assert app.test_client().get(url).status_code == 500


@pytest.mark.parametrize('url', ['/spots?lastInterval=15', '/tbspots?lastInterval=15'])
def test_missing_database_is_still_empty_200(tmp_path, monkeypatch, url):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    from app import create_app
    r = create_app().test_client().get(url)
    assert r.status_code == 200 and r.get_json()['rows'] == []
