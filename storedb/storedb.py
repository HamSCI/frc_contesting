import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

# Same SQLite schema as the sigmond path: reuse frc-spot-store's writer.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'sigmond', 'frc-spot-store', 'src'))
from frc_spot_store.store import SpotStore  # noqa: E402

spots_db = os.getenv('FRC_SPOTS_DB', '/var/lib/frc/spots.db')

# Same 7-day retention as frc-spot-store's default; the sweep runs on each call.
store = SpotStore(spots_db, retention_days=7)
store.ensure_indexes()


def frequency_to_band(freq_mhz):
    if 0.136  <= freq_mhz < 0.137:  return "2200m"
    if 0.472  <= freq_mhz < 0.479:  return "630m"
    if 1.8    <= freq_mhz < 2.0:    return "160m"
    if 3.5    <= freq_mhz < 4.0:    return "80m"
    if 5.2    <= freq_mhz < 5.5:    return "60m"
    if 7.0    <= freq_mhz < 7.3:    return "40m"
    if 10.1   <= freq_mhz < 10.15:  return "30m"
    if 14.0   <= freq_mhz < 14.35:  return "20m"
    if 18.068 <= freq_mhz < 18.168: return "17m"
    if 21.0   <= freq_mhz < 21.45:  return "15m"
    if 24.89  <= freq_mhz < 24.99:  return "12m"
    if 28.0   <= freq_mhz < 29.7:   return "10m"
    if 50.0   <= freq_mhz < 54.0:   return "6m"
    if 144.0  <= freq_mhz < 148.0:  return "2m"
    return "Unknown"


SPOTS_FILE = '/dev/shm/wsprdaemon/uploads/wsprnet/spots.txt'

# wsprd decode line format (space-separated):
#   date time sync snr dt freq call grid power drift jobtype
# e.g. "260803 1406  0.78  -6 -0.70  7.0400199 KC3SDJ  EN90  23  0  2"
# sync, dt and jobtype go unstored: no dashboard page reads them.
docs = []
with open(SPOTS_FILE, 'r') as f:
    for line in f:
        parts = line.strip().split()
        if len(parts) < 10:
            continue

        freq_mhz = float(parts[5])
        callsign = parts[6].strip('<>')

        # Only the columns the dashboard reads (see frc_spot_store.store).
        # The unique key (ts, callsign, mode, band) stores each spot once when
        # spots.txt is read again.
        docs.append({
            "ts":        datetime.strptime(parts[0] + parts[1], '%y%m%d%H%M').replace(tzinfo=timezone.utc),
            "callsign":  callsign,
            "grid":      parts[7],
            "frequency": freq_mhz,
            "band":      frequency_to_band(freq_mhz),
            "mode":      "wspr",
            "snr":       int(parts[3]),
            "power":     int(parts[8]),
            "drift":     int(parts[9]),
        })

store.write(docs)
store.close()
