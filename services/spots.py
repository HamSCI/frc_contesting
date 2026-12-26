"""
Spot data fetching and processing for the HamSCI Dashboard.

Handles SQLite queries for WSPR/FT8/FT4 spots and transforms
raw database rows into structured data for the API responses.

The spots database belongs to frc-spot-store (sigmond/frc-spot-store), which
is its only writer.  The dashboard opens it read-only, one connection per
query, so gunicorn workers and threads never share a connection.
"""

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from time import gmtime, strftime
from urllib.parse import quote

import maidenhead
from flask import current_app

from services.geo import BAD_GRID, zone_lookup
from utils.bands import frequency_to_band


MAX_WINDOW_MINUTES = 1440
WINDOW_ERROR = 'lastInterval must be an integer from 1 to 1440'
AFTER_ID_ERROR = 'after_id must be an integer of 0 or more'
_MAX_ID = 2 ** 63 - 1           # SQLite's largest integer

# The columns of the compact /spots answer: only what browser code reads
# (map_ft.js, states.js, bands.js), plus id and ts for incremental fetches.
MAP_FIELDS = ('id', 'ts', 'time', 'band', 'mode', 'frequency', 'snr', 'drift', 'power',
              'tx_sign', 'tx_lat', 'tx_lon')
TABLE_FIELDS = ('id', 'time', 'band', 'mode', 'cq_zone')
_TABLE_COLUMNS = ('id', 'ts', 'frequency', 'mode', 'grid')
_MAP_COLUMNS = ('id', 'ts', 'frequency', 'mode', 'snr', 'drift', 'power', 'callsign', 'grid')
# Rows per chunk written to the socket: one write per row would cost a
# system call per spot.
_CHUNK_ROWS = 500
_encode = json.JSONEncoder(separators=(',', ':')).encode


def parse_window(last_interval):
    """
    Validate a lastInterval value and return it as minutes.

    Raises ValueError unless it is a plain integer from 1 to 1440.
    """
    if not isinstance(last_interval, str) or not re.fullmatch(r'[0-9]{1,6}', last_interval):
        raise ValueError(WINDOW_ERROR)
    minutes = int(last_interval)
    if not 1 <= minutes <= MAX_WINDOW_MINUTES:
        raise ValueError(WINDOW_ERROR)
    return minutes


def parse_after_id(after_id):
    """
    Validate an after_id value and return it as an int (0 when absent).

    Raises ValueError unless it is a plain integer from 0 to SQLite's largest.
    """
    if after_id is None:
        return 0
    if not isinstance(after_id, str) or not re.fullmatch(r'[0-9]{1,19}', after_id):
        raise ValueError(AFTER_ID_ERROR)
    value = int(after_id)
    if value > _MAX_ID:
        raise ValueError(AFTER_ID_ERROR)
    return value


def _window_start(last_interval):
    """
    The start of the last N minutes, as epoch seconds.

    The start is floored to the minute, so the window matches the one the
    YYMMDD date / HHMM time strings give (a spot at 12:34:50 counts as 1234).

    Raises:
        ValueError: the window is not an integer from 1 to 1440.
    """
    minutes = parse_window(str(last_interval))
    threshold = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    return int(threshold.replace(second=0, microsecond=0).timestamp())


def _connect(path):
    """A read-only connection, or None while the database does not exist yet."""
    if not os.path.exists(path):
        return None
    return sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True, timeout=5)


def _execute(con, sql, params):
    """
    A cursor over the query, or an empty iterator while the spots table does
    not exist yet (frc-spot-store creates it on its first start).  Other
    database errors propagate.
    """
    try:
        return con.execute(sql, params)
    except sqlite3.OperationalError as e:
        if 'no such table' in str(e):
            return iter(())
        raise


def _minute_label(cache, ts):
    """
    The "YYMMDD HHMM" UTC label of epoch second ts, as the old date and time
    columns gave it.  cache maps minute → label: a window holds many spots
    per minute, so each label is formatted once.
    """
    minute = ts // 60
    label = cache.get(minute)
    if label is None:
        label = cache[minute] = strftime('%y%m%d %H%M', gmtime(minute * 60))
    return label


def _window_sql(columns, after=False):
    """
    The window query over the named columns, oldest first.  Parameters: the
    window start, then, when after is set, the id the rows must exceed.  The
    (ts, ...) index serves both: it holds each row's id, so SQLite tests
    id > ? on the index and reads from the table only the rows it sends.
    """
    where = 'ts >= ? AND id > ?' if after else 'ts >= ?'
    return f"SELECT {', '.join(columns)} FROM spots WHERE {where} ORDER BY ts, id"


def _dict_row(cursor, row):
    return {d[0]: v for d, v in zip(cursor.description, row)}


def query_spots(last_interval, columns, as_dicts=False):
    """
    Spots within the last N minutes, oldest first (ts, then id).

    Returns an iterator over the columns (a sequence of names), as tuples,
    or as dicts when as_dicts is set.  It reads the cursor row by row and
    never holds the whole window; the connection stays open until the
    iterator ends or is closed.  The iterator yields nothing while the database or its table does
    not exist yet, as an empty MongoDB collection did.

    query_spots reads the window and the database path at once, from the
    request, so the iterator may run after the request context ends.

    Raises:
        ValueError: the window is not an integer from 1 to 1440.
    """
    return _iter_rows(current_app.config['SPOTS_DB'], _window_sql(columns),
                      (_window_start(last_interval),), as_dicts)


def _iter_rows(path, sql, params, as_dicts):
    con = _connect(path)
    if con is None:
        return
    try:
        if as_dicts:
            con.row_factory = _dict_row
        yield from _execute(con, sql, params)
    finally:
        con.close()


def fetch_spots_for_table(last_interval=15, after_id=0):
    """
    The /tbspots answer for the table page, as an iterator of JSON text chunks
    to stream, in the envelope of fetch_spots_for_map:

        {"v": 1, "fields": TABLE_FIELDS, "rows": [[...], ...],
         "last_id": <int>, "window_start": <epoch s>, "gen": <int>}

    One row per spot, oldest first, values in TABLE_FIELDS order: id, the
    "YYMMDD HHMM" time, band, mode, and the CQ zone of the transmitter's grid
    (None when no zone holds it).  The zone comes from a memo per grid, so a
    window costs one point-in-polygon search per distinct grid, once per
    process.  A spot with a malformed grid is left out.  decodeSpots() in
    static/js/spotfeed.js turns the answer into objects.  after_id, last_id
    and gen work as in fetch_spots_for_map.

    The database opens before this returns, so a database failure raises here,
    ahead of the first byte, and the route answers 500.

    Raises:
        ValueError: the window is not an integer from 1 to 1440.
    """
    start = _window_start(last_interval)
    cq_zones = current_app.config['CQ_ZONES']
    labels, band_of = {}, {}

    def encode(row):
        id_, ts, freq, mode, grid = row
        zone = zone_lookup(grid, cq_zones)
        if zone is BAD_GRID:
            return None
        band = band_of.get(freq)
        if band is None:
            band = band_of[freq] = frequency_to_band(freq)
        return _encode((id_, _minute_label(labels, ts), band, mode, zone))

    head = '{"v":1,"fields":' + _encode(TABLE_FIELDS) + ',"rows":['
    return _window_answer(current_app.config['SPOTS_DB'], start, after_id, _TABLE_COLUMNS, head, encode)


def spot_bins(minutes, bin_sec=900):
    """
    The last `minutes` of spots, counted by SQLite for services/psws.py
    spot_indicators(): an iterator of (frequency, grid, bin, count), one row
    per distinct frequency, grid and bin (bin = ts // bin_sec).  A window
    holds a few hundred such rows, not one per spot.  The band comes from
    frequency (the caller maps it), not from the stored band column, so the
    result cannot depend on which version wrote a row.
    """
    sql = ('SELECT frequency, grid, ts / ? AS bin, count(*) FROM spots WHERE ts >= ? '
           'GROUP BY frequency, grid, bin')
    return _iter_rows(current_app.config['SPOTS_DB'], sql, (bin_sec, _window_start(minutes)), False)


def fetch_spots_for_map(last_interval=15, after_id=0):
    """
    The /spots answer for the map, States and Bands pages, as an iterator of
    JSON text chunks to stream:

        {"v": 1, "rx": {"sign", "lat", "lon"}, "fields": MAP_FIELDS,
         "rows": [[...], ...], "last_id": <int>, "window_start": <epoch s>,
         "gen": <int>}

    One row per spot, oldest first, values in MAP_FIELDS order:
        - id, ts: row id and epoch seconds
        - time: "YYMMDD HHMM"
        - band, mode, frequency (MHz), snr (dB), drift (Hz/min), power (dBm;
          WSPR only, None otherwise)
        - tx_sign, tx_lat, tx_lon: transmitter call and grid centre; a
          malformed grid gives 0, 0, as before

    rx carries the receiver once for the whole answer: the configured
    callsign (RECEIVER_CALLSIGN) and the centre of the configured grid square.
    The spots database no longer stores a receiver callsign per spot.
    With after_id > 0, only the spots with a larger id are sent: what the
    browser lacks after an answer whose last_id was after_id.  last_id is the
    largest id in the store when the answer was read (0 when empty), whether
    or not that spot falls in the window, so the next ask can use it as
    after_id.  gen is the store's generation (frc-spot-store keeps it in
    PRAGMA application_id; 0 while the database does not exist).  It changes
    when the ids may start over, after a full expiry or a re-made file, so a
    browser whose gen differs must fetch the whole window again: its after_id
    may now name a different spot.  A last_id smaller than an earlier one
    means the same.  static/js/spotfeed.js decodeSpots() turns this back into
    the objects the pages read.

    The old answer's dt and sync went unread by every page, so the compact
    answer leaves them out.

    Raises:
        ValueError: the window is not an integer from 1 to 1440.
    """
    start = _window_start(last_interval)
    rxlat, rxlon = maidenhead.to_location(current_app.config['RECEIVER_GRIDSQUARE'])
    # A window holds few distinct grids and frequencies: convert each once.
    where, band_of, labels = {}, {}, {}

    def encode(row):
        id_, ts, freq, mode, snr, drift, power, call, grid = row
        loc = where.get(grid)
        if loc is None:
            try:
                loc = maidenhead.to_location(grid)
            except Exception:
                loc = (0, 0)        # invalid grid square: null island, as before
            where[grid] = loc
        band = band_of.get(freq)
        if band is None:
            band = band_of[freq] = frequency_to_band(freq)
        return _encode((id_, ts, _minute_label(labels, ts), band, mode, freq, snr, drift, power,
                        call, loc[0], loc[1]))

    head = ('{"v":1,"rx":' + _encode({'sign': current_app.config.get('RECEIVER_CALLSIGN'),
                                       'lat': rxlat, 'lon': rxlon})
            + ',"fields":' + _encode(MAP_FIELDS) + ',"rows":[')
    return _window_answer(current_app.config['SPOTS_DB'], start, after_id, _MAP_COLUMNS, head, encode)


def _window_answer(path, start, after_id, columns, head, encode):
    """
    The window's answer as a _WindowAnswer, the database opened and queried
    now, so that a database failure raises before a response starts.  An
    empty answer, last_id 0, while the database does not exist yet.

    The store's largest id, its generation and the window rows come from one
    read transaction, so no spot written in between falls in the gap, and
    the generation matches the ids.
    """
    con = _connect(path)
    if con is None:
        return _WindowAnswer(None, (), 0, head, encode, start)
    try:
        con.execute('BEGIN')
        last_id = next(iter(_execute(con, 'SELECT max(id) FROM spots', ())), (None,))[0] or 0
        gen = con.execute('PRAGMA application_id').fetchone()[0]
        if after_id:
            rows = _execute(con, _window_sql(columns, True), (start, after_id))
        else:
            rows = _execute(con, _window_sql(columns), (start,))
        return _WindowAnswer(con, rows, last_id, head, encode, start, gen)
    except BaseException:
        con.close()
        raise


class _WindowAnswer:
    """
    The JSON text chunks of a window answer: head, the rows as encode()
    gives them, then the tail with last_id, window_start and gen.  encode(row)
    returns json text, or None to skip the row.

    It owns the connection: iterating to the end closes it, and so does
    close(), which werkzeug calls when the response ends, even if iteration
    never started (a generator that never started would skip its finally
    and leave the connection to the garbage collector).
    """

    def __init__(self, con, rows, last_id, head, encode, start, gen=0):
        self._con, self._rows, self._last_id = con, rows, last_id
        self._head, self._encode, self._start = head, encode, start
        self._gen = gen

    def __iter__(self):
        try:
            yield self._head
            buf, sep = [], ''
            for row in self._rows:
                out = self._encode(row)
                if out is None:
                    continue
                buf.append(out)
                if len(buf) >= _CHUNK_ROWS:
                    yield sep + ','.join(buf)
                    buf, sep = [], ','
            if buf:
                yield sep + ','.join(buf)
            yield (f'],"last_id":{self._last_id},"window_start":{self._start},'
                   f'"gen":{self._gen}}}')
        finally:
            self.close()

    def close(self):
        con, self._con = self._con, None
        if con is not None:
            con.close()
