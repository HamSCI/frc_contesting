"""
frc-dashboard daemon: supervise gunicorn serving the unchanged Flask app.

The Flask app (app.py / web-ft.py at the repository root) is run exactly as
documented in README.md (`gunicorn web-ft:app`).  This wrapper only:
  * feeds it RECEIVER_* from sigmond's station identity and FRC_SPOTS_DB
    (frc-spot-store's SQLite file),
  * exposes the CLIENT-CONTRACT §13 control socket, and
  * probes the app over HTTP and the spots database so /status reflects real health.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import threading
import time
import socket
import http.client
from pathlib import Path

from . import __version__
from .config import app_environment, app_root, station, station_env
from .control import start_control_server

log = logging.getLogger('frc-dashboard')

CONTROL_SOCKET = '/run/frc-dashboard/control.sock'
PROBE_INTERVAL = 30.0


class _UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP over gunicorn's unix socket."""

    def __init__(self, path: str, timeout: float):
        super().__init__('localhost', timeout=timeout)
        self._path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


class Daemon:
    def __init__(self, cfg: dict, instance: str = 'default'):
        self.cfg = cfg
        self.instance = instance
        self.root = app_root(cfg)
        self.env = app_environment(cfg)
        self.stop = threading.Event()
        self.started = time.time()
        self.child: subprocess.Popen | None = None
        self.lock = threading.Lock()
        self.http_ok: bool | None = None
        self.db_ok: bool | None = None
        self.spot_count: int | None = None
        self.latest_spot: str | None = None
        self.last_probe: float | None = None
        self.last_error: str | None = None
        self.restarts = 0
        from .waterfall import WaterfallManager, fullspan_edges
        from .listen import ListenManager
        self.waterfall = WaterfallManager(cfg, station_env('SIGMOND_RADIOD_STATUS'))
        # Full HF tab: its own 0-30 MHz channel, started and released on its own.
        self.fullspan = WaterfallManager(cfg, station_env('SIGMOND_RADIOD_STATUS'),
                                         section='fullspan', edges=fullspan_edges(cfg))
        self.listen = ListenManager(cfg, station_env('SIGMOND_RADIOD_STATUS'))

    # ---------------------------------------------------------------- state
    def snapshot(self) -> dict:
        now = time.time()
        with self.lock:
            alive = self.child is not None and self.child.poll() is None
            state = 'running' if alive and self.http_ok and self.db_ok else (
                'starting' if alive and self.http_ok is None else 'degraded')
            call, grid = station(self.cfg)
            return {
                'service': 'frc-dashboard',
                'instance': self.instance,
                'version': __version__,
                'contract': '0.8',
                'state': state,
                'uptime_s': round(now - self.started, 1),
                'pid': os.getpid(),
                'http': {
                    'url': f"unix:{self.cfg['server']['socket']}",
                    'gunicorn_pid': self.child.pid if alive else None,
                    'ok': self.http_ok,
                    'restarts': self.restarts,
                },
                'spots_db': {
                    'path': self.env['FRC_SPOTS_DB'],
                    'ok': self.db_ok,
                    'spots': self.spot_count,
                    'latest_spot': self.latest_spot,
                },
                'station': {'callsign': call, 'grid_square': grid},
                'waterfall': self.waterfall.status(),
                'fullspan': self.fullspan.status(),
                'listen': self.listen.status(),
                'app_root': str(self.root),
                'pipeline': {
                    'last_success_age_s': None if self.last_probe is None else round(now - self.last_probe, 1),
                    'last_error': self.last_error,
                    'backpressure': False,
                },
                'log_paths': {'stderr': f'journal:frc-dashboard@{self.instance}.service', 'files': []},
            }

    @staticmethod
    def metrics(snap: dict) -> str:
        return '\n'.join([
            '# TYPE frc_dashboard_up gauge',
            f"frc_dashboard_up {1 if snap['state'] == 'running' else 0}",
            '# TYPE frc_dashboard_http_ok gauge',
            f"frc_dashboard_http_ok {1 if snap['http']['ok'] else 0}",
            '# TYPE frc_dashboard_spots_db_ok gauge',
            f"frc_dashboard_spots_db_ok {1 if snap['spots_db']['ok'] else 0}",
            '# TYPE frc_dashboard_spots gauge',
            f"frc_dashboard_spots {snap['spots_db']['spots'] or 0}",
            '# TYPE frc_dashboard_gunicorn_restarts_total counter',
            f"frc_dashboard_gunicorn_restarts_total {snap['http']['restarts']}",
        ]) + '\n'

    # ----------------------------------------------------------------- work
    def _spawn(self) -> None:
        s = self.cfg['server']
        gunicorn = str(Path(sys.executable).with_name('gunicorn'))
        argv = [gunicorn,
                '--chdir', str(self.root),
                '--bind', f"unix:{s['socket']}",
                # nginx (www-data) connects as another user.  The socket
                # lives in a 0755 runtime directory and carries no secret:
                # whoever reaches it could ask the same of nginx.
                '--umask', '0',
                '--workers', str(s['workers']),
                '--threads', str(s['threads']),
                '--worker-class', 'gthread',
                '--timeout', str(s['timeout_sec']),
                # No --max-requests: recycling the lone worker would stall
                # every page and cut an open audio stream while it drains.
                '--graceful-timeout', '10',
                '--access-logfile', '-',
                '--error-logfile', '-']
        # gunicorn >= 24 opens its own control socket under $HOME by default;
        # ours (§13) is the one sigmond reads, and $HOME is read-only here.
        if self._gunicorn_has('--no-control-socket', gunicorn):
            argv.append('--no-control-socket')
        argv.append('web-ft:app')
        log.info('starting gunicorn: %s', ' '.join(argv))
        self.child = subprocess.Popen(argv, cwd=self.root, env=self.env)

    @staticmethod
    def _gunicorn_has(flag: str, gunicorn: str) -> bool:
        try:
            out = subprocess.run([gunicorn, '--help'], capture_output=True, text=True,
                                 timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            return False
        return flag in out

    def _probe(self) -> None:
        http_ok = db_ok = False
        err = None
        try:
            conn = _UnixHTTPConnection(self.cfg['server']['socket'], timeout=10)
            try:
                conn.request('GET', '/config')
                http_ok = conn.getresponse().status == 200
            finally:
                conn.close()
        except Exception as e:
            err = f'http: {e}'
        count = latest = None
        try:
            import sqlite3
            from contextlib import closing
            from urllib.parse import quote
            path = self.env['FRC_SPOTS_DB']
            if not os.path.exists(path):
                raise FileNotFoundError(f'{path} not found')
            with closing(sqlite3.connect(f'file:{quote(path)}?mode=ro', uri=True, timeout=3)) as con:
                # Row-id span: an estimate, like estimated_document_count(),
                # without a full count(*) scan every probe.
                lo, hi = con.execute('SELECT min(id), max(id) FROM spots').fetchone()
                count = 0 if hi is None else hi - lo + 1
                row = con.execute('SELECT ts FROM spots ORDER BY ts DESC LIMIT 1').fetchone()
            if row:
                latest = time.strftime('%y%m%d %H%M', time.gmtime(row[0]))
            db_ok = True
        except Exception as e:
            err = (err + '; ' if err else '') + f'spots_db: {e}'
        with self.lock:
            self.http_ok, self.db_ok = http_ok, db_ok
            self.spot_count, self.latest_spot = count, latest
            self.last_probe = time.time()
            self.last_error = err

    @staticmethod
    def _spectrum_request(manager, query: dict) -> tuple[int, dict]:
        try:
            since = int(query.get('since', 0))
        except ValueError:
            since = 0
        try:
            span = float(query['span']) if query.get('span') else None
        except ValueError:
            span = None
        snap = manager.snapshot(since, span)
        return (200 if snap.get('running') or snap.get('starting') else 503), snap

    def _extra_endpoints(self) -> dict:
        L = self.listen
        base = '/x/frc-dashboard/listen'

        def audio(q):
            gen = L.audio(q.get('sid'))
            return (200, gen) if gen is not None else (404, {'error': 'unknown or expired listener'})

        return {
            '/x/frc-dashboard/waterfall': lambda q: self._spectrum_request(self.waterfall, q),
            '/x/frc-dashboard/fullspan':  lambda q: self._spectrum_request(self.fullspan, q),
            '/x/frc-dashboard/noise':     lambda q: (200, self.waterfall.noise_history()),
            f'{base}/open':      lambda q: L.open(q.get('freq_hz'), q.get('mode')),
            f'{base}/tune':      lambda q: L.tune(q.get('sid'), q.get('freq_hz'), q.get('mode')),
            f'{base}/keepalive': lambda q: L.keepalive(q.get('sid')),
            f'{base}/close':     lambda q: L.close(q.get('sid')),
            f'{base}/audio':     audio,
        }

    def _probe_loop(self) -> None:
        """Health probes on their own thread so a slow HTTP/database answer
        never delays gunicorn supervision or shutdown."""
        if self.stop.wait(5):
            return
        while not self.stop.is_set():
            try:
                self._probe()
            except Exception as e:      # never let the probe thread die
                log.warning('probe failed: %s', e)
            self.stop.wait(PROBE_INTERVAL)

    def run(self) -> int:
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: self.stop.set())
        if not (self.root / 'web-ft.py').exists():
            log.error('dashboard app not found under %s (set [app].root)', self.root)
            return 1
        control = start_control_server(CONTROL_SOCKET, self.snapshot, self.metrics,
                                       extra=self._extra_endpoints())
        if control is None:
            log.warning('control socket %s unavailable; continuing without it', CONTROL_SOCKET)

        self._spawn()
        threading.Thread(target=self._probe_loop, name='probe', daemon=True).start()
        backoff = 5.0
        healthy_since = time.time()
        while not self.stop.is_set():
            if self.child.poll() is not None:
                log.error('gunicorn exited with %s; restarting in %.0fs', self.child.returncode, backoff)
                with self.lock:
                    self.http_ok = False
                    self.restarts += 1
                if self.stop.wait(backoff):
                    break
                backoff = min(backoff * 2, 300.0)
                self._spawn()
                healthy_since = time.time()
            elif time.time() - healthy_since > 120:
                backoff = 5.0           # stayed up a while: reset restart backoff
            self.waterfall.tick()
            self.fullspan.tick()
            self.listen.tick()
            self.stop.wait(1.0)

        self.waterfall.shutdown()       # remove our spectrum channels from radiod
        self.fullspan.shutdown()
        self.listen.shutdown()          # ...and any listening channels
        log.info('stopping gunicorn')
        if self.child and self.child.poll() is None:
            self.child.terminate()
            try:
                self.child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.child.kill()
        if control is not None:
            control.shutdown()
            try:
                os.unlink(CONTROL_SOCKET)
            except OSError:
                pass
        return 0
