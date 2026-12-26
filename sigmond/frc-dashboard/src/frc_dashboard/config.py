"""
Native config for frc-dashboard (CLIENT-CONTRACT §1).

/etc/frc-dashboard/frc-dashboard-config.toml holds only the web-server knobs.
Station identity defaults to sigmond's coordination.env (STATION_*).  The
spots come from the SQLite file frc-spot-store writes (FRC_SPOTS_DB, default
/var/lib/frc/spots.db), which the app opens read-only.
"""

from __future__ import annotations

import copy
import logging
import os
import tomllib
from pathlib import Path

CLIENT = 'frc-dashboard'
log = logging.getLogger(CLIENT)
CONFIG_PATH = Path(os.environ.get('FRC_DASHBOARD_CONFIG', f'/etc/{CLIENT}/{CLIENT}-config.toml'))
SPOTS_DB_DEFAULT = '/var/lib/frc/spots.db'
COORDINATION_ENV_PATH = Path('/etc/sigmond/coordination.env')

# sigmond/frc-dashboard/src/frc_dashboard/config.py → repository root
DEFAULT_APP_ROOT = Path(__file__).resolve().parents[4]

DEFAULTS: dict = {
    'server': {
        # One gunicorn worker on a unix socket; the station's nginx serves
        # it at /frc/.  Eight threads cover the page's polls plus the
        # listen-audio streams (max_listeners below).
        'socket': '/run/frc-dashboard/gunicorn.sock',
        'workers': 1,
        'threads': 8,
        'timeout_sec': 120,
    },
    'station': {
        # Blank → STATION_REPORTER_ID / STATION_CALL and STATION_GRID
        'callsign': '',
        'grid_square': '',
    },
    'app': {
        # Blank → the frc_contesting checkout that contains this client
        'root': '',
    },
    'waterfall': {
        # Contest-band waterfalls from radiod spectrum channels (ka9q-python).
        # Channels exist only while someone has the Waterfall tab open.
        'enabled': True,
        'radiod_status': '',        # blank → SIGMOND_RADIOD_STATUS
        'bands': '160m,80m,40m,20m,15m,10m',
        'bins': 800,                # max per band; actual is FFT-size optimised
        'poll_sec': 2.0,            # one waterfall row per poll
        'averaging': 2,             # FFTs per row; 2 x 6 bands / 2 s = 0 radiod drops
        'idle_timeout_sec': 60,     # remove radiod channels after this idle time
        'history_rows': 1800,       # 60 min at 2 s/row; memory only (~1.4 MB/band), no radiod cost
    },
    'fullspan': {
        # Full HF tab: one radiod spectrum channel over lo_hz..hi_hz (0-30 MHz),
        # only while someone has that tab open.
        'enabled': True,
        'radiod_status': '',        # blank → SIGMOND_RADIOD_STATUS
        'lo_hz': 0,
        'hi_hz': 30_000_000,
        'bins': 4000,               # max; at 129.6 MS/s → 4000 x 7.5 kHz (17280-point FFT)
        'poll_sec': 2.0,
        'averaging': 2,
        'idle_timeout_sec': 60,
        'history_rows': 1800,       # 60 min; ~7 MB at 4000 bins, memory only
    },
    'listen': {
        # Click-to-listen on the Waterfall tab: one radiod audio channel
        # (USB/LSB/CW/AM, 12 kHz) per listening browser.
        'enabled': True,
        'max_listeners': 2,         # also bounds gunicorn threads held by audio streams
        'idle_timeout_sec': 15,     # remove the channel this long after the browser goes away
    },
}


# [server] workers and threads in the pre-lean template.
OLD_WORKERS_THREADS = (2, 4)


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: Path = CONFIG_PATH) -> dict:
    try:
        with open(path, 'rb') as f:
            user = tomllib.load(f)
    except FileNotFoundError:
        user = {}
    server = user.get('server') or {}
    old = [k for k in ('bind', 'port') if k in server]
    if old:
        # TCP listening moved to nginx; the keys do nothing now.
        log.warning('[server] %s in %s ignored: gunicorn listens on a unix socket '
                    '(server.socket) behind nginx', '/'.join(old), path)
        for k in old:
            del server[k]
    if server.get('workers') == OLD_WORKERS_THREADS[0] \
            and server.get('threads') == OLD_WORKERS_THREADS[1]:
        # The pre-lean template's pair.  The config is rendered only when
        # absent, so an upgraded station keeps it; any other pair is the
        # operator's choice and stays.
        new = (DEFAULTS['server']['workers'], DEFAULTS['server']['threads'])
        log.warning('[server] workers = %d, threads = %d in %s is the old template default; '
                    'using workers = %d, threads = %d.  Set another pair to keep your own.',
                    *OLD_WORKERS_THREADS, path, *new)
        server['workers'], server['threads'] = new
    return deep_merge(DEFAULTS, user)


def app_root(cfg: dict) -> Path:
    return Path(cfg['app'].get('root') or DEFAULT_APP_ROOT)


def station_env(key: str) -> str | None:
    """STATION_* from the environment (systemd loads coordination.env), else
    read sigmond's coordination.env directly (CLI run from a shell)."""
    if os.environ.get(key):
        return os.environ[key]
    try:
        return read_env_file(COORDINATION_ENV_PATH).get(key) or None
    except OSError:
        return None


def station(cfg: dict) -> tuple[str, str]:
    call = (cfg['station'].get('callsign') or station_env('STATION_REPORTER_ID')
            or station_env('STATION_CALL') or 'Unknown')
    grid = cfg['station'].get('grid_square') or station_env('STATION_GRID') or ''
    return call, grid


def read_env_file(path: Path) -> dict:
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def app_environment(cfg: dict) -> dict:
    """Environment for the Flask app (see app.py / .env.example)."""
    env = dict(os.environ)
    # Per-instance override: FRC_SPOTS_DB in /etc/frc-dashboard/env/<instance>.env
    # (match frc-spot-store's [store] path if that was moved).
    env.setdefault('FRC_SPOTS_DB', SPOTS_DB_DEFAULT)
    call, grid = station(cfg)
    env['RECEIVER_CALLSIGN'] = call
    if grid:
        env['RECEIVER_GRIDSQUARE'] = grid
    env.setdefault('FLASK_ENV', 'production')
    env['FLASK_DEBUG'] = 'False'
    return env


def to_toml(cfg: dict) -> str:
    def fmt(v):
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, (int, float)):
            return repr(v)
        return '"' + str(v).replace('\\', '\\\\').replace('"', '\\"') + '"'

    lines = [f'# {CLIENT} configuration — see config/help.toml for field docs.', '']
    for section, table in cfg.items():
        lines.append(f'[{section}]')
        for k, v in table.items():
            lines.append(f'{k} = {fmt(v)}')
        lines.append('')
    return '\n'.join(lines)
