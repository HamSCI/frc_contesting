"""Fixture spots databases for the dashboard tests: one spot list, two schemas.

write_spots() stores the list twice: through frc-spot-store's SpotStore (the
current, slim schema) at `path`, which the code under test reads, and in the
old 24-column v1 schema at v1_path(path), which tests/reference reads.
"""
import os
import sqlite3
import sys
from contextlib import contextmanager

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'sigmond', 'frc-spot-store', 'src'))
from frc_spot_store.store import SpotStore  # noqa: E402

RX_CALL = 'W3USR/06'

# The v1 table as frc-spot-store created it before the slim schema.
V1_DDL = (
    'CREATE TABLE spots (id INTEGER PRIMARY KEY, callsign TEXT, rx_callsign TEXT, grid TEXT, '
    'frequency REAL, band TEXT, mode TEXT, date TEXT, time TEXT, ts INTEGER NOT NULL, '
    'snr INTEGER, drift INTEGER, power INTEGER, dt REAL, sync REAL, jobtype INTEGER, '
    'decodetype INTEGER, score INTEGER, message TEXT, reporter_id TEXT, radiod_id TEXT, '
    'decoder TEXT, source TEXT, spot_key TEXT NOT NULL)',
    'CREATE UNIQUE INDEX spots_spot_key ON spots (spot_key)',
    'CREATE INDEX spots_ts ON spots (ts)',
)
_V1_COLS = ('callsign', 'rx_callsign', 'grid', 'frequency', 'band', 'mode', 'date', 'time', 'ts',
            'snr', 'drift', 'power', 'dt', 'sync', 'spot_key')


def v1_path(path):
    return f'{path}.v1ref'


def _docs(rows):
    """(callsign, UTC datetime, grid, MHz, mode, snr) tuples → store docs."""
    out = []
    for call, ts, grid, mhz, mode, snr in rows:
        out.append({
            'callsign': call, 'rx_callsign': RX_CALL, 'grid': grid, 'frequency': mhz,
            'band': 'x', 'mode': mode, 'date': ts.strftime('%y%m%d'), 'time': ts.strftime('%H%M'),
            'ts': int(ts.timestamp()), 'snr': snr, 'drift': 1 if mode == 'wspr' else None,
            'power': 23 if mode == 'wspr' else None, 'dt': -0.4,
            'sync': 0.25 if mode == 'wspr' else None,
            'spot_key': f'{mode}|{ts:%Y%m%dT%H%M%S}|{call}|x',
        })
    return out


def write_spots(path, rows):
    """Store rows at path (current schema) and at v1_path(path) (v1 schema), in the same order."""
    # Insert out of time order: the API must still sort by time.
    docs = _docs(rows)[::-1]
    store = SpotStore(str(path), retention_days=0)
    store.ensure_indexes()
    store.write(docs)
    store.close()
    if os.path.exists(v1_path(path)):
        os.remove(v1_path(path))
    con = sqlite3.connect(v1_path(path))
    for stmt in V1_DDL:
        con.execute(stmt)
    con.executemany(f"INSERT OR IGNORE INTO spots ({', '.join(_V1_COLS)}) "
                    f"VALUES ({', '.join(':' + c for c in _V1_COLS)})", docs)
    con.commit()
    con.close()


@contextmanager
def reference_db(app):
    """An app context whose SPOTS_DB is the v1 copy, for tests/reference."""
    with app.app_context():
        new = app.config['SPOTS_DB']
        app.config['SPOTS_DB'] = v1_path(new)
        try:
            yield
        finally:
            app.config['SPOTS_DB'] = new
