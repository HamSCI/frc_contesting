"""
Native config for frc-spot-store (CLIENT-CONTRACT §1).

Config lives at /etc/frc-spot-store/frc-spot-store-config.toml.  Station identity
is NOT in this file: it comes from the environment (/etc/sigmond/coordination.env),
which the systemd unit loads.  Spots go to the SQLite file in [store].path.
"""

from __future__ import annotations

import copy
import logging
import os
import tomllib
from pathlib import Path

CLIENT = 'frc-spot-store'
log = logging.getLogger(CLIENT)
CONFIG_PATH = Path(os.environ.get('FRC_SPOT_STORE_CONFIG', f'/etc/{CLIENT}/{CLIENT}-config.toml'))
COORDINATION_ENV_PATH = Path('/etc/sigmond/coordination.env')

DEFAULTS: dict = {
    'sink': {
        'path': '/var/lib/sigmond/sink.db',
        'poll_interval_sec': 15.0,
        'batch_size': 2000,
        # First start only (no cursor yet): "oldest" backfills everything
        # still in the sink (~24 h WSPR, ~1 h FT8/FT4); "now" skips history.
        'start_at': 'oldest',
    },
    'modes': {
        'wspr': True,
        'ft8': True,
        'ft4': True,
    },
    'store': {
        # SQLite file this service owns; frc-dashboard reads it read-only.
        'path': '/var/lib/frc/spots.db',
        # Spots older than this are deleted (hourly); 0 keeps forever.
        'retention_days': 7,
    },
    'station': {
        # Blank → STATION_REPORTER_ID (then STATION_CALL) from coordination.env
        'rx_callsign': '',
    },
    'state': {
        'dir': '/var/lib/frc-spot-store',
    },
}


# The pre-lean template's values.  install.sh and deploy.toml render the
# config only when none exists, so an upgraded station keeps them.  A value
# equal to the old default is read as the new default (one warning each); any
# other value is the operator's choice and stays.
OLD_DEFAULTS = (
    ('store', 'retention_days', 30),
    ('sink', 'poll_interval_sec', 5.0),
)


def _replace_old_defaults(user: dict, path) -> None:
    for section, key, old in OLD_DEFAULTS:
        table = user.get(section)
        if not isinstance(table, dict) or key not in table:
            continue
        v = table[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != old:
            continue
        new = DEFAULTS[section][key]
        log.warning('[%s] %s = %s in %s is the old template default; using the new '
                    'default %s.  Set another value to keep your own.',
                    section, key, v, path, new)
        table[key] = new


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Config file merged over defaults.  Missing file → defaults.

    Raises PermissionError / tomllib.TOMLDecodeError to the caller so
    inventory/validate can report them as issues.
    """
    try:
        with open(path, 'rb') as f:
            user = tomllib.load(f)
    except FileNotFoundError:
        user = {}
    # Pre-SQLite configs carry [mongodb] retention_days; keep honouring it.
    old = user.pop('mongodb', None)
    if isinstance(old, dict) and 'retention_days' in old:
        user.setdefault('store', {}).setdefault('retention_days', old['retention_days'])
    _replace_old_defaults(user, path)
    return deep_merge(DEFAULTS, user)


def enabled_modes(cfg: dict) -> set[str]:
    return {m for m, on in cfg['modes'].items() if on}


def station_env(key: str) -> str | None:
    """STATION_* from the environment (systemd loads coordination.env), else
    read sigmond's coordination.env directly (CLI run from a shell)."""
    if os.environ.get(key):
        return os.environ[key]
    try:
        return read_env_file(COORDINATION_ENV_PATH).get(key) or None
    except OSError:
        return None


def rx_callsign(cfg: dict) -> str:
    return (cfg['station'].get('rx_callsign')
            or station_env('STATION_REPORTER_ID')
            or station_env('STATION_CALL')
            or 'Unknown')


def read_env_file(path: Path) -> dict:
    """Parse a KEY=VALUE env file (used when not launched by systemd)."""
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def to_toml(cfg: dict) -> str:
    """Minimal TOML writer for this config's shape (tables of scalars)."""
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
