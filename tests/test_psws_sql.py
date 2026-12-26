"""PSWS spot indicators counted in SQL equal the pre-lean per-spot Python (tests/reference/psws_ref.py)."""
import inspect
import os
import sys
from datetime import timedelta

import maidenhead
import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ROOT, 'sigmond', 'frc-spot-store', 'src'))

import services.spots  # noqa: E402
from services import psws  # noqa: E402
from reference import psws_ref, spots_ref  # noqa: E402
from spotdb import reference_db  # noqa: E402
from test_spots_compact import MALFORMED, GRIDS, make_app, random_spots  # noqa: E402
from test_spots_sqlite import NOW  # noqa: E402
from utils.bands import frequency_to_band  # noqa: E402

# Every band edge utils/bands.py defines, and a little either side.
EDGES = [0.136, 0.137, 0.472, 0.479, 1.8, 2.0, 3.5, 4.0, 5.2, 5.5, 7.0, 7.3, 10.1, 10.15, 14.0, 14.35,
         18.068, 18.168, 21.0, 21.45, 24.89, 24.99, 28.0, 29.7, 50.0, 54.0, 144.0, 148.0]
EDGE_FREQS = sorted({e + d for e in EDGES for d in (-0.001, 0.0, 0.001)} | {0.0, 1.0, 100.0})


def reference():
    return psws_ref.spot_indicators(
        lambda minutes: spots_ref.query_spots(minutes, 'grid, frequency, date, time'),
        'FN21ej', maidenhead.to_location, frequency_to_band)


def new(app):
    with app.app_context():
        return psws.spot_indicators(services.spots.spot_bins, 'FN21ej',
                                    maidenhead.to_location, frequency_to_band)


def clear():
    psws._cache.clear()
    psws_ref._cache.clear()


@pytest.fixture
def app(tmp_path, monkeypatch):
    rows = random_spots(600, span_min=500)          # 8+ h: some spots fall outside the 6 h window
    for k, g in enumerate(MALFORMED):
        rows.append((f'BAD{k}', NOW - timedelta(seconds=10 + k), g, 14.0956, 'wspr', -10))
    # Spots on and around every 15-minute bin edge, and on every band edge.
    base = int(NOW.timestamp()) // 900 * 900
    for i, f in enumerate(EDGE_FREQS):
        for off in (-1, 0, 1):
            rows.append((f'E{i}{off}', NOW.fromtimestamp(base - 900 * (i % 5) + off, NOW.tzinfo),
                         GRIDS[i % len(GRIDS)], f, 'ft8', 0))
    # Right at the window start (6 h before NOW, floored to the minute) and one second before it.
    start = int((NOW - timedelta(hours=6)).replace(second=0).timestamp())
    rows.append(('WIN0', NOW.fromtimestamp(start, NOW.tzinfo), 'FN31pr', 14.07, 'ft8', 0))
    rows.append(('WIN1', NOW.fromtimestamp(start - 1, NOW.tzinfo), 'FN31pr', 14.07, 'ft8', 0))
    return make_app(tmp_path, monkeypatch, rows)


def test_equal_to_reference(app):
    clear()
    got = new(app)
    with reference_db(app):
        want = reference()
    clear()
    assert got['available'] and got == want
    assert set(got['bands']) >= {'20m', '40m', '10m', '80m', '6m', '2m', '630m'}
    assert 'Unknown' not in got['bands']
    for rows in got['bands'].values():                  # first value is the bin centre
        assert all((r[0] - 450) % 900 == 0 for r in rows)


def test_equal_with_no_spots(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch, [('K1', NOW - timedelta(hours=9), 'FN31', 14.07, 'ft8', 0)])
    clear()
    got = new(app)
    with reference_db(app):
        want = reference()
    clear()
    assert got == want and got['available'] is False


def test_stored_band_not_used_for_binning():
    # translate.py mirrors utils/bands.py today; the dashboard still bins by
    # frequency_to_band so a divergent stored band cannot change the output.
    from frc_spot_store.translate import frequency_to_band as stored
    assert all(stored(f) == frequency_to_band(f) for f in EDGE_FREQS + [None])


def test_no_strptime_and_one_group_query():
    src = inspect.getsource(psws.spot_indicators) + inspect.getsource(services.spots.spot_bins)
    assert 'strptime' not in src and 'GROUP BY' in src


def test_distance_once_per_grid(app):
    calls = []

    def to_loc(g):
        calls.append(g)
        return maidenhead.to_location(g)
    clear()
    with app.app_context():
        psws.spot_indicators(services.spots.spot_bins, 'FN21ej', to_loc, frequency_to_band)
    clear()
    grids = [g for g in calls if g != 'FN21ej']
    assert len(grids) == len(set(grids))
