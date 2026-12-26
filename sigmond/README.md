# sigmond modules for the FRC Contesting Dashboard

Two [sigmond](https://github.com/HamSCI/sigmond) clients that run this
dashboard on a ka9q-radio / sigmond station (e.g. W3USR-06), replacing the
WSPRDaemon + `storedb/storedb.py` cron path.

```
RX-888 → radiod (ka9q-radio) ─┬─ wspr-recorder (WSPR)  ─┐
                              └─ psk-recorder (FT8/FT4) ─┴→ /var/lib/sigmond/sink.db
                                                              │  (shared sigmond sink;
                                                              │   hs-uploader reads it too)
                                       frc-spot-store ◀───────┘  read-only tail by row id
                                              │
                                              ▼
                                   SQLite /var/lib/frc/spots.db   (frc-spot-store the only writer)
                                              │  read-only
                                       frc-dashboard  →  http://<station>/frc/
                                   (this repo's Flask app under gunicorn, unchanged)
```

| Client | What it does | Unit | Config |
|---|---|---|---|
| `frc-spot-store` | Tails `sink.db` for `wspr.spots` and `psk.spots` rows, converts them to the dashboard's spots schema, and inserts them into `/var/lib/frc/spots.db` | `frc-spot-store@default` | `/etc/frc-spot-store/frc-spot-store-config.toml` |
| `frc-dashboard` | Runs the existing Flask dashboard (`web-ft:app`) under gunicorn, with receiver call/grid taken from sigmond's station identity | `frc-dashboard@default` | `/etc/frc-dashboard/frc-dashboard-config.toml` |

Both clients follow sigmond CLIENT-CONTRACT v0.8:
`version|inventory|validate --json`, `config show|init|edit|apply`, `daemon`,
a templated `@.service` plus a single-instance alias, `deploy.toml`, and a §13
control socket (`curl --unix-socket /run/frc-spot-store/control.sock http://./status`).
To sigmond they are one component, `frc-contesting` (root `deploy.toml`).

### Spot storage (SQLite)

The spots live in one SQLite file, `/var/lib/frc/spots.db`, in a table
called `spots`. Earlier versions kept them in a MongoDB collection,
`wspr_db.spots`. The station no longer needs MongoDB, its credentials, or
`setup-mongodb.sh`.

* **frc-spot-store** owns the file and writes alone, in WAL mode. Each row
  holds only what the dashboard reads: `ts` (spot time, epoch seconds UTC),
  `callsign`, `grid`, `frequency`, `band`, `mode`, `snr`, `drift` and `power`,
  about 75 bytes per spot. The dashboard derives the `YYMMDD HHMM` times from
  `ts`. A unique key on `(ts, callsign, mode, band)` turns a repeated spot into
  a no-op, so the first stored copy wins; that key also serves the time windows.
  Once an hour the service deletes spots older than `[store] retention_days`
  (default 7; 0 keeps them all) and returns the freed space to the disk. The
  WAL file shrinks back to 16 MB after each checkpoint.
* **Old files.** When frc-spot-store finds a spots file from before this
  schema, it renames it to `spots.db.v1-<YYYYMMDD>`, starts a new one, and
  refills it from the oldest spot still in the sink. Delete the renamed file
  once you no longer need it.
* **frc-dashboard** opens the file read-only, one connection per query.
  `FRC_SPOTS_DB` names the file (default `/var/lib/frc/spots.db`). Set it in
  `/etc/frc-dashboard/env/default.env` if you move `[store] path`.
* Both services run as `frc`. `/var/lib/frc` belongs to `frc`, mode 0750.
  The dashboard needs write access to the directory too, for SQLite's
  `-shm` file, so both units list it as a `StateDirectory`.
* An old config's `[mongodb] retention_days` still counts when the config
  sets no `[store] retention_days`. Spots stored in MongoDB do not move across.

## Install on a sigmond host

**Before you start**, the station needs:

* sigmond with radiod, `wspr-recorder` and `psk-recorder` running and writing
  spots to `/var/lib/sigmond/sink.db`.
* `STATION_REPORTER_ID` and `STATION_GRID` in `/etc/sigmond/coordination.env`.
  Both services take the receiver call and grid from there.
* Debian bookworm or trixie, with internet access during the first install
  (pip fills the venvs). After that the station runs offline.

**With a sigmond that knows `frc-contesting`** nothing is needed: it is standard on
every station that runs station-web and psk-recorder, and `smd align --apply` installs it. To add or
drop it by hand:

```bash
sudo smd install frc-contesting     # both services, and /frc/ on station-web's port 8000
sudo smd start frc-contesting
sudo smd remove frc-contesting      # stops both, gives port 8000 back to station-web
```

sigmond treats this repository as one component with two services: the root
`deploy.toml` and `scripts/install.sh` cover both, and `frc-contesting
version|inventory|validate|status --json` joins their answers.

**With an older sigmond**, or none (this work sits on the `dashboard-integration`
branch until it is merged to `main`):

```bash
sudo -u sigmond git clone -b dashboard-integration https://github.com/HamSCI/frc_contesting.git \
  /opt/git/sigmond/frc-contesting

# Creates the `frc` user and /var/lib/frc, builds both venvs, links units and
# binaries, renders configs, pins CPUs off radiod, starts both services
sudo /opt/git/sigmond/frc-contesting/scripts/install.sh --enable

# Check
frc-contesting validate --json && frc-contesting status --json
```

There you add the nginx line yourself; the installer prints it.

Then open `http://<station>/frc/`. Spots show up on the Map and Table tabs
within one decode cycle.

The dashboard venv installs ka9q-python from `/opt/git/sigmond/ka9q-python`
when that checkout exists. Otherwise it installs it from PyPI. The Waterfall
tab and click-to-listen need it.

**On a new station**, watch radiod while the Waterfall tab is open. The
defaults were measured on W3USR-06 (see [radiod cost](#radiod-cost-read-before-changing-waterfall)).
Click-to-listen also needs radiod's `usb`, `lsb`, `cwu` and `am` presets.

### Updating

`smd align --apply` moves the checkout to the release's commit and restarts both
services. By hand, with an older sigmond:

```bash
cd /opt/git/sigmond/frc-contesting && sudo -u sigmond git pull
sudo scripts/install.sh --enable
```

The installers never overwrite existing configs in `/etc/frc-*/`. A section added in a newer release, such
as `[listen]`, won't appear in an old config file. The code uses that section's
defaults until you add it from `config/frc-dashboard-config.toml.template`.

## Data mapping (sink → `spots`)

| Dashboard field | WSPR (`wspr.spots`) | FT8/FT4 (`psk.spots`) |
|---|---|---|
| `callsign` | `callsign` (`<...>` hashes skipped) | `tx_call` (not `rx_call`, which is the message addressee) |
| `rx_callsign` | sigmond `STATION_REPORTER_ID` (e.g. `W3USR/06`) | same |
| `grid` | `grid` | `grid` |
| `frequency` (MHz) | `frequency_hz / 1e6` | `frequency / 1e6` |
| `band`, `mode` | from frequency; `W2` → `wspr` | from frequency; `ft8` / `ft4` |
| `date`, `time` | `time` → `YYMMDD`, `HHMM` (UTC) | same |
| `snr` | `snr_db` | `snr_db` — **null with the `decode_ft8` decoder** (see below) |
| `drift` (Hz/min) | `drift_hz_per_s × 60` | null |
| `power`, `dt`, `sync` | `pwr_dbm`, `dt`, `sync_quality` | null, `dt`, null |

The translation produces more fields than the table keeps. The table stores
`ts` (epoch seconds, UTC) in place of `date`/`time`, and drops `rx_callsign`
(the dashboard shows its configured callsign), `dt`, `sync`, `jobtype`,
`reporter_id`, `radiod_id`, `decoder`, `source`, `score` and `message`, which
no page reads.

Skipped rows, which `frc-spot-store status --json` counts by reason:
no usable grid (blank, or `RR73` sign-offs), unresolved callsign hash,
FST4W (`F2/F5/F15/F30`), MSK144 (meteor-scatter rows also land in `psk.spots`),
and duplicate decodes (the strongest SNR is kept).

## Behaviour notes

* **Read-only on the sink.** Opened `mode=ro` and never deleted from.
  `hs-uploader` keeps its own cursor (`delete_on_commit = false`), so
  the two never interfere. `smd admin storage trim` ages rows out (about 1 h for psk
  and 24 h for wspr on W3USR-06). If frc-spot-store is down longer than that, the
  rows it missed are gone, and it logs the gap.
* **No loss when the spots database cannot take a write.** The cursor only
  advances after SQLite commits a batch. The service reports `degraded` and retries with backoff.
* **Robust to bad input.** A malformed sink row is counted as `translate_error`
  and skipped, so it can't stall the cursor. If `sink.db` is rebuilt
  (the ids restart), the cursor resets and re-reads it; upserts are idempotent.
* **Duplicates:** within a batch the strongest-SNR decode wins. Across batches
  the first stored copy wins (`INSERT OR IGNORE` on `(ts, callsign, mode, band)`).
* **Gap warnings** (`gap_psk` / `gap_wspr` counters) assume the producer was
  writing continuously. If psk-recorder itself was stopped, the warning can be
  a false positive.
* **First start** backfills everything still in the sink (`start_at = "oldest"`).
* **Retention:** spots older than 7 days go, checked hourly (`[store] retention_days`).
* **Sink reads:** one indexed range read per target (`wspr`, `psk`) every 15 s
  (`[sink] poll_interval_sec`).
* **FT8/FT4 SNR:** psk-recorder's default `decode_ft8` decoder (ft8_lib) emits
  an uncalibrated score, not dB, so `snr` is null. The map popup then leaves out
  the SNR line (and the Drift line, for the same reason). Switching psk-recorder to `decoder_kind = "jt9"` gives calibrated
  SNR with no change needed here. The score is kept in the `score` field.
  **jt9 trial on W3USR-06 (2026-10-08) was rolled back:**
  1. **Sandbox bug.** Under the psk-recorder unit's `ProtectSystem=strict`, every
     `jt9_decode` exits at once because `/tmp` and its working directory are
     read-only. The drop-in `psk-recorder@.service.d/20-frc-jt9-sandbox.conf`
     fixes this by setting `TMPDIR` and the working directory to
     `/var/lib/psk-recorder/tmp`.
  2. **Memory.** With that fixed, jt9 gave real SNR at about 1.1 cores, but it
     costs about 874 MB of shared memory (19 × 48 MB) and its anonymous memory
     grew about 29 MB/min. The host hit a global OOM that killed
     `timestd-core-recorder`, which systemd restarted after about 22 s.
  3. **Leaked segments.** Killed `jt9_decode` processes leave their SysV shm
     segments behind, which need `ipcrm` cleanup.
  Don't retry it without more RAM, fewer jt9 channels, and an upstream fix for
  the growth.
  **Drift** is not reported for FT8/FT4 by either decoder.
* **Resources:** both services are pinned to sigmond's "other" CPU set
  (`smd-cpu-affinity.conf` drop-ins), so they stay off radiod's cores. With a
  sigmond that does not list them, the installers copy another unit's drop-in:
  re-run them after `smd admin diag cpu-affinity --apply`.

## Waterfall tab

The dashboard's **Waterfall** tab shows a live waterfall of each contest band
(10/15/20/40/80/160 m, highest first), newest row at the top, with a UTC time
axis and a 5-60 min span. The **Bands** tab's mini waterfalls read the same
channels (no extra radiod channels).

```
radiod ──spectrum channels (status mcast)──▶ frc-dashboard supervisor (ka9q-python SpectrumStream)
                                                   │  /x/frc-dashboard/waterfall  (control socket)
browser ◀── /api/waterfall (Flask relay) ◀─────────┘
```

* **Source.** One radiod *spectrum* channel per band, through
  ka9q-python's `SpectrumStream`. These are spectrum-only, with no audio
  demodulator, unlike embedding ka9q-web, which opens an audio channel per
  session. The supervisor owns the channels because gunicorn runs several workers.
* **Only while watched.** The tab's iframe loads on first click and stops
  polling when hidden. The supervisor removes the channels 60 s after the last
  request (`idle_timeout_sec`). `frc-dashboard status --json` shows the
  current `waterfall.state`.
* **Browser side.** Rows are uint8 values over -150 to -60 dB. Contrast
  (auto noise floor or manual), palette and layout are applied in the browser.
  Rows are drawn at their own timestamps, so gaps (Pause, restarts, an earlier
  viewing session still in the history) show as black, not as compressed time.
  Hover shows frequency, level and UTC time. The FT8, FT4 and WSPR dial
  frequencies are marked on each axis. Each viewer can reorder, hide and zoom
  bands (Full / CW / SSB / RTTY segments or custom); zoom crops the full-band
  row, so it costs radiod nothing.
* **History.** `history_rows` (default 1800 = 60 min at one row per 2 s) is
  memory only (~1.4 MB per band at 800 bins) and adds no radiod load. It is
  kept across idle stop/start of the channels until the service restarts.
  `/api/waterfall?span=<s>` returns only the last `span` seconds, so a first
  request doesn't download the whole hour.
* **Noise history (#74).** While the channels run, the supervisor keeps the
  median dB of each band's rows, one point per minute for 24 h, at
  `/x/frc-dashboard/noise` (shown in the dashboard's Local PSWS panel).

### radiod cost: read before changing `[waterfall]`

Measured on W3USR-06 (RX-888 at 129.6 MS/s, radiod about 90% of one core).
"Drops" means radiod `filter_drops` summed over **all** of its channels,
including WSPR, FT8 and hf-timestd.

| Configuration (6 bands unless noted) | radiod drops |
|---|---|
| idle (no spectrum channels) | 0 |
| 1,600–2,000 bins, 0.5 s, aligned polls | about 120 gaps in hf-timestd's 10-min sidecars |
| 800 bins, avg 4, 1 s, aligned polls, 20 m at 437.5 Hz bins | **+33,582 in 2.8 min** |
| 20 m alone at 437.5 Hz bins (296,228.57-point FFT) | +7,022 / min |
| 20 m alone at 400 Hz bins (324,000-point FFT) | 0 |
| FFT-friendly bins, avg 4, 1 s, aligned polls | +147 / 72 s |
| FFT-friendly bins, avg 4, 1 s, **staggered** polls | +3 / 72 s |
| FFT-friendly bins, **avg 2, 2 s, staggered** (the defaults) | **0** (2.8 min A/B vs idle; radiod CPU 93% to 94%; hf-timestd sidecars 0 gaps over 30 min) |

Above radiod's 200 Hz crossover, each frame is an FFT of `samprate / rbw`
points over the raw front-end samples. So:

1. **FFT size.** `waterfall.plan_band()` picks the bin width so that
   `samprate / rbw` is a 5-smooth integer (prime factors only 2, 3 and 5).
   The sample rate is read from radiod's status, so this also works at other
   RX-888 rates.
2. **Staggered polls.** The bands start `poll_sec / n_bands` apart, so
   their FFTs never run in the same instant.
3. **Load.** The default is 2 averaged FFTs per row and one row every 2 s.
   Raising `averaging`, `bins` or the band count, or lowering `poll_sec`,
   adds radiod load. Re-measure drops if you change any of them.

### Click to listen

Clicking a waterfall plays that frequency in the browser.

* **Tuning.** In Auto mode, clicks below each band's US phone segment tune
  CW. Above it, the mode is LSB under 10 MHz and USB above. A click near an
  FT8/FT4/WSPR dial frequency tunes that dial in USB. For SSB the click marks
  the middle of the signal, so the dial is set 1.5 kHz to the side and rounded
  to 100 Hz. Use the ±100 Hz / ±1 kHz buttons or ←/→ (Shift = 1 kHz) to adjust.
* **Path.** Each listener gets one radiod audio channel through ka9q-python
  `ensure_channel` (preset `usb`/`lsb`/`cwu`/`am`, 12 kHz, AGC on). This is the
  same kind of channel the WSPR/FT8 recorders run, not a spectrum channel.
  A frequency change retunes the channel in place. A mode change replaces it,
  because radiod stops delivering a channel's audio after a preset change.
  `ensure_channel` sends a gain, which turns AGC off in radiod, so the
  supervisor turns AGC back on. It also reads the output encoding back from
  radiod rather than trusting `ensure_channel`'s first report.
  `RadiodStream` receives it in the supervisor, which streams s16le PCM over
  the control socket (`/x/frc-dashboard/listen/audio`). Flask relays that at
  `/api/listen/audio`, and the browser resamples it with a ScriptProcessor,
  because AudioWorklet needs HTTPS and the dashboard is plain HTTP on the LAN.
* **Limits and cleanup.** At most `[listen] max_listeners` (default 2)
  channels exist at once. Each audio stream also holds one gunicorn thread.
  A channel is removed when you press Stop, close the page (`sendBeacon`), or
  after 15 s with no audio reader or keepalive. Each channel also carries a
  radiod LIFETIME refreshed every 10 s, so it self-destructs if the supervisor dies.
* **Bandwidth.** About 24 kB/s per listener. Latency is about 0.5–1 s
  (0.4 s jitter buffer, capped at 2 s).
* **Live decoding** (browser only, nothing on the station). The listen bar
  decodes what you hear: CW in CW mode, RTTY in a band's RTTY segment, and
  FT8/FT4 on their dial frequencies (Auto), or one forced from the menu.
  FT8/FT4 (`static/js/ft8.js`) is a port of ft8_lib, the library behind the
  station's own `decode_ft8`. On real 20 m slots recorded through this path
  it gives exactly the same messages (169 FT8 + 47 FT4). It decodes each
  15 s / 7.5 s UTC slot as it ends, adds SNR (2500 Hz) and DT, and fills in
  hashed calls (`<...>`) once their full call has been heard. Slots are timed
  against the server's clock (`/api/time`), because a browser's clock can be
  seconds off; any remaining audio delay is measured from the decodes and
  removed.

To turn it off: `[listen] enabled = false`, then `smd restart frc-contesting`.

To turn the tab off: `[waterfall] enabled = false` in
`/etc/frc-dashboard/frc-dashboard-config.toml`, then `smd restart frc-contesting`.

## Full HF tab (0–30 MHz)

The **Full HF** tab shows one live waterfall of everything the receiver hears,
0–30 MHz, with a spectrum trace, a strip naming the amateur bands, the
shortwave broadcast bands and the WWV/CHU time stations, and click-to-listen
(the same listen bar; Auto picks AM outside the amateur bands).

```
radiod ──1 spectrum channel──▶ frc-dashboard supervisor (second WaterfallManager, [fullspan])
                                     │  /x/frc-dashboard/fullspan
browser ◀── /api/spectrum ◀──────────┘
```

* **One channel.** `[fullspan]` (`lo_hz = 0`, `hi_hz = 30000000`, `bins = 4000`)
  plans to 4000 bins of 7.5 kHz: one 17,280-point FFT per frame (2^7·3^3·5, so
  5-smooth), centred on 15 MHz. That is about 1/19 of one contest-band FFT
  (324,000 points at 400 Hz bins), so the whole tab costs radiod less than a
  single band on the Waterfall tab. For a real (RX-888) front end, radiod
  skips bins below DC, so a span starting at 0 Hz is safe. Each frame is a
  16 kB status packet (4000 floats), within radiod's and ka9q-python's 64 kB.
* **Independent lifecycle.** It is a second `WaterfallManager`, so its channel
  starts when the Full HF tab polls and is removed 60 s after it stops,
  whether or not the Waterfall tab is open. `frc-dashboard status --json`
  shows it as `fullspan`.
* **Zoom is a crop.** Scroll/drag zoom and the band presets crop the 0–30 MHz
  row in the browser; they never retune radiod. The resolution stays 7.5 kHz,
  enough to see which bands are open and where the activity is, not to read
  individual signals. Zoomed into a contest band, the tab links to the
  Waterfall tab's narrow channel for detail. When zoomed out, each screen
  column shows the strongest bin it covers, so narrow carriers stay visible.
* **Memory.** 1800 rows × 4000 bins ≈ 7 MB in the supervisor; the browser
  receives about 5 kB per row.

**Measured on W3USR-06 (2026-12-10):** radiod `filter_drops` summed over all
channels were 0 in 2 minutes with only the Full HF channel polled, out of 53
channels including the six Waterfall-tab band channels. The baseline was also 0
in 2 minutes. radiod CPU read 94.5% with the Full HF channel and 107.5% without
it, so its cost is inside the ±10% swing from the station's other load. The
WWV carriers at 10, 15 and 20 MHz stand 6–23 dB above the nearby noise in
their exact bins. Not yet checked: whether the RX-888's anti-alias filter
leaves the top few MHz usable.

To turn the tab off: `[fullspan] enabled = false`, then `smd restart frc-contesting`.

## Files

```
deploy.toml             the component sigmond installs (both services)
scripts/install.sh      runs both installers
sigmond/
├── bin/frc-contesting  one contract command for both services
├── tests/              tests of the three files above
├── scripts/            ensure-user.sh, cpu-affinity.sh (shared)
├── frc-spot-store/     deploy.toml, pyproject.toml, src/frc_spot_store/, systemd/, config/, tests/
└── frc-dashboard/      deploy.toml, pyproject.toml, src/frc_dashboard/ (incl. waterfall.py), systemd/, config/, tests/
```

Waterfall front end (repo root): `routes/waterfall.py`, `templates/waterfall.html`,
`static/js/waterfall.js`, the `.wf-*` styles in `static/css/style.css`, and the
tab in `templates/both.html` + `static/js/dashboard.js`.

Spots database: `/var/lib/frc/spots.db` (with its `-wal` and `-shm` files),
owned by `frc`. No credentials: only `frc` and members of the `frc` group (such as `sigmond`) can read it.
