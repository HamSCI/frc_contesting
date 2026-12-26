"""Incremental refresh: ?after_id=K sends only the spots with id > K, and the
browser's merge of a full answer with an incremental one equals one full answer."""
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
from datetime import timedelta

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))

import services.spots  # noqa: E402
from compact import SPOTFEED, decode  # noqa: E402
from spotdb import _docs  # noqa: E402
from test_spots_compact import FREQS, GRIDS, make_app, random_spots  # noqa: E402
from test_spots_sqlite import NOW, FixedDatetime  # noqa: E402
from frc_spot_store.store import SpotStore  # noqa: E402

LATER = NOW + timedelta(minutes=5)
AFTER_ID_BODY = {'error': 'after_id must be an integer of 0 or more'}


class LaterDatetime(FixedDatetime):
    @classmethod
    def now(cls, tz=None):
        return LATER if tz else LATER.replace(tzinfo=None)


def insert(db, n, seed=3):
    """n new spots, timed anywhere in the last 65 minutes before LATER: many
    land before spots already stored, as late WSPR uploads do."""
    rnd = random.Random(seed)
    rows = []
    for i in range(n):
        mhz, mode = rnd.choice(FREQS)
        rows.append((f'N{i}EW', LATER - timedelta(seconds=rnd.randrange(65 * 60)),
                     rnd.choice(GRIDS + ['ZZ99']), mhz, mode, rnd.randrange(-30, 20)))
    store = SpotStore(str(db), retention_days=0)
    store.ensure_indexes()
    store.write(_docs(rows))
    store.close()


def store_max_id(db):
    con = sqlite3.connect(db)
    try:
        return con.execute('SELECT max(id) FROM spots').fetchone()[0]
    finally:
        con.close()


def merge(old, new):
    """What SpotFeed does: append, keep (ts, id) order, drop rows before window_start."""
    ts = old['fields'].index('ts') if 'ts' in old['fields'] else None
    key = (lambda r: (r[ts], r[0])) if ts is not None else (lambda r: r[0])
    rows = sorted(old['rows'] + new['rows'], key=key)
    if ts is not None:
        rows = [r for r in rows if r[ts] >= new['window_start']]
    return rows


@pytest.fixture
def app(tmp_path, monkeypatch):
    return make_app(tmp_path, monkeypatch, random_spots(400))


def get(app, url):
    r = app.test_client().get(url)
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def test_merge_of_full_and_incremental_equals_full(app, monkeypatch):
    db = app.config['SPOTS_DB']
    first = get(app, '/spots?lastInterval=60')
    assert first['last_id'] == store_max_id(db)
    insert(db, 50)
    monkeypatch.setattr(services.spots, 'datetime', LaterDatetime)
    inc = get(app, f"/spots?lastInterval=60&after_id={first['last_id']}")
    full = get(app, '/spots?lastInterval=60')
    assert inc['fields'] == full['fields'] and inc['rx'] == full['rx']
    assert 0 < len(inc['rows']) <= 50
    assert all(r[0] > first['last_id'] for r in inc['rows'])
    assert inc['last_id'] == full['last_id'] == store_max_id(db)
    assert inc['window_start'] == full['window_start'] > first['window_start']
    # Some new spots come before spots already held: the merge must sort, not just append.
    assert min(r[1] for r in inc['rows']) < max(r[1] for r in first['rows'])
    assert merge(first, inc) == full['rows']
    assert node_feed('spots', 60, [first, inc]) == decode(full)


def test_table_incremental(app, monkeypatch):
    db = app.config['SPOTS_DB']
    first = get(app, '/tbspots?lastInterval=60')
    insert(db, 50)
    inc = get(app, f"/tbspots?lastInterval=60&after_id={first['last_id']}")
    full = get(app, '/tbspots?lastInterval=60')
    assert all(r[0] > first['last_id'] for r in inc['rows'])
    assert inc['last_id'] == full['last_id'] == store_max_id(db)
    got = sorted(map(tuple, first['rows'] + inc['rows']))
    assert got == sorted(map(tuple, full['rows']))
    assert sorted(map(json.dumps, node_feed('tbspots', 60, [first, inc]))) == \
        sorted(map(json.dumps, decode(full)))


def test_nothing_new_gives_no_rows_and_the_same_last_id(app):
    first = get(app, '/spots?lastInterval=15')
    again = get(app, f"/spots?lastInterval=15&after_id={first['last_id']}")
    assert again['rows'] == [] and again['last_id'] == first['last_id']


def test_after_id_zero_is_a_full_fetch(app):
    assert get(app, '/spots?lastInterval=15&after_id=0') == get(app, '/spots?lastInterval=15')


@pytest.mark.parametrize('path', ['/spots', '/tbspots'])
@pytest.mark.parametrize('raw', ['-1', 'abc', '1.5', '', ' 5', '9223372036854775808', '1e3'])
def test_bad_after_id_is_rejected(app, path, raw):
    r = app.test_client().get(f'{path}?lastInterval=15&after_id={raw}')
    assert r.status_code == 400
    assert r.get_json() == AFTER_ID_BODY


def test_missing_database_incremental(tmp_path, monkeypatch):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    from app import create_app
    answer = create_app().test_client().get('/spots?lastInterval=15&after_id=7').get_json()
    assert answer['rows'] == [] and answer['last_id'] == 0


def _spy_connect(monkeypatch):
    opened = []
    real = services.spots._connect

    def spy(path):
        con = real(path)
        opened.append(con)
        return con
    monkeypatch.setattr(services.spots, '_connect', spy)
    return opened


def _is_closed(con):
    try:
        con.execute('SELECT 1')
    except sqlite3.ProgrammingError:
        return True
    return False


@pytest.mark.parametrize('fetch', ['fetch_spots_for_map', 'fetch_spots_for_table'])
def test_answer_closed_before_iteration_closes_the_connection(app, monkeypatch, fetch):
    opened = _spy_connect(monkeypatch)
    with app.app_context():
        chunks = getattr(services.spots, fetch)(15)
    assert len(opened) == 1 and not _is_closed(opened[0])
    chunks.close()
    assert _is_closed(opened[0])


def test_answer_closed_midway_closes_the_connection(app, monkeypatch):
    opened = _spy_connect(monkeypatch)
    with app.app_context():
        chunks = services.spots.fetch_spots_for_map(1440)
    it = iter(chunks)
    next(it)
    chunks.close()
    assert _is_closed(opened[0])


def test_answer_iterated_to_the_end_closes_the_connection(app, monkeypatch):
    opened = _spy_connect(monkeypatch)
    with app.app_context():
        body = ''.join(services.spots.fetch_spots_for_map(15))
    assert json.loads(body)['v'] == 1 and _is_closed(opened[0])


def node_feed(endpoint, minutes, answers):
    """Run the real SpotFeed under Node: answers[i] is the reply to its i-th
    fetch.  It refreshes until every answer is used (a refresh that finds the
    store re-made fetches twice)."""
    node = shutil.which('node') or '/usr/bin/node'
    script = (
        "const {SpotFeed}=require(process.argv[1]);let s='';"
        "process.stdin.on('data',d=>s+=d).on('end',async()=>{"
        "const answers=JSON.parse(s).answers;let i=0;"
        "const f=new SpotFeed(process.argv[2],Number(process.argv[3]),"
        "async()=>({ok:true,json:async()=>answers[i++]}));"
        "while(i<answers.length)await f.refresh();"
        "process.stdout.write(JSON.stringify(f.spots));});")
    r = subprocess.run([node, '-e', script, os.path.abspath(SPOTFEED), endpoint, str(minutes)],
                       input=json.dumps({'answers': answers}), capture_output=True, text=True,
                       check=True)
    return json.loads(r.stdout)


# ---- Store generation: "gen" in the envelope ----

@pytest.mark.parametrize('path', ['/spots', '/tbspots'])
def test_envelope_carries_the_store_generation(app, path):
    con = sqlite3.connect(app.config['SPOTS_DB'])
    want = con.execute('PRAGMA application_id').fetchone()[0]
    con.close()
    assert want != 0
    full = get(app, f'{path}?lastInterval=60')
    inc = get(app, f"{path}?lastInterval=60&after_id={full['last_id']}")
    assert full['gen'] == inc['gen'] == want


@pytest.mark.parametrize('path', ['/spots', '/tbspots'])
def test_missing_database_generation_is_zero(tmp_path, monkeypatch, path):
    monkeypatch.setenv('FRC_SPOTS_DB', str(tmp_path / 'absent.db'))
    from app import create_app
    answer = create_app().test_client().get(f'{path}?lastInterval=15').get_json()
    assert answer['gen'] == 0 and answer['last_id'] == 0


def test_feed_over_a_remade_store_equals_a_full_fetch(tmp_path, monkeypatch):
    """The reviewer's case: the store empties and refills past the feed's last_id."""
    app = make_app(tmp_path, monkeypatch, random_spots(5, span_min=30))
    db = app.config['SPOTS_DB']
    first = get(app, '/spots?lastInterval=60')
    assert first['last_id'] == 5
    st = SpotStore(db, retention_days=0)
    st.ensure_indexes()
    with st.conn:
        st.conn.execute('DELETE FROM spots')
    # What expire() does when the table ends empty.
    st.conn.execute('PRAGMA application_id = 424242')
    st.close()
    insert(db, 8, seed=11)
    assert store_max_id(db) == 8
    inc = get(app, '/spots?lastInterval=60&after_id=5')
    full = get(app, '/spots?lastInterval=60')
    assert node_feed('spots', 60, [first, inc, full]) == decode(full)
