"""
Read-only tail of sigmond's shared sink (/var/lib/sigmond/sink.db).

The sink is a SQLite WAL database with one table, ``pending_uploads``.
Producers append rows; hs-uploader reads them with its own cursor
(``delete_on_commit = false``) and ``smd admin storage trim`` deletes rows
by age.  We are just another reader: we remember the highest ``id`` we have
stored and ask for rows above it.  ``id`` is AUTOINCREMENT and SQLite has a
single writer, so a visible id N means every committed id < N is visible.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from typing import Optional

SPOT_TARGETS = ('wspr', 'psk')


@dataclass
class SinkRow:
    id: int
    target_db: str
    payload: Optional[dict]


class SinkReader:
    def __init__(self, path: str):
        self.path = path
        self._conn: Optional[sqlite3.Connection] = None
        self._ino: Optional[int] = None

    def _connect(self) -> sqlite3.Connection:
        # If the sink file was replaced (rebuilt/restored), an open handle
        # would keep reading the old unlinked inode forever: reopen.
        try:
            ino = os.stat(self.path).st_ino
        except OSError:
            ino = None
        if self._conn is not None and ino != self._ino:
            self.close()
        if self._conn is None:
            self._ino = ino
            # mode=ro: never write the sink.  WAL readers still need the
            # -shm sidecar, which is group-writable by `sigmond`.
            self._conn = sqlite3.connect(f'file:{self.path}?mode=ro', uri=True,
                                         timeout=10.0, check_same_thread=False)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    def _query(self, sql: str, params=()) -> list:
        try:
            return self._connect().execute(sql, params).fetchall()
        except sqlite3.Error:
            # Drop the handle so the next call reconnects (sink recreated,
            # transient lock, etc.), then let the caller see the error.
            self.close()
            raise

    # Per-target ORDER BY id LIMIT 1 rides idx_pending_uploads_target
    # (target_db, target_table, id); MIN/MAX with a WHERE would scan the table.
    _EDGE = ('SELECT id FROM pending_uploads WHERE target_db = ? '
             "AND target_table = 'spots' ORDER BY id {} LIMIT 1")

    def _edge(self, tdb: str, order: str) -> Optional[int]:
        row = self._query(self._EDGE.format(order), (tdb,))
        return row[0][0] if row else None

    def id_bounds(self) -> tuple[int, int]:
        """(min id, max id) over spot rows; (0, 0) when empty."""
        lo = [v for t in SPOT_TARGETS if (v := self._edge(t, 'ASC')) is not None]
        hi = [v for t in SPOT_TARGETS if (v := self._edge(t, 'DESC')) is not None]
        return (min(lo) if lo else 0, max(hi) if hi else 0)

    def table_max_id(self) -> int:
        """Highest id of any row (rowid max: O(1)); 0 when empty."""
        return self._query('SELECT MAX(id) FROM pending_uploads')[0][0] or 0

    def min_ids(self) -> dict[str, int]:
        """Oldest surviving spot row id per target_db (trim is per-target)."""
        return {t: v for t in SPOT_TARGETS if (v := self._edge(t, 'ASC')) is not None}

    # One query per target: each is a range read on idx_pending_uploads_target
    # (target_db, target_table, id), already in id order.  A single query with
    # target_db IN (...) would need a temp B-tree to merge the two ranges.
    _FETCH = ('SELECT id, target_db, payload_json FROM pending_uploads '
              "WHERE target_db = ? AND target_table = 'spots' AND id > ? "
              'ORDER BY id LIMIT ?')

    def plan_queries(self) -> list[tuple[str, tuple]]:
        """The SQL this reader runs, with sample parameters (for plan checks)."""
        return [(self._FETCH, ('wspr', 0, 100))] + [
            (self._EDGE.format(o), ('wspr',)) for o in ('ASC', 'DESC')]

    def _target_rows(self, con, tdb: str, after_id: int, limit: int) -> list:
        return con.execute(self._FETCH, (tdb, after_id, limit)).fetchall()

    def fetch(self, after_id: int, limit: int) -> list[SinkRow]:
        """The next `limit` spot rows above after_id, in id order, over both targets."""
        try:
            con = self._connect()
            rows = []
            # One read transaction: both targets see the same snapshot.  Read
            # one after the other in autocommit, a wspr row committed between
            # the reads could sit below a psk row the second read returns, and
            # the cursor would skip it.
            con.execute('BEGIN')
            try:
                for tdb in SPOT_TARGETS:
                    rows += self._target_rows(con, tdb, after_id, limit)
            finally:
                con.rollback()
        except sqlite3.Error:
            self.close()
            raise
        rows.sort()
        out = []
        for rid, tdb, pj in rows[:limit]:
            try:
                payload = json.loads(pj)
            except (TypeError, ValueError):
                payload = None
            out.append(SinkRow(rid, tdb, payload))
        return out
