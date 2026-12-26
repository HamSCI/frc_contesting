"""One gunicorn worker on a unix socket, and the old bind/port keys."""
import logging
import os
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from frc_dashboard import config  # noqa: E402
from frc_dashboard.daemon import Daemon  # noqa: E402


def test_defaults_one_worker_on_socket():
    s = config.DEFAULTS['server']
    assert s['socket'] == '/run/frc-dashboard/gunicorn.sock'
    assert (s['workers'], s['threads']) == (1, 8)
    assert 'bind' not in s and 'port' not in s


def test_old_keys_are_ignored_with_one_warning(tmp_path, caplog):
    p = tmp_path / 'c.toml'
    p.write_text('[server]\nbind = "0.0.0.0"\nport = 5000\nthreads = 3\n')
    with caplog.at_level(logging.WARNING):
        cfg = config.load_config(p)
    assert 'bind' not in cfg['server'] and 'port' not in cfg['server']
    assert cfg['server']['threads'] == 3
    assert len([r for r in caplog.records if 'bind' in r.getMessage()]) == 1


def test_gunicorn_argv(tmp_path, monkeypatch):
    d = Daemon.__new__(Daemon)
    d.cfg = config.load_config(tmp_path / 'none.toml')
    d.root = tmp_path
    d.env = {}
    seen = {}
    monkeypatch.setattr('subprocess.Popen', lambda argv, **kw: seen.setdefault('argv', argv))
    monkeypatch.setattr(Daemon, '_gunicorn_has', staticmethod(lambda f, g: False))
    d._spawn()
    a = seen['argv']
    flag = lambda k: a[a.index(k) + 1]
    assert flag('--bind') == 'unix:/run/frc-dashboard/gunicorn.sock'
    assert flag('--workers') == '1' and flag('--threads') == '8'
    assert '--max-requests' not in a and '--max-requests-jitter' not in a
    assert flag('--graceful-timeout') == '10'
    assert flag('--umask') == '0'


def test_probe_reaches_app_over_the_socket(tmp_path):
    sock = str(tmp_path / 'g.sock')

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == '/config'
            self.send_response(200)
            self.send_header('Content-Length', '2')
            self.end_headers()
            self.wfile.write(b'{}')

        def log_message(self, *a):
            pass

    class S(socketserver.UnixStreamServer):
        def get_request(self):
            req, _ = super().get_request()
            return req, ('local', 0)

    srv = S(sock, H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        d = Daemon.__new__(Daemon)
        d.cfg = {'server': {'socket': sock}}
        d.env = {'FRC_SPOTS_DB': str(tmp_path / 'absent.db')}
        d.lock = threading.Lock()
        d._probe()
        assert d.http_ok is True
    finally:
        srv.shutdown()


def _warned(caplog):
    return [r for r in caplog.records if r.levelno == logging.WARNING]


def test_old_template_workers_and_threads_become_1_and_8(tmp_path, caplog):
    p = tmp_path / 'c.toml'
    p.write_text('[server]\nbind = "0.0.0.0"\nport = 5000\nworkers = 2\nthreads = 4\n'
                 'timeout_sec = 120\n')
    with caplog.at_level(logging.WARNING):
        cfg = config.load_config(p)
    assert (cfg['server']['workers'], cfg['server']['threads']) == (1, 8)
    assert len([r for r in _warned(caplog) if 'old template' in r.getMessage()]) == 1


@pytest.mark.parametrize('workers,threads', [(2, 8), (1, 4), (3, 4), (2, 6), (1, 2)])
def test_other_workers_and_threads_are_kept(tmp_path, caplog, workers, threads):
    p = tmp_path / 'c.toml'
    p.write_text(f'[server]\nworkers = {workers}\nthreads = {threads}\n')
    with caplog.at_level(logging.WARNING):
        cfg = config.load_config(p)
    assert (cfg['server']['workers'], cfg['server']['threads']) == (workers, threads)
    assert not _warned(caplog)
