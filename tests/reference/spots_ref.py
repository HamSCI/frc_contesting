# Verbatim copy of services/spots.py at commit 2b1e1a9 (the pre-lean base).
# Later tasks compare the lean rewrite against this reference. Do not edit.
"""
Spot data fetching and processing for the HamSCI Dashboard.

Handles SQLite queries for WSPR/FT8/FT4 spots and transforms
raw database rows into structured data for the API responses.

The spots database belongs to frc-spot-store (sigmond/frc-spot-store), which
is its only writer.  The dashboard opens it read-only, one connection per
query, so gunicorn workers and threads never share a connection.
"""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import maidenhead
from flask import current_app

from services.geo import get_cq_zone
from utils.bands import frequency_to_band


def _build_time_query(last_interval):
    """
    Build an SQL time-range filter.

    Matches rows within the last N minutes.  The threshold is floored to the
    minute, so the window matches the one the YYMMDD date / HHMM time strings
    give (a spot at 12:34:50 counts as 1234).

    Args:
        last_interval: Number of minutes to look back (as int or string).

    Returns:
        tuple: (SQL WHERE clause, parameters), or ("", ()) on error, which
        matches every row.
    """
    try:
        minutes = int(last_interval)
        threshold = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        threshold = threshold.replace(second=0, microsecond=0)
        return " WHERE ts >= ?", (int(threshold.timestamp()),)
    except (ValueError, TypeError, OverflowError):
        return "", ()


def query_spots(last_interval, columns="*"):
    """
    Spots within the last N minutes, newest first, as dicts.

    Returns an empty list while the database or its table does not exist yet
    (frc-spot-store creates both on its first start), as an empty MongoDB
    collection did.  Other database errors propagate.
    """
    path = current_app.config['SPOTS_DB']
    if not os.path.exists(path):
        return []
    where, params = _build_time_query(last_interval)
    con = sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    with closing(con):
        try:
            rows = con.execute(f"SELECT {columns} FROM spots{where} ORDER BY ts DESC, id DESC",
                               params).fetchall()
        except sqlite3.OperationalError as e:
            if 'no such table' in str(e):
                return []
            raise
    return [dict(r) for r in rows]


def fetch_spots_for_table(last_interval=15):
    """
    Fetch WSPR/FT8/FT4 spots for table display with regional aggregation.

    Retrieves recent spots from the spots database and returns simplified data optimized
    for the table view, which groups spots by geographic region and band.
    Includes CQ zone information for regional classification.

    Args:
        last_interval (int): Number of minutes to look back from current time (default: 15)

    Returns:
        list[dict]: List of spot dictionaries containing:
            - id: Row ID, prefixed with "$"
            - band: Amateur radio band (e.g., "20m")
            - grid: Maidenhead grid square (6-character)
            - time: Timestamp in "YYMMDD HHMM" format
            - cq_zone: CQ zone number (1-40)
            - mode: Digital mode ("wspr", "ft8", or "ft4")
    """
    cq_zones = current_app.config['CQ_ZONES']

    # Fetch and sort spots (newest first), then reverse for chronological order
    docs = query_spots(last_interval)
    docs.reverse()

    # Receiver location from configured grid square
    rxlat, rxlon = maidenhead.to_location(current_app.config['RECEIVER_GRIDSQUARE'])

    results = []
    for doc in docs:
        # Convert transmitter grid square to coordinates
        txlat, txlon = maidenhead.to_location(doc.get("grid"))
        # Lookup CQ zone for regional classification
        zone = get_cq_zone(txlat, txlon, cq_zones)
        # Convert frequency to band name
        band = frequency_to_band(doc.get('frequency'))

        results.append({
            "id": f"${doc.get('id')}",
            "band": band,
            "grid": f"{doc.get('grid')}",
            "time": f"{doc.get('date')} {doc.get('time')}",
            "cq_zone": zone,
            "mode": f"{doc.get('mode')}",
        })

    return results


def fetch_spots_for_map(last_interval=15):
    """
    Fetch WSPR/FT8/FT4 spots for map display with full propagation details.

    Retrieves recent spots from the spots database and returns complete data for map visualization,
    including both transmitter and receiver coordinates, signal quality metrics,
    and propagation path information.

    Args:
        last_interval (int): Number of minutes to look back from current time (default: 15)

    Returns:
        list[dict]: List of spot dictionaries containing:
            - tx_sign: Transmitter callsign
            - tx_lat, tx_lon: Transmitter coordinates (decimal degrees)
            - rx_sign: Receiver callsign
            - rx_lat, rx_lon: Receiver coordinates (decimal degrees)
            - frequency: Frequency in MHz
            - band: Amateur radio band
            - mode: Digital mode (wspr/ft8/ft4)
            - snr: Signal-to-noise ratio in dB
            - drift: Frequency drift in Hz/minute
            - power: Transmit power in dBm (WSPR only; may be absent for older
              documents ingested before storedb.py captured this field)
            - dt: Decode time offset in seconds (WSPR only)
            - sync: Decoder sync quality metric (WSPR only)
            - time: Timestamp in "YYMMDD HHMM" format

    Notes:
        - Invalid grid squares default to 0,0 coordinates (equator/prime meridian)
        - Client-side filtering handles band/country/zone filtering
        - power/dt/sync are None for documents stored before this field set
          was added to storedb.py's parser
    """
    # Fetch and sort spots (newest first), then reverse for chronological order
    docs = query_spots(last_interval)
    docs.reverse()

    # Receiver location from configured grid square
    rxlat, rxlon = maidenhead.to_location(current_app.config['RECEIVER_GRIDSQUARE'])

    results = []
    for doc in docs:
        # Attempt to convert transmitter grid to coordinates
        try:
            txlat, txlon = maidenhead.to_location(doc.get("grid"))
        except Exception:
            # Invalid grid square, use default coordinates (ocean/null island)
            txlat, txlon = 0, 0

        results.append({
            "drift": doc.get("drift"),
            "frequency": doc.get("frequency"),
            "band": frequency_to_band(doc.get("frequency")),
            "mode": doc.get("mode"),
            "rx_lat": rxlat,
            "rx_lon": rxlon,
            "rx_sign": doc.get('rx_callsign'),
            "snr": doc.get("snr"),
            "power": doc.get("power"),
            "dt": doc.get("dt"),
            "sync": doc.get("sync"),
            "time": f"{doc.get('date')} {doc.get('time')}",
            "tx_lat": txlat,
            "tx_lon": txlon,
            "tx_sign": doc.get('callsign'),
        })

    return results
