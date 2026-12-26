"""SQLite writer for the dashboard's spots table (default /var/lib/frc/spots.db).

frc-spot-store is the only writer.  The dashboard opens the same file
read-only (``mode=ro``); WAL lets those readers run while a batch commits.

The table keeps only what the dashboard reads.  The dashboard derives the
YYMMDD / HHMM strings from ``ts``, and the receiver callsign from its own
configuration.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import time
from datetime import datetime, timezone

# Schema version, kept in PRAGMA user_version.  Version 1 (no user_version)
# had 24 columns and a separate spot_key and ts index.
SCHEMA_VERSION = 2

# The stored fields, in table order.  `ts` is the spot time in integer epoch
# seconds (UTC); the time windows and retention filter on it.
COLUMNS = (
    ('ts',        'INTEGER NOT NULL'),
    ('callsign',  'TEXT'),
    ('grid',      'TEXT'),
    ('frequency', 'REAL'),
    ('band',      'TEXT'),
    ('mode',      'TEXT'),
    ('snr',       'INTEGER'),
    ('drift',     'INTEGER'),
    ('power',     'INTEGER'),
)
_NAMES = [c for c, _ in COLUMNS]

# One index only: the unique key.  It makes a re-ingested spot a no-op, and
# because it leads with ts it also serves the dashboard's time windows and
# the retention sweep.  (ts, callsign, mode, band) keeps exactly the spots the
# old spot_key "mode|YYYYMMDDTHHMMSS|callsign|band" kept.
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS spots (\n'
    '    id INTEGER PRIMARY KEY,\n'
    + ',\n'.join(f'    {c} {t}' for c, t in COLUMNS)
    + ',\n    UNIQUE (ts, callsign, mode, band))',
    f'PRAGMA user_version = {SCHEMA_VERSION}',
)
_INSERT = (f"INSERT OR IGNORE INTO spots ({', '.join(_NAMES)}) "
           f"VALUES ({', '.join(':' + c for c in _NAMES)})")

# PRAGMA application_id carries the store's generation: a random non-zero
# 31-bit value that changes whenever the ids may start over.  SQLite gives a
# new row max(id)+1, so once the table empties (full expiry) or the file is
# re-made, ids repeat.  The dashboard sends the generation as "gen", and a
# browser whose generation differs fetches the whole window again instead of
# asking for ids after one that now names a different spot.  The schema keeps
# user_version 2: a v2 file without a generation (0) gets one on open.


def new_generation() -> int:
    return secrets.randbelow(2 ** 31 - 1) + 1


# Retention runs from write() at most this often, not per row or per batch.
RETENTION_EVERY_SEC = 3600

# SQLite truncates the WAL back to this size after a checkpoint resets it.
JOURNAL_SIZE_LIMIT = 16 * 1024 * 1024


def _row(doc: dict) -> dict:
    row = {c: doc.get(c) for c in _NAMES}
    if isinstance(row['ts'], datetime):
        row['ts'] = int(row['ts'].timestamp())
    return row


def _old_schema(path: str) -> bool:
    """True when path holds a spots table older than SCHEMA_VERSION."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False
    con = sqlite3.connect(path, timeout=10)
    try:
        version = con.execute('PRAGMA user_version').fetchone()[0]
        has_spots = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' "
                                "AND name = 'spots'").fetchone() is not None
        if version >= SCHEMA_VERSION or not has_spots:
            return False
        # Fold the WAL into the main file, so the renamed copy stands alone
        # whenever no reader holds the WAL open.
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        return True
    finally:
        con.close()


def _set_aside(path: str) -> str:
    """Rename path (and any -wal / -shm) to path.v1-YYYYMMDD; return the new name."""
    base = f"{path}.v1-{datetime.now(timezone.utc):%Y%m%d}"
    dest, n = base, 1
    while os.path.exists(dest):
        n += 1
        dest = f'{base}.{n}'
    # The main file first: from then on the dashboard finds no file and
    # shows no spots until the new one exists.  All three move before the new
    # file is created, so no stale -wal is ever replayed into it.
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(path + ext):
            os.replace(path + ext, dest + ext)
    return dest


class SpotStore:
    # expire() bounds: rows per DELETE transaction, rows per call, and pages
    # per incremental_vacuum step and per call.  After a long outage one
    # sweep would otherwise delete days of rows in one transaction, stall
    # ingest and swell the WAL; the remainder runs on the next write() calls.
    expire_chunk_rows = 5000
    expire_max_rows = 50000
    vacuum_chunk_pages = 256
    vacuum_max_pages = 4096

    def __init__(self, path: str, retention_days: int, on_migrate=None):
        """on_migrate(), when given, runs before an old-schema file is set
        aside: the daemon saves its cursor reset there, so a crash at any
        later point still refills the new file on the next start."""
        self.path = path
        self.retention_days = int(retention_days or 0)
        self._schema_ok = False
        self._last_expire = 0.0
        self._expire_pending = False
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        # An old-schema file is set aside, not converted: the new file starts
        # empty and the daemon refills it from the sink.
        self.migrated_from = None
        if _old_schema(path):
            if on_migrate is not None:
                on_migrate()
            self.migrated_from = _set_aside(path)
        self.conn = sqlite3.connect(path, timeout=10)
        # Takes effect only on a new, empty file (before the first table).
        self.conn.execute('PRAGMA auto_vacuum = INCREMENTAL')
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute(f'PRAGMA journal_size_limit = {JOURNAL_SIZE_LIMIT}')
        # Under WAL, NORMAL survives a crash of this process.  A power loss
        # can drop the last commits; the cursor is saved after the commit, so
        # those rows are re-read from the sink if it still holds them.
        self.conn.execute('PRAGMA synchronous=NORMAL')

    def ping(self) -> None:
        self.conn.execute('SELECT 1').fetchone()

    def ensure_indexes(self) -> None:
        """Create the spots table and its unique index (idempotent)."""
        if self._schema_ok:
            return
        with self.conn:
            for stmt in SCHEMA:
                self.conn.execute(stmt)
            if self.generation() == 0:
                self._new_generation()
        self._schema_ok = True

    def generation(self) -> int:
        """The store generation (see new_generation); 0 before ensure_indexes()."""
        return self.conn.execute('PRAGMA application_id').fetchone()[0]

    def _new_generation(self) -> None:
        self.conn.execute(f'PRAGMA application_id = {new_generation()}')

    def expire(self, now: float | None = None) -> int:
        """Delete spots older than retention_days (0 keeps forever).  Returns # deleted.

        Deletes in chunks of expire_chunk_rows, each its own transaction, and
        at most expire_max_rows per call.  Then hands the freed pages back to
        the file system, vacuum_chunk_pages at a time: incremental_vacuum
        moves them to the end of the file, and the checkpoint truncates it.
        Work left over sets _expire_pending, and the next write() resumes it.
        """
        if self.retention_days <= 0:
            return 0
        cutoff = int((time.time() if now is None else now) - self.retention_days * 86400)
        deleted = 0
        more = False
        while deleted < self.expire_max_rows:
            n = min(self.expire_chunk_rows, self.expire_max_rows - deleted)
            with self.conn:
                k = self.conn.execute(
                    'DELETE FROM spots WHERE id IN '
                    '(SELECT id FROM spots WHERE ts < ? ORDER BY ts LIMIT ?)', (cutoff, n)).rowcount
            deleted += k
            if k < n:
                break
        else:
            more = True
        if deleted and self.conn.execute('SELECT 1 FROM spots LIMIT 1').fetchone() is None:
            # The ids start over at 1 now: a new generation tells the
            # dashboard's browsers so.
            with self.conn:
                self._new_generation()
        pages = 0
        while pages < self.vacuum_max_pages and self._free_pages():
            self.conn.execute(f'PRAGMA incremental_vacuum({int(self.vacuum_chunk_pages)})').fetchall()
            self.conn.commit()
            pages += self.vacuum_chunk_pages
        if deleted or pages:
            # PASSIVE: never waits on dashboard readers; a checkpoint they
            # block finishes on a later sweep or SQLite's auto-checkpoint.
            self.conn.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchall()
        self._expire_pending = more or self._free_pages() > 0
        return deleted

    def _free_pages(self) -> int:
        return self.conn.execute('PRAGMA freelist_count').fetchone()[0]

    def write(self, docs: list[dict]) -> int:
        """Insert docs by (ts, callsign, mode, band) (first write wins).  Returns # inserted."""
        now = time.time()
        if self._expire_pending or now - self._last_expire >= RETENTION_EVERY_SEC:
            self.expire(now)
            self._last_expire = now
        if not docs:
            return 0
        before = self.conn.total_changes
        with self.conn:
            self.conn.executemany(_INSERT, [_row(d) for d in docs])
        return self.conn.total_changes - before

    def count(self) -> int:
        return self.conn.execute('SELECT count(*) FROM spots').fetchone()[0]

    def close(self) -> None:
        self.conn.close()
