"""The supervisor's health probe reads the slim spots table (no date/time columns)."""

import os
import sys
import threading
from datetime import datetime, timezone

ROOT = os.path.join(os.path.dirname(__file__), '..', '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'sigmond', 'frc-spot-store', 'src'))

from frc_dashboard.daemon import Daemon  # noqa: E402
from frc_spot_store.store import SpotStore  # noqa: E402


def test_probe_reports_latest_spot_from_ts(tmp_path):
    db = str(tmp_path / 'spots.db')
    st = SpotStore(db, 0)
    st.ensure_indexes()
    t = int(datetime(2026, 12, 25, 0, 30, 59, tzinfo=timezone.utc).timestamp())
    st.write([{'ts': t, 'callsign': 'K1ABC', 'mode': 'ft8', 'band': '20m'},
              {'ts': t - 3600, 'callsign': 'K1ABD', 'mode': 'ft8', 'band': '20m'}])
    st.close()
    d = Daemon.__new__(Daemon)
    d.cfg = {'server': {'socket': '/nonexistent/g.sock'}}                  # nothing listens: HTTP fails, the DB part still runs
    d.env = {'FRC_SPOTS_DB': db}
    d.lock = threading.Lock()
    d._probe()
    assert d.db_ok is True
    assert d.latest_spot == '261225 0030'
    assert d.spot_count == 2
    assert 'spots_db' not in (d.last_error or '')
