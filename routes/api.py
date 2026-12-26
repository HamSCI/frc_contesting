"""
JSON API routes for the HamSCI Dashboard.

Provides REST endpoints for fetching spot data in JSON format,
consumed by the frontend JavaScript (map_ft.js, table_ft.js).
"""

import time

from flask import Blueprint, Response, current_app, jsonify, request

import maidenhead

from services.psws import spot_indicators, timestd_doppler
from services.spacewx import spacewx
from services.spots import (AFTER_ID_ERROR, WINDOW_ERROR, fetch_spots_for_map, fetch_spots_for_table,
                            parse_after_id, parse_window, spot_bins)
from utils.bands import frequency_to_band

api_bp = Blueprint('api', __name__)


def _window():
    """The lastInterval query parameter (default 15) as minutes, or None if invalid."""
    try:
        return parse_window(request.args.get('lastInterval', '15'))
    except ValueError:
        return None


def _bad_window():
    return jsonify(error=WINDOW_ERROR), 400


def _after_id():
    """The after_id query parameter (default 0: every spot) as an int, or None if invalid."""
    try:
        return parse_after_id(request.args.get('after_id'))
    except ValueError:
        return None


def _bad_after_id():
    return jsonify(error=AFTER_ID_ERROR), 400


@api_bp.route('/config')
def config():
    return jsonify({
        'receiver_callsign': current_app.config.get('RECEIVER_CALLSIGN', 'Unknown'),
        'receiver_grid': current_app.config.get('RECEIVER_GRIDSQUARE', 'Unknown'),
    })


@api_bp.route('/api/time')
def server_time():
    """The server's clock (UTC ms).  The FT8/FT4 decoder (ft8.js) times its
    15 s / 7.5 s slots against this rather than the browser's own clock,
    which is often seconds off; a ka9q station is NTP- or GPS-disciplined."""
    resp = jsonify({'t_ms': time.time() * 1000})
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@api_bp.route('/spots')
def spots():
    """
    REST API endpoint: Fetch spots for map display.

    Query Parameters:
        lastInterval (str): Minutes to look back (default: "15")
        after_id (str): Send only spots with a larger id (default: "0", all);
            the last_id of an earlier answer.  Integer >= 0, else 400.

    Returns:
        JSON, streamed: the compact answer {"v", "rx", "fields", "rows",
        "last_id", "window_start", "gen"} — see services.spots.fetch_spots_for_map.
        The browser decodes it with decodeSpots() in static/js/spotfeed.js.

    Example:
        GET /spots?lastInterval=30
        Returns spots from the last 30 minutes
    """
    minutes = _window()
    if minutes is None:
        return _bad_window()
    after_id = _after_id()
    if after_id is None:
        return _bad_after_id()
    return Response(fetch_spots_for_map(minutes, after_id), mimetype='application/json')


@api_bp.route('/tbspots')
def tbspots():
    """
    REST API endpoint: Fetch spots for table display.

    Optimized endpoint for table view: the compact, streamed answer of /spots
    with the fields id, time, band, mode, cq_zone.

    Query Parameters:
        lastInterval (str): Minutes to look back (default: "15")
        after_id (str): As for /spots.

    Returns:
        JSON, streamed: {"v", "fields", "rows", "last_id", "window_start", "gen"} — see
        services.spots.fetch_spots_for_table.  Decode with decodeSpots().

    Example:
        GET /tbspots?lastInterval=15
        Returns spots from the last 15 minutes formatted for table view
    """
    minutes = _window()
    if minutes is None:
        return _bad_window()
    after_id = _after_id()
    if after_id is None:
        return _bad_after_id()
    return Response(fetch_spots_for_table(minutes, after_id), mimetype='application/json')


@api_bp.route('/api/spacewx')
def space_weather():
    """
    Space-weather summary from NOAA SWPC (#73): GOES X-ray class, protons,
    Kp, solar wind, IMF Bt/Bz, F10.7, the R/S/G scales and recent alerts.

    Fetched and cached on the server; values carry their own timestamps, so
    without internet they go stale and the UI says so.  Returns
    {"enabled": false} when SPACEWX_ENABLED=0.
    """
    return jsonify(spacewx.summary())


@api_bp.route('/api/aurora')
def aurora():
    """OVATION aurora probability grid (cells >= 5 %: [lon, lat, percent])."""
    return jsonify(spacewx.aurora())


@api_bp.route('/api/psws')
def psws():
    """
    Local PSWS measurements (#74), no internet needed: hf-timestd WWV/WWVH/CHU
    Doppler and SNR, per-band spot count and farthest spot per 15 min, and
    the per-band noise floor kept by the frc-dashboard supervisor.  Each part
    reports "available": false (and is hidden by the UI) when its source is
    missing.
    """
    from routes.waterfall import _control_get
    try:
        status, noise = _control_get('/x/frc-dashboard/noise', timeout=3.0)
        if status != 200 or not any(noise.get('bands', {}).values()):
            noise = {'available': False, **({'reason': 'no history yet'} if status == 200 else {})}
        else:
            noise = {'available': True, **noise}
    except (OSError, ValueError, IndexError):
        noise = {'available': False, 'reason': 'supervisor unavailable'}
    return jsonify({
        'timestd': timestd_doppler(),
        'spots': spot_indicators(spot_bins,
                                 current_app.config['RECEIVER_GRIDSQUARE'],
                                 maidenhead.to_location, frequency_to_band),
        'noise': noise,
        'magnetometer': {'available': False},
    })
