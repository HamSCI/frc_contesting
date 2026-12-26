"""SinkReader on a temp copy of sigmond's sink schema: per-target fetch, index-only plans."""

import json
import sqlite3

from frc_spot_store.sink import SinkReader

# sigmond's real sink schema (pending_uploads and its target index).
SINK_DDL = (
    'CREATE TABLE pending_uploads (id INTEGER PRIMARY KEY AUTOINCREMENT, target_db TEXT NOT NULL, '
    'target_table TEXT NOT NULL, schema_version INTEGER, payload_json TEXT NOT NULL, '
    'queued_at TEXT, producer TEXT, local INTEGER)',
    'CREATE INDEX idx_pending_uploads_target ON pending_uploads (target_db, target_table, id)',
)


def make_sink(path, rows):
    con = sqlite3.connect(path)
    con.execute('PRAGMA journal_mode=WAL')
    for stmt in SINK_DDL:
        con.execute(stmt)
    con.executemany('INSERT INTO pending_uploads (target_db, target_table, schema_version, '
                    'payload_json, queued_at, producer, local) VALUES (?, ?, 2, ?, "", "t", 0)',
                    [(tdb, tbl, json.dumps(p)) for tdb, tbl, p in rows])
    con.commit()
    con.close()


def interleaved():
    rows = []
    for i in range(300):
        rows.append(('wspr', 'spots', {'n': i}))
        rows.append(('psk', 'spots', {'n': i}))
        rows.append(('wspr', 'noise', {'n': i}))          # other tables: never fetched
        rows.append(('timestd', 'spots', {'n': i}))       # other targets: never fetched
    return rows


def test_fetch_merges_targets_in_id_order(tmp_path):
    path = str(tmp_path / 'sink.db')
    make_sink(path, interleaved())
    sr = SinkReader(path)
    got = sr.fetch(0, 50)
    assert len(got) == 50
    assert [r.id for r in got] == sorted(r.id for r in got)
    assert {r.target_db for r in got} == {'wspr', 'psk'}
    # Everything, batch by batch, equals one plain filter over the table.
    con = sqlite3.connect(path)
    want = [r[0] for r in con.execute(
        "SELECT id FROM pending_uploads WHERE target_table = 'spots' "
        "AND target_db IN ('wspr', 'psk') ORDER BY id")]
    seen, cur = [], 0
    while batch := sr.fetch(cur, 37):
        seen += [r.id for r in batch]
        cur = batch[-1].id
    assert seen == want and len(seen) == 600
    assert sr.fetch(cur, 37) == []


def test_fetch_when_one_target_is_empty(tmp_path):
    path = str(tmp_path / 'sink.db')
    make_sink(path, [('psk', 'spots', {'n': i}) for i in range(10)])
    got = SinkReader(path).fetch(3, 100)
    assert [r.id for r in got] == list(range(4, 11)) and got[0].payload == {'n': 3}


def test_sink_queries_use_the_index_without_temp_btree(tmp_path):
    path = str(tmp_path / 'sink.db')
    make_sink(path, interleaved())
    sr = SinkReader(path)
    con = sqlite3.connect(path)
    con.execute('ANALYZE')
    con.commit()
    for sql, params in sr.plan_queries():
        plan = ' '.join(r[3] for r in con.execute('EXPLAIN QUERY PLAN ' + sql, params))
        assert 'idx_pending_uploads_target' in plan, (sql, plan)
        assert 'TEMP B-TREE' not in plan, (sql, plan)
        assert 'SCAN' not in plan, (sql, plan)


def test_both_targets_read_from_one_snapshot(tmp_path):
    """Rows committed between the two per-target reads must not let the cursor skip one."""
    path = str(tmp_path / 'sink.db')
    make_sink(path, interleaved()[:8])
    sr = SinkReader(path)
    writer = sqlite3.connect(path)
    real = sr._target_rows
    calls = []

    def racing(con, tdb, after_id, limit):
        out = real(con, tdb, after_id, limit)
        if not calls:                                  # after the wspr read, before the psk read
            writer.execute("INSERT INTO pending_uploads (target_db, target_table, payload_json) "
                           "VALUES ('wspr', 'spots', '{}')")
            writer.execute("INSERT INTO pending_uploads (target_db, target_table, payload_json) "
                           "VALUES ('psk', 'spots', '{}')")
            writer.commit()
        calls.append(tdb)
        return out

    sr._target_rows = racing
    seen, cur = [], 0
    while batch := sr.fetch(cur, 100):
        seen += [r.id for r in batch]
        cur = batch[-1].id
    want = [r[0] for r in writer.execute(
        "SELECT id FROM pending_uploads WHERE target_table = 'spots' "
        "AND target_db IN ('wspr', 'psk') ORDER BY id")]
    assert seen == want
