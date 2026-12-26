"""Daemon ingest-loop tests with an in-memory fake sink and a temp SQLite spots store."""

import copy
import sqlite3
from datetime import datetime, timezone

import pytest

from frc_spot_store.config import DEFAULTS, deep_merge, load_config
from frc_spot_store.daemon import Daemon
from frc_spot_store.sink import SinkRow
from frc_spot_store.store import SpotStore

from test_translate import FT8, WSPR


class FakeSink:
    def __init__(self, rows):
        self.rows = rows

    def fetch(self, after_id, limit):
        return [r for r in self.rows if r.id > after_id][:limit]

    def id_bounds(self):
        ids = [r.id for r in self.rows]
        return (min(ids), max(ids)) if ids else (0, 0)

    def table_max_id(self):
        return max((r.id for r in self.rows), default=0)

    def min_ids(self):
        out = {}
        for r in self.rows:
            out[r.target_db] = min(out.get(r.target_db, r.id), r.id)
        return out

    def close(self):
        pass


class SqliteStore(SpotStore):
    """The real store on a temp file, plus a spot_key → row view for asserts."""

    def __init__(self, path):
        super().__init__(str(path), retention_days=0)
        self.ensure_indexes()

    @property
    def docs(self):
        """Rows keyed as the old spot_key was: mode|slot|call|band."""
        self.conn.row_factory = sqlite3.Row
        try:
            return {f"{r['mode']}|{datetime.fromtimestamp(r['ts'], timezone.utc):%Y%m%dT%H%M%S}|"
                    f"{r['callsign']}|{r['band']}": dict(r)
                    for r in self.conn.execute('SELECT * FROM spots')}
        finally:
            self.conn.row_factory = None


class FailingStore:
    def write(self, docs):
        raise RuntimeError('disk full')


def make_daemon(tmp_path, rows, store, batch_size=2000):
    cfg = deep_merge(DEFAULTS, {'state': {'dir': str(tmp_path)},
                                'sink': {'batch_size': batch_size},
                                'station': {'rx_callsign': 'W3USR/06'}})
    d = Daemon(cfg)
    d.sink = FakeSink(rows)
    d.store = store
    d.store_health = 'ok'
    d.last_id = 0
    return d


def wspr(snr, call='N3FXU'):
    p = copy.deepcopy(WSPR)
    p.update(snr_db=snr, callsign=call)
    return p


def test_keeps_strongest_duplicate_and_advances_cursor(tmp_path):
    rows = [SinkRow(1, 'wspr', wspr(-25)), SinkRow(2, 'wspr', wspr(-12)),
            SinkRow(3, 'wspr', wspr(-20)), SinkRow(4, 'psk', FT8),
            SinkRow(5, 'psk', {**FT8, 'grid': 'RR73'}), SinkRow(6, 'wspr', None)]
    store = SqliteStore(tmp_path / 'spots.db')
    d = make_daemon(tmp_path, rows, store)
    d._drain()
    assert len(store.docs) == 2
    assert store.docs['wspr|20261008T044600|N3FXU|40m']['snr'] == -12
    assert d.last_id == 6 and d.cursor.load() == 6
    snap = d.snapshot()
    assert snap['counters']['inserted'] == 2
    assert snap['counters']['duplicate'] == 2
    assert snap['counters']['no_grid'] == 1
    assert snap['counters']['bad_json'] == 1


def test_batches_and_reingest_is_idempotent(tmp_path):
    rows = [SinkRow(i, 'wspr', wspr(-20, call=f'K{i}AA')) for i in range(1, 8)]
    store = SqliteStore(tmp_path / 'spots.db')
    d = make_daemon(tmp_path, rows, store, batch_size=3)
    d._drain()
    assert len(store.docs) == 7 and d.last_id == 7
    d.last_id = 0            # replay everything
    d._drain()
    assert len(store.docs) == 7


def test_cursor_does_not_advance_when_store_fails(tmp_path):
    rows = [SinkRow(10, 'wspr', wspr(-20))]
    d = make_daemon(tmp_path, rows, FailingStore())
    d.cursor.save(0)
    with pytest.raises(RuntimeError):
        d._drain()
    assert d.last_id == 0 and d.cursor.load() == 0


def test_gap_detected_per_target(tmp_path):
    rows = [SinkRow(50, 'psk', FT8), SinkRow(20, 'wspr', wspr(-20))]
    d = make_daemon(tmp_path, rows, SqliteStore(tmp_path / 'spots.db'))
    d.last_id = 30           # psk rows 31..49 were trimmed before we read them
    d._check_gap()
    assert d.counters['gap_psk'] == 1 and 'gap_wspr' not in d.counters
    d._check_gap()           # reported once per cursor position
    assert d.counters['gap_psk'] == 1


def test_malformed_row_is_skipped_not_wedged(tmp_path):
    rows = [SinkRow(1, 'wspr', ['not', 'a', 'dict']),
            SinkRow(2, 'wspr', {**wspr(-20), 'callsign': 12345, 'drift_hz_per_s': 'x'}),
            SinkRow(3, 'wspr', {**wspr(-20), 'snr_db': float('inf')}),
            SinkRow(4, 'psk', FT8)]
    store = SqliteStore(tmp_path / 'spots.db')
    d = make_daemon(tmp_path, rows, store)
    d._drain()
    assert d.last_id == 4
    assert d.counters['translate_error'] >= 2
    assert 'psk' not in d.counters and len(store.docs) >= 1


def test_rebuilt_sink_resets_cursor(tmp_path):
    rows = [SinkRow(1, 'wspr', wspr(-20)), SinkRow(2, 'psk', FT8)]
    store = SqliteStore(tmp_path / 'spots.db')
    d = make_daemon(tmp_path, rows, store)
    d.last_id = 900000        # cursor from the old, larger sink
    d._drain()
    assert d.counters['sink_reset'] == 1
    assert d.last_id == 2 and len(store.docs) == 2


def test_defaults_seven_days_and_fifteen_second_poll(tmp_path):
    cfg = load_config(tmp_path / 'absent.toml')
    assert cfg['store']['retention_days'] == 7
    assert cfg['sink']['poll_interval_sec'] == 15.0
    old = tmp_path / 'old.toml'
    old.write_text('[mongodb]\nretention_days = 3\n')
    assert load_config(old)['store']['retention_days'] == 3


def migrated_daemon(tmp_path, rows):
    from test_store import make_v1
    path = tmp_path / 'frc' / 'spots.db'
    make_v1(str(path)).close()
    cfg = deep_merge(DEFAULTS, {'state': {'dir': str(tmp_path)},
                                'store': {'path': str(path)},
                                'station': {'rx_callsign': 'W3USR/06'}})
    d = Daemon(cfg)
    d.sink = FakeSink(rows)
    d.cursor.save(9999)           # the old store's cursor, far past the oldest row
    return d, path


def test_migrated_store_refills_from_the_start_of_the_sink(tmp_path):
    import os
    # wspr keeps ~24 h, psk ~1 h: psk's oldest row sits far above wspr's.
    rows = [SinkRow(10, 'wspr', wspr(-20)), SinkRow(11, 'wspr', wspr(-20, 'K1ABC')),
            SinkRow(500, 'psk', FT8)]
    d, path = migrated_daemon(tmp_path, rows)
    assert d._connect_store()
    assert d.last_id == 0 and d.cursor.load() == 0
    d._drain()
    assert d.store.count() == 3 and d.last_id == 500
    assert any('.v1-' in p for p in os.listdir(path.parent))
    # Nothing was lost: no gap warning for either target.
    assert d.counters.get('gap_psk', 0) == 0 and d.counters.get('gap_wspr', 0) == 0


def test_crash_after_rename_still_refills_on_next_start(tmp_path, monkeypatch):
    from frc_spot_store import store as store_mod
    rows = [SinkRow(10, 'wspr', wspr(-20)), SinkRow(11, 'wspr', wspr(-20, 'K1ABC')),
            SinkRow(500, 'psk', FT8)]
    d, path = migrated_daemon(tmp_path, rows)
    d.cursor.save(450)            # old store had read wspr, not yet psk 500
    real = store_mod.SpotStore.ensure_indexes

    def crash(self):
        real(self)                # the new file now carries user_version 2
        raise RuntimeError('killed after the rename, before the cursor reset')

    monkeypatch.setattr(store_mod.SpotStore, 'ensure_indexes', crash)
    assert not d._connect_store()                      # the process dies here
    monkeypatch.setattr(store_mod.SpotStore, 'ensure_indexes', real)
    d2 = Daemon(d.cfg)                                 # systemd restarts it
    d2.sink = FakeSink(rows)
    assert d2._connect_store()
    d2._init_cursor()
    d2._drain()
    assert d2.store.count() == 3 and d2.last_id == 500


class BrokenSink(FakeSink):
    def _fail(self, *a):
        raise sqlite3.OperationalError('unable to open database file')
    fetch = id_bounds = table_max_id = min_ids = _fail


def test_sink_error_during_migration_is_not_a_store_error(tmp_path):
    d, _ = migrated_daemon(tmp_path, [])
    d.sink = BrokenSink([])
    assert d._connect_store()
    assert d.store_health == 'ok' and not (d.last_error or '').startswith('store:')
    assert d.cursor.load() == 0                        # the refill stays planned


def test_migration_log_says_the_old_file_can_be_deleted(tmp_path, caplog):
    import logging
    d, path = migrated_daemon(tmp_path, [])
    with caplog.at_level(logging.WARNING):
        assert d._connect_store()
    msg = next(r.getMessage() for r in caplog.records if 'old-schema' in r.getMessage())
    assert d.store.migrated_from in msg
    assert 'can be deleted' in msg
