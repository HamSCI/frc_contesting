"""WaterfallManager tests with a fake ka9q module (no radiod needed)."""

import base64
import sys
import time
import types

import numpy as np
import pytest

from frc_dashboard.config import DEFAULTS, deep_merge
from frc_dashboard.waterfall import BAND_EDGES, _is_5_smooth, plan_band

SAMPRATE = 129_600_000          # RX-888 on W3USR-06


class FakeSpectrumStream:
    instances = []

    def __init__(self, control, frequency_hz, bin_count, resolution_bw, **kw):
        self.frequency_hz, self.bin_count, self.rbw = frequency_hz, bin_count, resolution_bw
        self.on_spectrum = kw['on_spectrum']
        self.started = self.stopped = False
        FakeSpectrumStream.instances.append(self)

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def emit(self, db):
        spec = types.SimpleNamespace(bin_power_db=np.asarray(db, dtype=np.float32))
        self.on_spectrum(types.SimpleNamespace(spectrum=spec))


class FakeControl:
    fail = False

    def __init__(self, status, **kw):
        if FakeControl.fail:
            raise OSError('radiod unreachable')

    def listen_status(self, callback, duration=None):
        callback(types.SimpleNamespace(frontend=types.SimpleNamespace(input_samprate=SAMPRATE)))

    def close(self):
        pass


@pytest.fixture
def manager(monkeypatch):
    fake = types.ModuleType('ka9q')
    fake.RadiodControl = FakeControl
    fake.SpectrumStream = FakeSpectrumStream
    monkeypatch.setitem(sys.modules, 'ka9q', fake)
    FakeSpectrumStream.instances = []
    FakeControl.fail = False
    from frc_dashboard.waterfall import WaterfallManager
    cfg = deep_merge(DEFAULTS, {'waterfall': {'bands': '20m,10m,bogus', 'bins': 800,
                                              'poll_sec': 0.01, 'idle_timeout_sec': 60}})
    return WaterfallManager(cfg, 'test-status.local')


def wait_state(m, state, timeout=2.0):
    end = time.time() + timeout
    while m.state != state and time.time() < end:
        time.sleep(0.01)
    assert m.state == state


def start(m):
    assert m.snapshot().get('starting')
    wait_state(m, 'running')


# ---------------------------------------------------------------- planning
@pytest.mark.parametrize('band', list(BAND_EDGES))
def test_plan_uses_cheap_fft_sizes(band):
    lo, hi = BAND_EDGES[band]
    rbw, bins = plan_band(lo, hi, 800, SAMPRATE)
    n = SAMPRATE / rbw
    assert abs(n - round(n)) < 1e-6 and _is_5_smooth(round(n))   # radiod's FFT size
    assert rbw > 200                                              # wideband (cheap) path
    assert bins <= 800 and bins * rbw >= hi - lo


def test_plan_avoids_the_20m_size_that_dropped_blocks():
    rbw, _ = plan_band(14_000_000, 14_350_000, 800, SAMPRATE)
    assert rbw != 437.5          # 296228.57-point FFT: ~7000 radiod drops/min


def test_plan_without_samprate_falls_back():
    assert plan_band(28_000_000, 28_800_000, 800, None) == (1000.0, 800)


# --------------------------------------------------------------- lifecycle
def test_starts_in_background_with_band_geometry(manager):
    assert manager.state == 'stopped' and FakeSpectrumStream.instances == []
    start(manager)
    snap = manager.snapshot()
    assert snap['running'] and set(snap['bands']) == {'20m', '10m'}       # bogus ignored
    s10 = next(s for s in FakeSpectrumStream.instances if s.frequency_hz == 28_400_000)
    assert s10.bin_count == 800 and s10.rbw == 1000.0
    assert manager.samprate == SAMPRATE


def test_rows_are_quantised_and_filtered_by_since(manager):
    start(manager)
    s = FakeSpectrumStream.instances[0]
    s.emit([-150, -105, -60, -200])
    s.emit([-120, -120, -120, -120])
    snap = manager.snapshot()
    band = next(b for b in snap['bands'].values() if b['rows'])
    assert list(base64.b64decode(band['rows'][0][2])) == [0, 127, 255, 0]
    later = manager.snapshot(since=band['rows'][0][0])
    assert len(next(b for b in later['bands'].values() if b['rows'])['rows']) == 1


def test_span_limits_rows_to_recent_history(manager):
    start(manager)
    s = FakeSpectrumStream.instances[0]
    s.emit([-120, -120, -120, -120])
    s.emit([-110, -110, -110, -110])
    with manager.lock:
        band = next(b for b in manager.bands.values() if b.rows)
        seq, t, row = band.rows[0]
        band.rows[0] = (seq, t - 900, row)            # first row is 15 min old
    rows = lambda snap: next(b for b in snap['bands'].values() if b['rows'])['rows']
    assert len(rows(manager.snapshot())) == 2
    assert len(rows(manager.snapshot(span=600))) == 1


def test_noise_history_one_point_per_minute(manager, monkeypatch):
    start(manager)
    s = FakeSpectrumStream.instances[0]
    clock = [6000.0]
    monkeypatch.setattr('frc_dashboard.waterfall.time.time', lambda: clock[0])
    s.emit([-120, -110, -100, -90])      # minute 100: medians -100, -110
    s.emit([-130, -120, -110, -100])
    clock[0] = 6061.0                    # next minute closes the first
    s.emit([-90, -90, -90, -90])
    hist = next(v for v in manager.noise_history()['bands'].values() if v)
    assert hist == [[6030.0, -100.0]]


def test_history_defaults_to_an_hour(manager):
    assert manager.history == 1800
    assert all(b.rows.maxlen == 1800 for b in manager.bands.values())


def test_idle_timeout_removes_channels_and_restarts_on_demand(manager):
    start(manager)
    streams = list(FakeSpectrumStream.instances)
    manager.last_demand -= 61
    manager.tick()
    assert manager.state == 'stopped' and all(s.stopped for s in streams)
    start(manager)
    assert manager.starts == 2


def test_start_failure_reports_and_backs_off(manager):
    FakeControl.fail = True
    assert manager.snapshot().get('starting')
    wait_state(manager, 'stopped')
    snap = manager.snapshot()
    assert snap['running'] is False and 'radiod unreachable' in snap['error']
    FakeControl.fail = False
    assert 'error' in manager.snapshot()             # still inside the 30 s backoff
    manager._last_fail -= 31
    start(manager)


# ------------------------------------------------------- Full HF (0-30 MHz)
def test_fullspan_default_plan_is_cheap_and_starts_at_dc():
    rbw, bins = plan_band(0, 30_000_000, DEFAULTS['fullspan']['bins'], SAMPRATE)
    n = round(SAMPRATE / rbw)
    assert (rbw, bins, n) == (7500.0, 4000, 17280) and _is_5_smooth(n)
    assert bins % 2 == 0        # radiod splits bins at the centre: half below, half above


def test_fullspan_manager_is_one_channel_independent_of_bands(monkeypatch):
    fake = types.ModuleType('ka9q')
    fake.RadiodControl = FakeControl
    fake.SpectrumStream = FakeSpectrumStream
    monkeypatch.setitem(sys.modules, 'ka9q', fake)
    FakeSpectrumStream.instances = []
    from frc_dashboard.waterfall import WaterfallManager, fullspan_edges
    cfg = deep_merge(DEFAULTS, {'fullspan': {'poll_sec': 0.01}})
    m = WaterfallManager(cfg, 'test-status.local', section='fullspan', edges=fullspan_edges(cfg))
    start(m)
    (s,) = FakeSpectrumStream.instances
    assert (s.frequency_hz, s.bin_count, s.rbw) == (15_000_000, 4000, 7500.0)
    s.emit([-100.0] * 4000)
    hf = m.snapshot()['bands']['hf']
    assert (hf['lo_hz'], hf['hi_hz'], hf['bins']) == (0, 30_000_000, 4000) and len(hf['rows']) == 1
    m.last_demand -= 61
    m.tick()
    assert m.state == 'stopped' and s.stopped


def test_fullspan_disabled_reports_section():
    from frc_dashboard.waterfall import WaterfallManager, fullspan_edges
    cfg = deep_merge(DEFAULTS, {'fullspan': {'enabled': False}})
    m = WaterfallManager(cfg, 'x', section='fullspan', edges=fullspan_edges(cfg))
    assert m.snapshot() == {'enabled': False, 'running': False, 'error': 'fullspan disabled in config'}


def test_median_matches_upper_median_of_old_expression():
    for n in (1, 2, 3, 4, 7, 8, 801, 800):
        rng = np.random.default_rng(n)
        db = rng.normal(-90, 10, n)
        k = len(db) // 2
        assert float(np.partition(db, k)[k]) == float(sorted(db)[len(db) // 2])
    db = np.array([1.0, 2.0, 3.0, 4.0])
    assert float(np.partition(db, 2)[2]) == 3.0          # upper median, not np.median's 2.5


def test_stop_clears_row_history_and_restart_works(manager):
    start(manager)
    m = manager
    cb = m._callback(m.bands['20m'])
    cb(types.SimpleNamespace(spectrum=types.SimpleNamespace(bin_power_db=np.full(8, -100.0))))
    assert len(m.bands['20m'].rows) == 1
    with m.life:
        m._stop()
    assert all(len(b.rows) == 0 for b in m.bands.values())
    seq = m.seq
    start(m)                                   # restart after the stop
    assert m.state == 'running' and m.seq == seq
    m._callback(m.bands['20m'])(types.SimpleNamespace(
        spectrum=types.SimpleNamespace(bin_power_db=np.full(8, -100.0))))
    snap = m.snapshot(since=seq)
    assert len(snap['bands']['20m']['rows']) == 1
