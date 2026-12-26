"""SpotStore on a temp SQLite file: slim schema, insert-or-ignore, retention, migration."""

import copy
import os
import random
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from frc_spot_store.store import COLUMNS, SCHEMA_VERSION, SpotStore
from frc_spot_store.translate import spot_key, translate

from test_translate import FT8, WSPR


def doc(payload=WSPR, target='wspr', **over):
    d, reason = translate(target, {**copy.deepcopy(payload), **over},
                          rx_callsign='W3USR/06', modes={'wspr', 'ft8', 'ft4'})
    assert reason == 'ok'
    return d


def make_store(tmp_path, retention_days=0):
    st = SpotStore(str(tmp_path / 'frc' / 'spots.db'), retention_days)
    st.ensure_indexes()
    return st


def test_slim_schema(tmp_path):
    st = make_store(tmp_path)
    cols = [(r[1], r[2]) for r in st.conn.execute("PRAGMA table_info('spots')")]
    assert cols == [('id', 'INTEGER'), ('ts', 'INTEGER'), ('callsign', 'TEXT'), ('grid', 'TEXT'),
                    ('frequency', 'REAL'), ('band', 'TEXT'), ('mode', 'TEXT'), ('snr', 'INTEGER'),
                    ('drift', 'INTEGER'), ('power', 'INTEGER')]
    assert [c for c, _ in COLUMNS] == [c for c, _ in cols[1:]]
    # One index only: the unique key, which leads with ts for the time windows.
    idx = list(st.conn.execute("PRAGMA index_list('spots')"))
    assert len(idx) == 1 and idx[0][2] == 1
    assert [r[2] for r in st.conn.execute(f"PRAGMA index_info('{idx[0][1]}')")] == \
        ['ts', 'callsign', 'mode', 'band']
    assert st.conn.execute('PRAGMA user_version').fetchone()[0] == SCHEMA_VERSION == 2
    assert st.conn.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    assert st.conn.execute('PRAGMA journal_size_limit').fetchone()[0] == 16777216
    assert st.conn.execute('PRAGMA auto_vacuum').fetchone()[0] == 2          # INCREMENTAL


def test_window_query_rides_the_unique_index(tmp_path):
    st = make_store(tmp_path)
    plan = ' '.join(r[3] for r in st.conn.execute(
        'EXPLAIN QUERY PLAN SELECT id, ts, callsign FROM spots WHERE ts >= ? ORDER BY ts, id', (0,)))
    assert 'INDEX sqlite_autoindex_spots_1 (ts>?)' in plan, plan
    # Only ties on ts get sorted (by id: "FOR LAST TERM OF ORDER BY"), never
    # the whole window ("USE TEMP B-TREE FOR ORDER BY").
    assert 'FOR ORDER BY' not in plan, plan


def test_insert_or_ignore_first_write_wins(tmp_path):
    st = make_store(tmp_path)
    a = doc(snr_db=-20)
    assert st.write([a, doc(FT8, 'psk')]) == 2
    assert st.write([doc(snr_db=-5)]) == 0            # same spot: kept as first stored
    assert st.write([]) == 0
    assert st.count() == 2
    row = st.conn.execute('SELECT ts, callsign, grid, frequency, band, mode, snr, drift, power '
                          'FROM spots WHERE mode = ?', ('wspr',)).fetchone()
    assert row == (int(a['ts'].timestamp()), 'N3FXU', 'FN11', 7.040195, '40m', 'wspr', -20, 1, 23)


def test_reingest_adds_nothing(tmp_path):
    st = make_store(tmp_path)
    docs = [doc(callsign=f'K{i}AA', snr_db=-i) for i in range(50)] + [doc(FT8, 'psk')]
    assert st.write(docs) == 51
    assert st.write(docs) == 0
    assert st.write(list(reversed(docs))) == 0
    assert st.count() == 51


def _old_key_dedup(docs):
    """What the v1 store kept: the first doc per spot_key."""
    kept = {}
    for d in docs:
        kept.setdefault(spot_key(d), d)
    return kept


def test_new_unique_key_keeps_the_spots_spot_key_kept(tmp_path):
    # Same transmitter in the same slot: again (dup), on another band (kept),
    # in another mode (kept), a second later (kept), on another frequency in
    # the same band (dup, as with spot_key), from another grid (dup).
    base = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    rnd = random.Random(3)
    docs = []
    for i in range(3000):
        ts = base + timedelta(seconds=15 * rnd.randrange(40) + rnd.choice([0, 0, 0, 1]))
        call = rnd.choice(['N3FXU', 'K1ABC', 'G4XYZ', 'JA1AA', 'VK2BB'])
        mhz, payload, target = rnd.choice([(7.040195, WSPR, 'wspr'), (14.097100, WSPR, 'wspr'),
                                           (14.097150, WSPR, 'wspr'), (7.074, FT8, 'psk'),
                                           (14.074, FT8, 'psk'), (14.080, {**FT8, 'mode': 'ft4'}, 'psk')])
        over = {'time': ts.isoformat(), 'grid': rnd.choice(['FN11', 'FN42hx'])}
        if target == 'wspr':
            over.update(callsign=call, frequency_hz=round(mhz * 1e6), snr_db=rnd.randrange(-30, 5))
        else:
            over.update(tx_call=call, frequency=round(mhz * 1e6))
        docs.append(doc(payload, target, **over))
    old = _old_key_dedup(docs)
    st = make_store(tmp_path)
    assert st.write(docs) == len(old)
    assert 100 < len(old) < len(docs)
    stored = {f"{m}|{datetime.fromtimestamp(t, timezone.utc):%Y%m%dT%H%M%S}|{c}|{b}": (snr, g)
              for t, c, m, b, snr, g in st.conn.execute(
                  'SELECT ts, callsign, mode, band, snr, grid FROM spots')}
    assert stored == {k: (d['snr'], d['grid']) for k, d in old.items()}


def test_retention_deletes_only_old_rows(tmp_path):
    st = make_store(tmp_path, retention_days=7)
    now = datetime.now(timezone.utc)
    old = doc(time=(now - timedelta(days=8)).isoformat())
    new = doc(time=(now - timedelta(days=6)).isoformat(), callsign='K1ABC')
    st._last_expire = time.time()                      # hold off the write-time sweep
    assert st.write([old, new]) == 2
    assert st.expire() == 1
    assert [r[0] for r in st.conn.execute('SELECT callsign FROM spots')] == ['K1ABC']


def test_expire_shrinks_the_file(tmp_path):
    st = make_store(tmp_path, retention_days=7)
    now = datetime.now(timezone.utc)
    st._last_expire = time.time()
    old = [doc(callsign=f'K{i}OLD', time=(now - timedelta(days=9, seconds=i)).isoformat())
           for i in range(20000)]
    st.write(old)
    st.write([doc(callsign='K1NEW', time=(now - timedelta(hours=1)).isoformat())])
    st.conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    before = os.path.getsize(st.path)
    assert st.expire() == 20000 and st.count() == 1
    after = os.path.getsize(st.path)
    assert after < before / 10, (before, after)
    # The WAL stays bounded too.
    wal = st.path + '-wal'
    assert not os.path.exists(wal) or os.path.getsize(wal) <= 16777216


def test_retention_runs_from_write_at_most_hourly(tmp_path):
    st = make_store(tmp_path, retention_days=7)
    old = doc(time=(datetime.now(timezone.utc) - timedelta(days=10)).isoformat())
    st.write([old])                                    # first write sweeps first, then inserts
    assert st.count() == 1
    st.write([])                                       # within the hour: no sweep
    assert st.count() == 1
    st._last_expire -= 3600
    st.write([])
    assert st.count() == 0


def test_zero_retention_keeps_forever(tmp_path):
    st = make_store(tmp_path, retention_days=0)
    st.write([doc(time='2001-01-01T00:00:00Z')])
    assert st.expire() == 0 and st.count() == 1


def test_bytes_per_row_under_110(tmp_path):
    st = make_store(tmp_path)
    rnd = random.Random(5)
    now = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    docs = []
    for i in range(20000):
        ts = now - timedelta(seconds=15 * rnd.randrange(4 * 60 * 24 * 7))
        call = (rnd.choice(['K', 'W', 'N', 'G', 'JA', 'VK', 'DL']) + str(rnd.randrange(10))
                + ''.join(rnd.choice(letters) for _ in range(rnd.choice([2, 3]))))
        grid = (rnd.choice(letters[:18]) + rnd.choice(letters[:18]) + f'{rnd.randrange(100):02d}'
                + rnd.choice(['', rnd.choice(letters[:24]).lower() + rnd.choice(letters[:24]).lower()]))
        if rnd.random() < 0.3:
            docs.append(doc(time=ts.isoformat(), callsign=call, grid=grid,
                            frequency_hz=rnd.choice([7040100, 14097100, 10140200]) + rnd.randrange(200),
                            snr_db=rnd.randrange(-30, 10)))
        else:
            docs.append(doc(FT8, 'psk', time=ts.isoformat(), tx_call=call, grid=grid,
                            frequency=rnd.choice([7074000, 14074000, 21074000]) + rnd.randrange(3000)))
    n = st.write(docs)
    assert n > 19900
    st.conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    size = os.path.getsize(st.path)
    print(f'{n} spots, {size} bytes, {size / n:.1f} bytes/row')
    assert size / n < 110


def test_readers_see_commits_read_only(tmp_path):
    st = make_store(tmp_path)
    st.write([doc()])
    ro = sqlite3.connect(f'file:{st.path}?mode=ro', uri=True)
    assert ro.execute('SELECT count(*) FROM spots').fetchone()[0] == 1
    st.write([doc(callsign='K1ABC')])
    assert ro.execute('SELECT count(*) FROM spots').fetchone()[0] == 2
    ro.close()


V1_DDL = ('CREATE TABLE spots (id INTEGER PRIMARY KEY, callsign TEXT, rx_callsign TEXT, grid TEXT, '
          'frequency REAL, band TEXT, mode TEXT, date TEXT, time TEXT, ts INTEGER NOT NULL, '
          'snr INTEGER, drift INTEGER, power INTEGER, dt REAL, sync REAL, jobtype INTEGER, '
          'decodetype INTEGER, score INTEGER, message TEXT, reporter_id TEXT, radiod_id TEXT, '
          'decoder TEXT, source TEXT, spot_key TEXT NOT NULL)')


def make_v1(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.execute('PRAGMA journal_mode=WAL')
    con.execute(V1_DDL)
    con.execute("INSERT INTO spots (callsign, ts, spot_key) VALUES ('OLD1', 1, 'k')")
    con.commit()
    return con


def test_old_schema_is_renamed_and_replaced(tmp_path):
    path = str(tmp_path / 'frc' / 'spots.db')
    make_v1(path).close()
    # A dashboard reader (read-only) still holds the old file open.
    reader = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    assert reader.execute('SELECT count(*) FROM spots').fetchone()[0] == 1
    st = SpotStore(path, 7)
    st.ensure_indexes()
    day = datetime.now(timezone.utc).strftime('%Y%m%d')
    moved = f'{path}.v1-{day}'
    assert st.migrated_from == moved
    assert os.path.exists(moved)
    assert st.count() == 0
    assert st.conn.execute('PRAGMA user_version').fetchone()[0] == 2
    old = sqlite3.connect(f'file:{moved}?mode=ro', uri=True)
    assert old.execute('SELECT callsign FROM spots').fetchall() == [('OLD1',)]
    old.close()
    # The open reader keeps reading the old file, untouched.
    assert reader.execute('SELECT count(*) FROM spots').fetchone()[0] == 1
    reader.close()
    st.write([doc()])
    assert st.count() == 1
    st.close()
    # Reopening the new file migrates nothing.
    again = SpotStore(path, 7)
    again.ensure_indexes()
    assert again.migrated_from is None and again.count() == 1


def test_current_and_new_files_are_not_migrated(tmp_path):
    st = make_store(tmp_path)
    assert st.migrated_from is None
    st.write([doc()])
    st.close()
    st2 = make_store(tmp_path)
    assert st2.migrated_from is None and st2.count() == 1
    assert [p for p in os.listdir(tmp_path / 'frc') if '.v1-' in p] == []


def test_old_schema_rows_still_in_the_wal_move_with_it(tmp_path):
    src = str(tmp_path / 'src' / 'spots.db')
    con = make_v1(src)
    con.execute('PRAGMA wal_autocheckpoint=0')
    con.execute("INSERT INTO spots (callsign, ts, spot_key) VALUES ('INWAL', 2, 'k2')")
    con.commit()
    # Copy the file pair as a crashed writer would leave it: frames only in -wal.
    path = str(tmp_path / 'frc' / 'spots.db')
    os.makedirs(os.path.dirname(path))
    for ext in ('', '-wal'):
        with open(src + ext, 'rb') as f, open(path + ext, 'wb') as g:
            g.write(f.read())
    con.close()
    st = SpotStore(path, 7)
    st.ensure_indexes()
    assert st.count() == 0
    old = sqlite3.connect(f'file:{st.migrated_from}?mode=ro', uri=True)
    assert sorted(r[0] for r in old.execute('SELECT callsign FROM spots')) == ['INWAL', 'OLD1']
    old.close()


def test_expire_after_long_outage_works_in_bounded_chunks(tmp_path):
    st = make_store(tmp_path, retention_days=7)
    st.expire_chunk_rows, st.expire_max_rows, st.vacuum_chunk_pages = 1000, 5000, 16
    now = datetime.now(timezone.utc)
    st._last_expire = time.time()
    # 14 days of spots down to now: 12,000 rows, about 6,000 older than 7 days.
    docs = [doc(callsign=f'K{i}X', time=(now - timedelta(days=14) + timedelta(seconds=100.8 * i)).isoformat())
            for i in range(12000)]
    st.write(docs)
    old = st.conn.execute('SELECT count(*) FROM spots WHERE ts < ?',
                          (int(time.time()) - 7 * 86400,)).fetchone()[0]
    assert old > 5000
    trace = []
    st.conn.set_trace_callback(trace.append)
    first = st.expire()
    st.conn.set_trace_callback(None)
    assert first == 5000                               # one call does a bounded amount
    deletes = [i for i, t in enumerate(trace) if t.lstrip().upper().startswith('DELETE')]
    commits = [i for i, t in enumerate(trace) if t.strip().upper() == 'COMMIT']
    assert len(deletes) == 5
    # A commit follows every chunk before the next one starts.
    assert all(any(a < c < b for c in commits) for a, b in zip(deletes, deletes[1:]))
    vac = [t for t in trace if 'incremental_vacuum(16)' in t.replace(' ', '')]
    assert vac and not any(t.strip().lower() == 'pragma incremental_vacuum' for t in trace)
    # Ingest keeps moving: later writes finish the backlog without waiting an hour.
    for _ in range(50):
        st.write([])
    assert st.conn.execute('SELECT count(*) FROM spots WHERE ts < ?',
                           (int(time.time()) - 7 * 86400,)).fetchone()[0] == 0
    assert st.conn.execute('PRAGMA freelist_count').fetchone()[0] == 0


# ---- Store generation (PRAGMA application_id) ----
# SQLite reuses ids after the table empties (max(rowid)+1), so the dashboard
# cannot tell a re-made store by last_id alone.  The generation tells it.

def gen(st):
    return st.conn.execute('PRAGMA application_id').fetchone()[0]


def test_fresh_file_gets_a_nonzero_generation(tmp_path):
    st = make_store(tmp_path)
    assert 0 < gen(st) < 2 ** 31
    # The value lives in the file, so a reader on its own connection sees it.
    con = sqlite3.connect(st.path)
    assert con.execute('PRAGMA application_id').fetchone()[0] == gen(st)
    con.close()


def test_pre_fix_v2_file_gets_a_generation(tmp_path):
    st = make_store(tmp_path)
    st.conn.execute('PRAGMA application_id = 0')
    st.close()
    st = make_store(tmp_path)
    assert gen(st) != 0


def test_generation_stable_across_writes_reopen_and_partial_expiry(tmp_path):
    st = make_store(tmp_path, retention_days=7)
    g = gen(st)
    now = datetime.now(timezone.utc)
    st._last_expire = time.time()
    st.write([doc(time=(now - timedelta(days=8)).isoformat()),
              doc(time=(now - timedelta(days=1)).isoformat(), callsign='K1KEEP')])
    assert gen(st) == g
    assert st.expire() == 1 and st.count() == 1
    assert gen(st) == g
    st.close()
    assert gen(make_store(tmp_path, retention_days=7)) == g


def test_generation_changes_when_expiry_empties_the_table(tmp_path, monkeypatch):
    st = make_store(tmp_path, retention_days=7)
    g = gen(st)
    st._last_expire = time.time()
    st.write([doc(time=(datetime.now(timezone.utc) - timedelta(days=8)).isoformat())])
    assert st.expire() == 1 and st.count() == 0
    g2 = gen(st)
    assert g2 != g and 0 < g2 < 2 ** 31
    # Nothing to delete from an empty table: the generation holds.
    assert st.expire() == 0 and gen(st) == g2
