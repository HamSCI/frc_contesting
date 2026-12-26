# Claude AI Assistance Documentation

## Overview

This document tracks the use of Claude AI (Anthropic) in the development of the HamSCI Contesting and DXing Dashboard project. It serves as both a historical record and a guide for future AI-assisted development sessions.

---

## Purpose

This documentation serves to:

1. **Maintain Transparency**: Record all AI contributions to the project
2. **Ensure Continuity**: Help future Claude sessions understand the project context
3. **Provide Guidelines**: Establish best practices for AI-assisted development
4. **Track Model Usage**: Document which LLM models were used and when
5. **Enable Reproducibility**: Allow others to understand how AI was used in development

---

## LLM Models Used

### Model History

| Date | Model Name | Model ID | Used For | Primary Developer |
|------|------------|----------|----------|------------------|
| January 7, 2026 | Claude (unknown) | unknown | Security fixes, environment variable configuration, documentation | Nathaniel Frissell |
| January 12, 2026 | Claude (unknown) | unknown | API performance optimization attempts | Nathaniel Frissell |
| January 22, 2026 | Claude Sonnet 4.5 | claude-sonnet-4-5-20250929 | Requirements document creation and refinement | Nathaniel Frissell |
| February 2, 2026 | Claude Opus 4.5 | claude-opus-4-5-20251101 | Project planning, gap analysis, issue board setup | Nathaniel Frissell |
| February 9, 2026 | Claude Opus 4.6 | claude-opus-4-6 | Milestone 1 issue creation, workload balancing, project board setup | Nathaniel Frissell |
| February 13, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | Vendor Leaflet.js + offline basemap (Issue #37, FR-OFF-01/03/04/06) | Liam Miller |
| February 21, 2026 | Claude Opus 4.6 | claude-opus-4-6 | Receiver config extraction to .env (Issue #38) | Liam Miller |
| February 21, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | Connection status indicator in header (Issue #36, FR-UI-03) | Liam Miller |
| February 21, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | DB health check + smarter last-updated timestamp (Issue #41) | Liam Miller |
| February 22, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | ITU zone boundary overlay (FR-MAP-09) | Liam Miller |
| February 22, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | Extract inline CSS to central stylesheet (static/css/style.css) | Liam Miller |
| February 27, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | Milestone 1 audit (#32-#41), #36/#38/#40/#41 fixes, polyline removal, lastInterval sync, documentation | Liam Miller |
| March 1, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | 404 error diagnosis (OSM tile layer vs offline basemap conflict) | Liam Miller |
| March 1, 2026 | Claude Sonnet 4.6 | claude-sonnet-4-6 | Issue #37 re-fix: offline basemap, favicon, shadow 404, label a11y, lastInterval cross-iframe sync | Liam Miller |
| October 8, 2026 | Claude Opus 5.5 | claude-opus-5-5 | sigmond modules: frc-spot-store (ka9q sink → MongoDB) + frc-dashboard, deployed on W3USR-06 | Owen Ruzanski |
| October 19, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Waterfall tab: live contest-band waterfalls from radiod spectrum channels | Owen Ruzanski |
| October 21, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Click-to-listen audio on the Waterfall tab | Owen Ruzanski |
| November 15, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Click-to-listen deployed to W3USR-06; encoding/AGC/retune fixes | Owen Ruzanski |
| November 16, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Project board backlog #59–#74 (branch dashboard-backlog), overnight | Owen Ruzanski |
| November 16, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Live CW/RTTY decoding in the listen bar (branch cw-rtty-decoder) | Owen Ruzanski |
| November 16, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Live FT8/FT4 decoding in the listen bar (branch browser-ft8-ft4-decoding) | Owen Ruzanski |
| November 16, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Issue #76: waterfall band-plan/marker/axis alignment (branch fix-76-waterfall-alignment) | Owen Ruzanski |
| November 18, 2026 | Claude Opus 5.5 | claude-opus-5-5 | States tab → 85 ARRL/RAC Sweepstakes sections | Owen Ruzanski |
| November 18, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Issue #77: FRC/W3USR/HamSCI logos, About panel, credits and funding | Owen Ruzanski |
| December 8, 2026 | Claude Opus 5.5 | claude-opus-5-5 | Full HF tab: one 0–30 MHz waterfall from a single radiod spectrum channel | Owen Ruzanski |
| December 24, 2026 | Claude Opus 5.5, Claude Sonnet 5.5 | claude-opus-5-5, claude-sonnet-5-5 | Lean version for PSWS stations: SQLite, nginx at /frc/, compact and incremental answers (branch `psws-lean`) | Michael Hauan |
| December 26, 2026 | Claude Opus 5.6 | claude-opus-5-6 | MongoDB setup text replaced in the guides; pull request prepared | Michael Hauan |

### Current Model

**Model**: Claude Opus 5.5
**Model ID**: claude-opus-5-5
**Context Window**: Large (suitable for entire codebase analysis)

---

## Project Context for Claude

### Project Summary

The HamSCI Contesting and DXing Dashboard is a real-time web application designed to help amateur radio operators optimize their HF transmissions during contests and DX operations. The dashboard visualizes propagation data from the HamSCI Personal Space Weather Station (PSWS) network, which collects WSPR, FT8, and FT4 digital mode spots.

### Key Technical Details

- **Data Source**: MongoDB database populated by WSPRDaemon software
- **Supported Modes**: WSPR, FT8, FT4
- **Update Cycles**: WSPR: 2 min, FT8: 15 sec, FT4: 7.5 sec
- **Typical Spot Rate**: 10-100 spots per 2-minute WSPR cycle
- **Geographic Coverage**: Worldwide (ionospheric propagation dependent)
- **Frequency Range**: 0.3-30 MHz (all HF amateur bands)

### Related Components

- **RX-888 MkII**: HF SDR Receiver with 30 MHz bandwidth
- **KA9Q-radio**: Multichannel SDR software
- **WSPRDaemon**: WSPR/FT8/FT4 decoder and database uploader
- **MongoDB**: Database with existing schema from WSPRDaemon

### Key Documents

- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) - Formal requirements specification (primary reference)
- [README.md](README.md) - Complete technical documentation
- [OPERATOR_GUIDE.md](OPERATOR_GUIDE.md) - User guide for radio operators
- [CONTRIBUTING.md](CONTRIBUTING.md) - Developer contribution guidelines
- [HamSCI Workshop 2025 Poster](references/Ruzankski,%20Owen%20-%20FRC_W3USR_POSTER%20-%20HamSCI%20Workshop%202025.pdf) - Project overview and goals
- [FRC Proposal](references/20250123%20FRC%20Proposal.pdf) - Detailed project proposal

---

## AI Contributions by Session

### Session 1: Security and Environment Configuration
**Date**: January 7, 2026
**Model**: Claude (unknown)
**Contributor**: Nathaniel Frissell
**Scope**: Security improvements and credential management

**Activities**:
- Implemented environment variable configuration using `.env` files
- Redacted exposed credentials from git history
- Created `.env.example` template file
- Updated security documentation and notices
- Fixed WSPRDaemon URL references
- Enhanced README with security best practices

### Session 2: API Performance Optimization
**Date**: January 12, 2026
**Model**: Claude (unknown)
**Contributor**: Nathaniel Frissell
**Scope**: Attempted performance improvements to API endpoints

**Activities**:
- Investigated API performance bottlenecks
- Attempted optimizations for spot data queries
- Work in progress (results unclear from commit history)

### Session 3: Requirements Document Creation (Continued Below)
**Date**: January 22, 2026
**Model**: Claude Sonnet 4.5 (claude-sonnet-4-5-20250929)
**Contributor**: Nathaniel Frissell
**Scope**: Creation of formal REQUIREMENTS.md specification

**Activities**:
- Synthesized information from README, OPERATOR_GUIDE, HamSCI poster, and FRC proposal
- Created structured requirements document with functional and non-functional requirements
- Defined RFC 2119-based requirement levels (SHALL/SHOULD/MAY)
- Documented core operator questions the dashboard must answer
- Specified offline-first design constraint (no CDN dependencies, LAN-only operation)
- Created acceptance criteria and validation checklist
- Documented user stories for different operator types
- Listed future considerations and open questions
- Created this CLAUDE.md documentation file

---

## Guidelines for Using Claude on This Project

### Before Starting a Session

1. **Read Key Documents**: Always read [docs/REQUIREMENTS.md](REQUIREMENTS.md) first to understand project scope
2. **Check Git Status**: Review recent commits to understand current state
3. **Review This File**: Check the session history above for context
4. **Understand Offline Constraint**: Remember this system MUST work without internet access

### During Development

1. **Maintain Consistency**: Follow existing code style and conventions
2. **Document Changes**: Update relevant documentation when making changes
3. **Test Incrementally**: For code changes, test each component before moving on
4. **Ask for Clarification**: When requirements are ambiguous, ask rather than assume
5. **Respect Dependencies**: Never add external CDN dependencies (offline-first requirement)

### Requirements Document Changes

When modifying [docs/REQUIREMENTS.md](REQUIREMENTS.md):

1. **Update Version Number**: Bump the version (1.0 → 1.1, etc.)
2. **Update Date**: Set to the current date
3. **Update Document History**: Add a new row with:
   - Version number
   - Date
   - ISO 8601 timestamp
   - Author name
   - LLM model and ID
   - Summary of changes
4. **Maintain Consistency**: Ensure SHALL/SHOULD/MAY match Must/Should/May priorities
5. **Update This File**: Add a new session entry in the "AI Contributions by Session" section

### Code Development Best Practices

1. **Follow Offline-First**: Requirements FR-OFF-01 through FR-OFF-08 are MUST requirements
2. **Vendor Dependencies**: Never add CDN dependencies; vendor all libraries locally
3. **Local Assets Only**: All JavaScript, CSS, GeoJSON, and images must be in repository
4. **Handle Invalid Data**: MongoDB may contain malformed grid squares; catch exceptions
5. **Optimize Performance**: Client-side filtering prevents excessive database load
6. **Session Storage**: Use sessionStorage for filter persistence across reloads
7. **Environment Variables**: Never commit credentials; always use `.env` files

### Communication Style

- Use clear, technical language
- Reference requirement IDs (e.g., FR-MAP-01) when discussing features
- Cite line numbers when discussing code (e.g., `services/spots.py:74`)
- Provide rationale for technical decisions
- Use amateur radio terminology correctly (bands, modes, propagation, etc.)

---

## Instructions for Future Claude Sessions

### On First Message

1. Read [docs/REQUIREMENTS.md](REQUIREMENTS.md) to understand the project
2. Read [CLAUDE.md](CLAUDE.md) (this file) to understand the AI contribution history
3. Check `git log` to see recent changes
4. Ask the user what they would like to work on

### For Requirements Work

- Requirements changes should follow the format established in v1.0
- Always maintain the SHALL/SHOULD/MAY and Must/Should/May consistency
- Document all changes in the Document History section
- Update this CLAUDE.md file with session notes

### For Implementation Work

- Reference the requirements document frequently
- Prioritize Must requirements over Should requirements
- **CRITICAL**: Remember the offline-first constraint (FR-OFF-01 through FR-OFF-08)
- Never add external CDN dependencies or external API calls
- All assets must be vendored locally in the repository
- Test with realistic spot data from MongoDB
- Verify geographic lookups work correctly (countries, CQ zones, ITU zones)
- Ensure client-side filtering performs efficiently

### For Documentation Work

- Keep documentation concise but complete
- Use RFC 2119 keywords (SHALL/SHOULD/MAY) consistently
- Include examples where helpful
- Update version history appropriately
- Reference external amateur radio resources appropriately

---

## Technical Constraints to Remember

### CRITICAL: Offline-First Design

**The system MUST operate without any internet connectivity beyond the local LAN.**

This is not optional. The dashboard must be deployable at remote contest stations, field day sites, or emergency operations centers where internet access may be unreliable, restricted, or unavailable.

**Requirements:**
- All JavaScript libraries vendored locally (Leaflet.js, Turf.js, etc.)
- All CSS stylesheets vendored locally
- All GeoJSON boundary files included in repository
- All marker icons and image assets vendored locally
- Zero external HTTP/HTTPS requests for core functionality
- System operates with only MongoDB and Flask server accessible

### Must-Have Features (SHALL/Must)

**Core Operator Questions:**
- What bands are open and where? (FR-Q-01)
- When did they open/close? (FR-Q-02)
- Which band has the most activity? (FR-Q-04)
- What direction are signals coming from? (FR-Q-05)
- Is [specific band] open to [specific region]? (FR-Q-06)

**Map View:**
- Interactive world map (FR-MAP-01)
- Colored star markers by band at TX locations (FR-MAP-02)
- Receiver location marker (FR-MAP-04)
- Zoom and pan support (FR-MAP-05)
- Clickable markers with spot details (FR-MAP-06)
- Real-time spot counter by band (FR-MAP-07)
- CQ zone boundary overlay with labels (FR-MAP-08)
- ITU zone boundary overlay (FR-MAP-09)

**Table View:**
- Region × Band matrix display (FR-TBL-01)
- Spot counts per region-band combination (FR-TBL-02)
- Highlight active propagation cells (FR-TBL-03)
- Focus on 6 contest bands (FR-TBL-04)
- Map CQ zones to geographic regions (FR-TBL-05)
- Total spot counter (FR-TBL-06)

**Filtering:**
- Time-based filtering (last N minutes) (FR-FLT-01)
- Band filtering (all/individual/contest bands) (FR-FLT-02)
- Country filtering with "Non-US" option (FR-FLT-03)
- Continent filtering (FR-FLT-04)
- CQ zone filtering (1-40) (FR-FLT-05)
- ITU zone filtering (1-90) (FR-FLT-06)
- Mode filtering (WSPR/FT8/FT4) (FR-FLT-07)
- Filter persistence via session storage (FR-FLT-08)
- Client-side filtering for performance (FR-FLT-09)

**Geographic Processing:**
- Maidenhead grid to lat/lon conversion (FR-GEO-01)
- Point-in-polygon lookups (countries, CQ zones, ITU zones) (FR-GEO-02-04)
- GeoJSON boundary file loading (FR-GEO-05)
- Handle invalid grid squares gracefully (FR-GEO-06)

**User Interface:**
- Three view modes: map, table, combined (FR-UI-01)
- Consistent band color coding (FR-UI-02)
- Connection status indicators (FR-UI-03)
- Modern, clean, uncluttered design (FR-UI-04-07)

**Offline/Local Network:**
- Function completely without internet (FR-OFF-01)
- Local-network-only deployment support (FR-OFF-02)
- All JavaScript libraries vendored (FR-OFF-03)
- All CSS frameworks vendored (FR-OFF-04)
- All GeoJSON files in repository (FR-OFF-05)
- All icons/images local (FR-OFF-06)
- No external API calls required (FR-OFF-07)
- Operate with only MongoDB + Flask accessible (FR-OFF-08)

### Highly Desired Features (SHOULD/Should)

- Maximum Usable Frequency (MUF) display (FR-Q-03)
- CSV export support (FR-EXP-03)
- External data integration: RBN, PSK Reporter, DX Cluster (FR-EXP-04) - must be optional
- Clear visual feedback for filter changes (FR-UI-08)
- Tablet and desktop browser support (FR-UI-09)
- Dual-column table layout (FR-TBL-07)
- User filter preferences across reloads (FR-RT-04)

### Optional Features (MAY/May)

- Light and dark themes (FR-UI-10)
- N1MM+ Logger integration (FR-EXP-05)
- Rate limiting (NFR-SEC-05)
- Optional authentication (NFR-SEC-06)
- Automated tests (NFR-MAINT-05)
- Docker deployment (NFR-DEPLOY-06)

---

## Database Schema Reference

MongoDB collection: `wspr_db.spots`

```javascript
{
  _id: ObjectId("..."),
  callsign: "W1ABC",           // Transmitter callsign
  rx_callsign: "KD3ALD",       // Receiver callsign
  grid: "FN42hx",              // 6-character Maidenhead grid
  frequency: 14.097062,        // Frequency in MHz
  band: "20m",                 // Band designation
  mode: "wspr",                // Mode: "wspr", "ft8", or "ft4"
  snr: -15,                    // Signal-to-noise ratio in dB
  drift: 0,                    // Frequency drift in Hz/minute
  power: 23,                   // Transmit power in dBm (WSPR only)
  dt: -0.70,                   // Decode time offset in seconds (WSPR only)
  sync: 0.78,                  // Decoder sync quality metric (WSPR only)
  jobtype: 2,                  // Decoder pass/job type (WSPR only)
  date: "260107",              // Date in YYMMDD format
  time: "1430"                 // Time in HHMM UTC format
}
```

**Note**: `power`, `dt`, `sync`, and `jobtype` were added to `storedb/storedb.py`'s
parser on August 3, 2026. Before that date, the parser also mislabeled columns —
`snr` actually held the decoder's sync-quality metric, and `drift` actually held
the `dt` time-offset value; the real SNR was discarded under a meaningless `db`
key, and power/drift/jobtype were never captured. Documents ingested before the
fix keep those old, mislabeled field values — there's no retroactive migration
for already-stored spots.

**Important**: This schema is defined by WSPRDaemon and cannot be modified. The dashboard must work with this format.

---

## Amateur Radio Context

### Band Designations

| Band | Frequency Range | Typical Contest Use |
|------|----------------|---------------------|
| 160m | 1.8-2.0 MHz | Night-time, low-noise locations |
| 80m | 3.5-4.0 MHz | Night-time, regional/DX |
| 40m | 7.0-7.3 MHz | Night/day, reliable DX |
| 30m | 10.1-10.15 MHz | WSPR-only, no contests |
| 20m | 14.0-14.35 MHz | Daytime workhorse DX band |
| 17m | 18.068-18.168 MHz | Daytime, limited contest use |
| 15m | 21.0-21.45 MHz | Daytime DX, solar cycle dependent |
| 12m | 24.89-24.99 MHz | Limited contest use |
| 10m | 28.0-29.7 MHz | High solar activity, sporadic E |

**Contest Bands**: The 6 most important contest bands are 160m, 80m, 40m, 20m, 15m, 10m.

### Geographic Zones

- **CQ Zones**: 40 zones worldwide (used in CQWW contests)
- **ITU Zones**: 90 zones worldwide (used in some ARRL contests)
- **Maidenhead Grid**: 6-character grid squares (e.g., FN42hx) for location precision

### Digital Modes

- **WSPR**: Weak Signal Propagation Reporter (2-minute cycles, very weak signals)
- **FT8**: Fast Text 8 (15-second cycles, moderate signals)
- **FT4**: Fast Text 4 (7.5-second cycles, contesting mode)

---

## Contact and Collaboration

**Project Developers**:
- Owen Ruzanski (KD3ALD) - Lead student developer
- Liam Miller (KD3BVX) - Student developer
- Dr. Nathaniel Frissell (W2NAF) - Faculty advisor and project lead

**Project**: HamSCI Personal Space Weather Station (PSWS) Dashboard Development
**Institution**: University of Scranton, Department of Physics/Engineering
**Amateur Radio Club**: W3USR (University of Scranton), Frankford Radio Club

**Funding**:
- Frankford Radio Club (FRC)
- NASA 80NSSC25K7026
- NSF Grants AGS-2432821, AGS-2432822, AGS-2432824, and AGS-2432823
- Amateur Radio Digital Communications (ARDC)

For questions about this project or the use of AI assistance, please refer to the project documentation or contact the project lead.

### Session 4: Project Planning and Issue Board Setup
**Date**: February 2, 2026
**Model**: Claude Opus 4.5 (claude-opus-4-5-20251101)
**Contributor**: Nathaniel Frissell (W2NAF)
**Scope**: Semester project planning, gap analysis, GitHub project board setup
**Status**: Complete

**Activities**:
- Performed comprehensive gap analysis of existing codebase against REQUIREMENTS.md (~85% complete)
- Identified critical blocker: Leaflet.js loaded from CDN, violating offline-first requirements (FR-OFF-01/03/04)
- Identified other gaps: ITU zone overlay not rendered, no connection status indicators, no last-update timestamp, hardcoded receiver config, inline CSS, no tests
- Found code quality issues: bandColorMap defined twice in map_ft.js, time parsing duplicated between map_ft.js and table_ft.js, broken onload.js script reference in templates
- Closed all 6 existing open issues (#7, #8, #17, #18, #23, #24) to start fresh
- Created Issue #30: Set-Up and Install W3USR WSPRDaemon System (due Feb 9, on project board "Ready")
- Created Issue #31: Install, Test, and Debug Current DXDashboard (due Feb 16, assigned KD3ALD, blocked by #30, on project board "Ready")
- Set up GitHub project board access (HamSCI project #9) and verified issue placement
- Drafted full semester project plan with 3 milestones (later expanded to 4 in Session 5)
- Plan saved to `docs/PROJECT_PLAN.md` (git-tracked)

**Team Structure Documented**:
- W2NAF: Project manager/PI
- KD3ALD: Lead student developer (architecture, modularity)
- KD3BVX: Student developer (propagation models, science)
- Contributors: Additional CS students for discrete, well-scoped tasks

### Session 5: Milestone 1 Issue Creation and Workload Balancing
**Date**: February 9, 2026
**Model**: Claude Opus 4.6 (claude-opus-4-6)
**Contributor**: Nathaniel Frissell (W2NAF)
**Scope**: Finalize Milestone 1 issues, balance workload, update project board
**Status**: Complete

**Activities**:
- Reviewed draft PROJECT_PLAN.md and identified workload imbalance (KD3ALD had 5 Milestone 1 issues, KD3BVX had 1)
- Redistributed Milestone 1 work evenly: 5 issues each for KD3ALD and KD3BVX
- Created GitHub labels: `architecture`, `offline-first`, `UI/UX`, `science`, `blocker`, `milestone-1`
- Created 10 new GitHub issues (#32-#41) for Milestone 1, all assigned and on project board
- Added `milestone-1` label to existing issues #30 and #31
- Set target dates on all 12 Milestone 1 issues on the project board
- Added new Milestone 3: Frankford Radio Club Demo (Apr 14) — sponsor feedback session before Hamvention
- Renumbered old Milestone 3 to Milestone 4 (Hamvention, May 14)
- Updated PROJECT_PLAN.md to reflect 4-milestone structure and actual issue assignments
- Decision: create issues incrementally by milestone (Milestone 1 only for now to keep board focused)

**Milestone 1 Issue Assignments (all on project board, status "Ready")**:
- **KD3ALD**: #31 Install/Test, #32 Remove onload.js, #33 Backend split, #34 config.js, #35 utils.js, #36 Connection status
- **KD3BVX**: #37 Vendor Leaflet, #38 Receiver config, #39 Central CSS, #40 ITU overlay, #41 Timestamp
- Key dependency: KD3BVX #38 (receiver config, due Feb 20) must finish before KD3ALD #34 (config.js, due Feb 21)

**Next Session Goals**:
- Check progress on #30 (WSPRDaemon setup) and #31 (Install/Test/Debug)
- Once Milestone 1 is underway, create Milestone 2 issues (7 issues for HamSCI Workshop)
- Resolve open decisions: great circle path rendering, MUF estimation approach

### Session 6: Vendor Leaflet.js + Offline Basemap (Issue #37, FR-OFF-01/03/04/06)
**Date**: February 13, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Remove all external CDN dependencies from the map view; serve Leaflet and basemap tiles entirely from local files
**Status**: Complete

**Activities**:
- Downloaded Leaflet 1.9.4 (JS, CSS, 5 marker icon PNGs) to `static/vendor/leaflet/` — replaces `unpkg.com` CDN references in both active templates
- Replaced OpenStreetMap tile layer (`tile.openstreetmap.org`) in `map_ft.js` with `loadOfflineBasemap()`: loads three Natural Earth GeoJSON files from `static/vendor/basemap/` and renders them as Leaflet vector layers
- Basemap uses blue ocean background (CSS), light land fill (`ne_50m_land.json`), dark country borders (`ne_50m_admin_0_countries.json`), and lighter state/province borders (`states-50m.json`)
- Initial implementation used world-atlas TopoJSON (designed for D3.js), which caused antimeridian wrapping artifacts (horizontal lines across Russia/Antarctica); replaced with Natural Earth GeoJSON which is pre-split at the antimeridian and renders correctly in Leaflet
- Added `maxBounds` to map initialization to prevent scrolling past ±180°
- Updated `templates/index_ft.html` and `templates/index_wcount.html`: replaced `https://unpkg.com/leaflet/...` with `vendor/leaflet/...`
- Updated `README.md` and `docs/CLAUDE.md`

**Note**: `static/vendor/` and GeoJSON files are git-tracked and included in the repository. No separate download is needed after a fresh clone.

**Files Modified**:
- `static/vendor/leaflet/` — new directory (leaflet.js, leaflet.css, images/)
- `static/vendor/basemap/` — new directory (ne_50m_land.json, ne_50m_admin_0_countries.json, states-50m.json)
- `static/js/map_ft.js` — removed OSM tile layer, added `loadOfflineBasemap()`, added `maxBounds`
- `templates/index_ft.html` — local Leaflet CSS/JS references
- `templates/index_wcount.html` — local Leaflet CSS/JS references
- `README.md` — vendor file download instructions, project structure, map view notes
- `docs/CLAUDE.md` — session record

---

### Session 7: Extract Receiver Callsign and Grid Square into .env (Issue #38)
**Date**: February 21, 2026
**Model**: Claude Opus 4.6 (claude-opus-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Remove hardcoded receiver callsign and grid square; make configurable via .env
**Status**: Complete

**Activities**:
- Added `RECEIVER_CALLSIGN` and `RECEIVER_GRIDSQUARE` to `.env.example` with placeholder values
- Loaded new env vars in `web-ft.py` via `os.getenv()` with backward-compatible defaults
- Replaced hardcoded `"FN21ni"` in `fetch_wspr_spots()` and `fetch_wspr_spots_tb()` with `RECEIVER_GRIDSQUARE`
- Added `GET /config` REST API endpoint to serve receiver callsign and grid square to frontend
- Updated `table_ft.js`: replaced hardcoded `const call = "KD3ALD"` with `let call = ""` populated via `fetch('/config')`
- Updated `README.md`: revised "Receiver Station Configuration" section and added `/config` endpoint to API documentation

**Files Modified**:
- `.env.example` — receiver station config section added, real credentials removed
- `web-ft.py` — env var loading, `RECEIVER_GRIDSQUARE` substitution, `/config` endpoint
- `static/js/table_ft.js` — dynamic callsign loading from `/config`
- `README.md` — updated configuration and API documentation

### Session 8: Connection Status Indicator (Issue #36, FR-UI-03)
**Date**: February 21, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Add visible connection status indicator to all dashboard views
**Status**: Complete

**Activities**:
- Added `GET /health` endpoint to `web-ft.py` returning `{"status": "ok"}` (HTTP 200)
- Created `static/js/connection_status.js`: polls `/health` every 30 seconds, updates colored dot in header (yellow = checking, green = connected, red = disconnected)
- Updated `templates/index_ft.html`: added `.status-dot` CSS, indicator `<div>` between `<h1>` and `<h3>`, and `<script>` tag for `connection_status.js`
- Updated `templates/table_ft.html`: same CSS, indicator `<div>` below `<h1>`, and `<script>` tag
- `both.html` required no changes — its iframes load `/map` and `/table` which already include the indicator
- Updated `README.md`: added feature to Key Features, `/health` to architecture diagram and API docs, `connection_status.js` to project structure, new Connection Status Indicator section in Frontend Components
- Updated `docs/CLAUDE.md`: model history table and this session entry

**Files Modified**:
- `web-ft.py` — `/health` endpoint added
- `static/js/connection_status.js` — new file (polling logic)
- `templates/index_ft.html` — CSS + indicator HTML + script tag
- `templates/table_ft.html` — CSS + indicator HTML + script tag
- `README.md` — documentation updates
- `docs/CLAUDE.md` — session record

### Session 9: DB Health Check + Smarter Last-Updated Timestamp (Issue #41)
**Date**: February 21, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Make `/health` verify MongoDB; add 3-state indicator; smarter "Last updated" / "Last spot" timestamp
**Status**: Complete

**Activities**:
- Updated `/health` in `web-ft.py` to ping MongoDB via `client.admin.command('ping')` — returns 503 + `{"status": "db_error"}` when DB is down
- Added `GET /latest-spot-time` endpoint: queries for most recent spot in MongoDB, returns `{"found": true, "time": "HH:MM:00 UTC"}` or `{"found": false}`
- Updated `static/js/connection_status.js`: added `dberror` state (orange dot, "DB Unavailable" label); maps HTTP 200 → connected, 503 → dberror, network error → disconnected
- Added `.status-dberror { background: #f97316 }` CSS to `templates/index_ft.html` and `templates/table_ft.html`
- Updated `static/js/map_ft.js`: conditional timestamp — "Last updated: HH:MM:SS UTC" when spots were found; falls back to `GET /latest-spot-time` → "Last spot: HH:MM:00 UTC" when none
- Updated `static/js/table_ft.js`: `buildTable()` now returns `total`; conditional timestamp logic moved to `loadSpots()` with same fallback pattern
- Updated `README.md` and `docs/CLAUDE.md`

**Files Modified**:
- `web-ft.py` — `/health` updated, `/latest-spot-time` added
- `static/js/connection_status.js` — 3-state indicator
- `templates/index_ft.html` — `.status-dberror` CSS
- `templates/table_ft.html` — `.status-dberror` CSS
- `static/js/map_ft.js` — conditional timestamp
- `static/js/table_ft.js` — `buildTable()` returns total, conditional timestamp in `loadSpots()`
- `README.md` — documentation updates
- `docs/CLAUDE.md` — session record

### Session 10: Milestone 1 Completion Audit, Bug Fixes, Polyline Removal, and lastInterval Sync
**Date**: February 27, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Verify all Milestone 1 issues (#32-#41 excl. #37); implement fixes for #36, #38, #40, #41; remove TX→RX polylines; sync lastInterval across map and table views; update all documentation
**Status**: Complete

**Activities**:
- Audited issues #32-#41 (excl. #37): confirmed #32, #33, #34, #35, #39 complete; found #36, #38, #40, #41 incomplete
- Renamed `RECEIVER_GRID` → `RECEIVER_GRIDSQUARE` in `app.py` to align with `.env.example`; fixed same key name in `services/spots.py` (KeyError bug)
- Added `receiver_grid` to `/config` JSON response in `routes/api.py`
- Replaced hardcoded `callsign`/`gridSquare` in `static/js/config.js` with `loadStation()` async method that fetches from `/config` (#38)
- Added `setStatus()` and `setLastUpdated()` helpers to both `map_ft.js` and `table_ft.js`; wrapped `fetch()` calls in try/catch to drive status indicator on success/error (#36/#41)
- Added `renderITUZones()` function to `map_ft.js` (modeled after `loadCqZones()`); uses `ITUZoneFeat` from utils.js and `itu_zone_number` GeoJSON property; assigns `ituZoneBordersLayer`/`ituZoneLabelsLayer` (#40)
- Fixed implicit global `cqZoneLabelsLayer` in `map_ft.js` with explicit `let` declaration
- Removed TX→RX polyline creation, popup, and layer tracking from `map_ft.js`; grey lines no longer appear on map
- Fixed runtime ReferenceError: renamed `ituZoneFeatures` → `ITUZoneFeat` in `renderITUZones()` to match utils.js global
- Fixed `map_ft.js` DOMContentLoaded: guarded line that unconditionally overwrote sessionStorage-restored lastInterval with URL param fallback
- Added sessionStorage read on load and write on `loadSpots()` to `table_ft.js` so lastInterval is shared between map and table views
- Updated `README.md`: corrected band color config reference, `/config` response key, map view features, project structure, dev/deploy instructions, footer date
- Updated `OPERATOR_GUIDE.md`: removed grey-lines references, added v3.0 version history entry
- Updated `docs/CLAUDE.md`: model history, current model, removed FR-MAP-03, communication style example

**Files Modified**:
- `app.py` — RECEIVER_GRID → RECEIVER_GRIDSQUARE
- `routes/api.py` — added receiver_grid to /config response
- `services/spots.py` — RECEIVER_GRID → RECEIVER_GRIDSQUARE (both fetch functions, KeyError fix)
- `static/js/config.js` — dynamic loadStation() replacing hardcoded station block
- `static/js/map_ft.js` — setStatus/setLastUpdated, renderITUZones, polyline removal, ITUZoneFeat fix, cqZoneLabelsLayer declaration, lastInterval sessionStorage guard
- `static/js/table_ft.js` — setStatus/setLastUpdated, CONFIG.loadStation(), lastInterval sessionStorage read/write
- `README.md` — multiple accuracy fixes throughout
- `OPERATOR_GUIDE.md` — polyline references removed, v3.0 version entry added
- `docs/CLAUDE.md` — session record, model history updated

### Session 11: 404 Error Investigation (map_ft.js) — Resolved in Session 12
**Date**: February 28 – March 1, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Diagnose browser console "Failed to load resource: 404 NOT FOUND" at `null:1` in map view
**Status**: Diagnosed; fixed in Session 12

**Diagnosis**:
- Root cause: `static/js/map_ft.js` still called `L.tileLayer(CONFIG.map.tileUrl, ...)` where `tileUrl` = `"https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"` — active external tile layer violating FR-OFF-01/07
- `loadOfflineBasemap()` from Session 6 was lost in a later merge; the local basemap GeoJSON files in `static/vendor/basemap/` were present but not being loaded

---

### Session 12: Issue #37 Complete Fix — Offline Basemap, Favicon, Shadow 404, Label A11y, lastInterval Sync
**Date**: March 1, 2026
**Model**: Claude Sonnet 4.6 (claude-sonnet-4-6)
**Contributor**: Liam Miller (KD3BVX)
**Scope**: Complete Issue #37 offline-first requirements; fix several additional bugs found during testing
**Status**: Complete

**Activities**:
- Re-applied CDN fix to `templates/index_ft.html` (had been overwritten): `https://unpkg.com/leaflet/dist/leaflet.js` → `vendor/leaflet/leaflet.js`
- Replaced `L.tileLayer(CONFIG.map.tileUrl, ...)` in `map_ft.js` with `loadBasemap()` — fetches `ne_50m_land.json`, `ne_50m_admin_0_countries.json`, and `states-50m.json` from `static/vendor/basemap/` and renders them as Leaflet GeoJSON vector layers; land fill `#e8e0d8`, country borders `#888`, state borders `#bbb`
- Removed `tileUrl` and `tileOptions` from `CONFIG.map` in `config.js` (no longer used)
- Added `background-color: #a8d5e8` (ocean blue) to `#map` in `style.css` so the ocean areas are visually distinct from land
- Added `/favicon.ico` route to `routes/views.py` returning HTTP 204 — eliminates the browser-generated 404 on every page load
- Fixed Leaflet marker shadow 404 loop: `L.Icon.Default.prototype.options.shadowUrl = null` → `shadowUrl = ''` still caused Leaflet to construct `imagePath + ''` = `vendor/leaflet/images/`; replaced both overrides with `L.Icon.Default.prototype.createShadow = function() { return null; }` which prevents the shadow element from being created at all
- Fixed accessibility issue in `templates/table_ft.html`: added `for="lastInterval"` and `for="threshold"` attributes to two `<label>` elements that were missing them (DevTools flagged "no label associated with a form field")
- Implemented bidirectional `lastInterval` sync between map and table iframes: both views now write to `localStorage` (in addition to `sessionStorage`) when the value changes; each view has a `window.addEventListener("storage", ...)` listener that updates its own input and calls `loadSpots()` when the other frame changes the value — fixes the issue where updating interval in one pane did not update the other

**Technical notes**:
- `sessionStorage` is isolated per iframe even when same-origin; `localStorage` is shared and fires the `storage` event in all other same-origin frames — that is why switching to `localStorage` enables cross-iframe sync
- `createShadow` override is the correct Leaflet API to suppress shadow rendering; setting `shadowUrl` to any string (including empty) still causes URL construction internally
- The `storage` event only fires in frames *other than* the one that wrote the value, so there is no infinite loop risk

**Files Modified**:
- `templates/index_ft.html` — CDN `<script>` tag re-fixed to local vendor path
- `static/js/map_ft.js` — `loadBasemap()` added, `L.tileLayer` removed, `createShadow` override, `localStorage` write + `storage` listener
- `static/js/config.js` — `tileUrl` and `tileOptions` removed from `CONFIG.map`
- `static/css/style.css` — `background-color: #a8d5e8` added to `#map`
- `routes/views.py` — `/favicon.ico` route added (HTTP 204)
- `templates/table_ft.html` — `for` attributes added to two `<label>` elements
- `static/js/table_ft.js` — `localStorage` write + `storage` listener for cross-iframe sync
- `README.md` — date updated, lastInterval sync troubleshooting entry added
- `docs/CLAUDE.md` — session record

---

### Session 13: sigmond Modules — ka9q Spot Store + Dashboard (W3USR-06)
**Date**: October 8, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Run the dashboard on a HamSCI sigmond / ka9q-radio station instead of WSPRDaemon. Keep the existing MongoDB schema and dashboard logic unchanged.
**Status**: Complete; deployed and verified on W3USR-06 (unattended overnight session)

**Activities**:
- Surveyed W3USR-06 (Debian 13 Proxmox guest): radiod + `wspr-recorder` (WSPR) + `psk-recorder` (FT8/FT4) already write every decoded spot to sigmond's shared sink `/var/lib/sigmond/sink.db` (`pending_uploads`, `target_db` `wspr`/`psk`). `hs-uploader` reads it with `delete_on_commit = false`, and `smd admin storage trim` ages rows out (about 1 h psk, 24 h wspr).
- Installed MongoDB 8.0.32 (from the bookworm repo; MongoDB ships no 8.0 server package for trixie). It binds to 127.0.0.1, has a 0.5 GB WiredTiger cache, and runs with auth on. Users: `frc` (readWrite `wspr_db`) and `mongoadmin`; credentials are in `/etc/frc-contesting/`. It is pinned to sigmond's "other" CPU set to stay off radiod's cores.
- New sigmond client `sigmond/frc-spot-store/`. It tails the sink by row id (read-only) and translates rows to the `wspr_db.spots` schema: FT8 uses `tx_call` (not the message addressee `rx_call`), `RR73` and blank grids are skipped, WSPR drift is converted from Hz/s to Hz/min, and FST4W/MSK144 are skipped. It bulk-upserts on a unique `spot_key`, keeping the strongest duplicate. The cursor advances only after MongoDB acknowledges a batch. A 30-day TTL applies on `ts`. It reports per-target trim gaps and serves a §13 control socket.
- New sigmond client `sigmond/frc-dashboard/`. It supervises gunicorn running the unchanged `web-ft:app`, feeds `RECEIVER_CALLSIGN`/`RECEIVER_GRIDSQUARE` from sigmond `STATION_REPORTER_ID`/`STATION_GRID` and `MONGODB_*` from the shared env file, probes HTTP and MongoDB, and serves a §13 control socket. Port 5000.
- Both clients implement CLIENT-CONTRACT v0.8: `deploy.toml`, templated `@.service` plus alias unit, `version`/`inventory`/`validate`/`status`/`config`/`daemon`, `env/default.env`, and `<client>-config.toml`. `smd admin diag drop-in` is fully green. Both are enabled in `/etc/sigmond/topology.toml` (backup kept); `smd status` and `smd restart` work.
- Bugs found and fixed during deployment: a partial unique index forced a collection scan on every upsert (mongod at 100% CPU; switched to a sparse index); in-batch duplicates were dropped silently; a thread-unsafe counter dict; a gunicorn 26 control socket under a read-only `$HOME`; phantom sigmond instances from config file naming.
- Independent code review (subagent) found 10 issues; fixed a malformed sink row stalling ingest, sink rebuild/inode replacement, inventory crash paths, wrong `deploy.toml` render source, a non-idempotent `setup-mongodb.sh`, a blocking dashboard probe, table-scanning sink bounds, and a hard `ReadWritePaths`.
- Verified: 10 unit tests pass; a MongoDB outage test showed the cursor held and ingest resumed with no loss; headless-Chrome screenshots of `/map`, `/table` and `/` with live ka9q data and no console errors; endpoint timing (15 min window: 0.06 s map / 0.23 s table).

**Known limitations**:
- FT8/FT4 `snr` is null: psk-recorder's `decode_ft8` emits an uncalibrated score (stored as `score`). A `jt9` trial (same day) gave real SNR but was rolled back. It needed a sandbox drop-in, grew memory about 29 MB/min, and triggered a host OOM that killed `timestd-core-recorder` (auto-restarted). Details are in `sigmond/README.md`. Drift is unavailable for FT8/FT4 from either decoder.
- The `/tbspots` CQ-zone lookup is about 1 s per 6k spots, so multi-hour FT8 windows are slow. That is existing dashboard logic and was left unchanged.
- The dashboard's own `MongoClient` has no timeout, so requests hang about 30 s while MongoDB is down.

**Files Added**: `sigmond/` (README.md, scripts/, frc-spot-store/, frc-dashboard/)
**Files Modified**: `CLAUDE.md`, `README.md` (pointer to sigmond/README.md)

---

### Session 14: Waterfall Tab — Live Contest-Band Waterfalls (W3USR-06)
**Date**: October 19, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Add a dashboard tab with a waterfall of each contest band (160/80/40/20/15/10 m) from the station's ka9q-radio receiver. Nothing committed.
**Status**: Complete; deployed and verified on W3USR-06

**Activities**:
- Evaluated embedding ka9q-web (one audio and one spectrum channel per session, so six full UIs) against ka9q-python `SpectrumStream` (spectrum-only radiod channels). Chose `SpectrumStream`, owned by the `frc-dashboard` supervisor; gunicorn has several workers, so the channels can't live in Flask.
- `sigmond/frc-dashboard/src/frc_dashboard/waterfall.py`: `WaterfallManager` keeps one spectrum channel per band, quantises rows to uint8 and keeps 300 rows of history. It starts on demand in the background and removes the channels after 60 s with no viewer. It serves `/x/frc-dashboard/waterfall` on the §13 control socket and adds a `[waterfall]` config section.
- Flask: `routes/waterfall.py` (`/waterfall` page; `/api/waterfall` relays to the supervisor's unix socket), `templates/waterfall.html`, `static/js/waterfall.js` (canvas waterfalls, auto/manual contrast, palettes, hover readout, FT8/FT4/WSPR markers), `.wf-*` styles. A Waterfall tab in `both.html`; `dashboard.js` lazy-loads it and messages frames so it pauses while hidden.
- Verified radiod returns spectrum bins in low-to-high order: the WWV 10 MHz carrier landed at the exact bin, and an `fftshift` would have mirrored every waterfall.

**radiod impact (important)**: the first version made radiod drop blocks on every channel (33,582 `filter_drops` in 2.8 min). Measured causes:
1. A non-5-smooth wideband FFT size: 20 m at 437.5 Hz bins means `129.6e6/437.5 = 296228.57`.
2. All bands polled in the same instant.
3. Too many FFTs per second.

The fixes: `plan_band()` picks a 5-smooth `samprate/rbw` from radiod's real sample rate, the band start-ups are staggered across the poll interval, and the defaults are 2 averaged FFTs per row with one row every 2 s. The A/B test on the deployed service showed 0 drops idle, 0 drops streaming and 0 idle again, with radiod CPU 93% → 94%. The test runs themselves caused about 5,300 hf-timestd sidecar gaps between 18:20 and 19:10 UTC (0 before; 1 in 19:10–19:20). hf-timestd confirmed the final settings independently: 0 gaps in 19:20–19:50, which covers the deployed A/B test and the screenshot runs with all six bands streaming. Full table in `sigmond/README.md` § Waterfall tab.

**Verification**: 12 dashboard tests (6 new waterfall tests plus planner cases) and 10 spot-store tests pass; `validate` is clean. Headless-Chrome screenshots at 1500 px and 600 px; idle release confirmed.

**Files Added**: `routes/waterfall.py`, `templates/waterfall.html`, `static/js/waterfall.js`, `sigmond/frc-dashboard/src/frc_dashboard/waterfall.py`, `sigmond/frc-dashboard/tests/test_waterfall.py`
**Files Modified**: `routes/__init__.py`, `templates/both.html`, `static/js/dashboard.js`, `static/css/style.css`, frc-dashboard `config.py`/`control.py`/`daemon.py`/`cli.py`/`pyproject.toml`/`deploy.toml`/`scripts/install.sh`/`config/*`, `sigmond/README.md`, `README.md`, `CLAUDE.md`

---

### Session 15: Click-to-Listen on the Waterfall Tab
**Date**: October 21, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Let users click a waterfall to hear that frequency in the browser. Nothing committed.
**Status**: Built and unit-tested; **not yet deployed or tested on W3USR-06** (the station was unreachable from the developer PC's network this session)

**Activities**:
- `sigmond/frc-dashboard/src/frc_dashboard/listen.py`: `ListenManager` gives each listener one radiod audio channel via ka9q-python `ensure_channel` (`usb`/`lsb`/`cwu`/`am`, 12 kHz, AGC, F32) and receives it with `RadiodStream`. Samples are converted to s16le and buffered (2 s cap). Listeners are capped at `max_listeners` (default 2). A channel is removed on Stop, on page unload or after a 15 s idle timeout; a radiod LIFETIME is refreshed every 10 s as crash-safe cleanup.
- The control socket can now stream raw bytes (an extra handler may return a generator). New endpoints: `/x/frc-dashboard/listen/{open,tune,keepalive,close,audio}`.
- Flask `routes/waterfall.py`: `POST /api/listen/{open,tune,keepalive,close}` and a streaming `GET /api/listen/audio` relay.
- `static/js/listen.js`: click-to-tune with auto mode (CW below the phone segment; LSB under 10 MHz, USB above; snaps to FT8/FT4/WSPR dials) and SSB click-to-dial offset. Playback uses a ScriptProcessor (AudioWorklet needs HTTPS), with resampling, a 0.4 s jitter buffer and auto-reconnect. A sticky listen bar offers mode, ±100 Hz/±1 kHz, volume and Stop; ←/→ and Esc work from the keyboard. A passband overlay is drawn on the waterfall.
- Seven new unit tests (`tests/test_listen.py`); all 19 dashboard tests pass locally. JS syntax was checked with node.

**To do on the station**: deploy; verify `ensure_channel`/preset names against the installed ka9q-python and radiod presets; measure radiod `filter_drops` with listeners open (expected negligible; these are ordinary audio channels); test audio end to end in a browser. (Done in Session 16.)

---

### Session 16: Click-to-Listen Deployed to W3USR-06 and Fixed
**Date**: November 15, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Commit click-to-listen to `waterfall-displays`, deploy it to W3USR-06 over SSH, and test it against the live radiod.
**Status**: Deployed and verified end to end through the dashboard HTTP API on W3USR-06; not yet listened to in a browser.

**Activities**:
- Committed Session 15 to `waterfall-displays` and rewrote the install steps in `sigmond/README.md` (prerequisites, clone that branch, Updating section).
- W3USR-06's `/opt/git/sigmond/frc-contesting` is a file copy, not a git checkout. It matched `f35f818` apart from CRLF line endings. The changed files were copied over (backup: `/opt/git/sigmond/frc-pre-listen-backup-202611160353.tar`), and `frc-dashboard@default` was restarted.
- ka9q-python 3.25.2 on the station has every API listen.py uses, and radiod has the `usb`/`lsb`/`cwu`/`am` presets (all mono, 12 kHz). Listener channels get their own `client_id` multicast group, which is part of the SSRC, so they can never collide with the decoders' channels.
- The first live test found three bugs. Each was confirmed with a direct ka9q-python probe and a raw RTP capture:
  1. **Full-scale noise.** `ensure_channel` sometimes returns `encoding=2` (S16) because radiod applies OUTPUT_ENCODING after creation, but the packets are F32 (960-byte payloads). `RadiodStream` decodes by that field, so it read float32 as int16: twice the samples, uniform noise, RMS 0.577. Fix: poll radiod until it reports the granted encoding and set `ch.encoding` from that.
  2. **Near silence (about -120 dBFS).** `create_channel` always sends `GAIN` after `AGC_ENABLE`, and radiod turns AGC off on any gain command. Fix: `set_gain(80 dB)` and then `set_agc(True)` after creation.
  3. **Retune kills audio, and the listener never expires.** After a `set_preset`, radiod stops delivering that channel. `set_frequency` works, even across bands. The audio reader also refreshed `last_seen` while it waited, so a dead stream kept its listener and radiod channel forever. Fix: a mode change swaps in a new channel (same sid and reader), and waiting no longer counts as activity.
- End to end through `/api/listen/*`: 12k samples/s, audio within 0.12 s, -30 to -38 dBFS with no clipping on USB 14.074, after a frequency retune to 7.074, after a mode change to AM 10 MHz (WWV) and after one to CW 7.030. The third listener is refused (503), and an abandoned listener closes after 15 s. The logs are clean.
- 22 dashboard tests (3 new) pass locally and on the station.

**Still open**: listen in a real browser (Chrome/Firefox over plain HTTP); measure radiod `filter_drops` with 2 listeners open. Two listeners on the exact same frequency and mode share one SSRC, so the first to press Stop removes the other's channel.

---

### Session 17: Project Board Backlog #59–#74 (overnight, branch `dashboard-backlog`)
**Date**: November 15–16, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD) (worked unattended overnight)
**Scope**: The open issues on the HamSCI project board assigned to KD3ALD (#59–#74). #75 is out of scope per its title, and #50/#53 were excluded by the developer. All work is on the new branch `dashboard-backlog` off `waterfall-displays`. Nothing was committed to `waterfall-displays`.
**Status**: Implemented and verified on a dev instance on W3USR-06. Production is unchanged.

**How it was tested without touching production** (code freeze on W3USR-06 is Nov 18):
- The branch ran as a transient unit `frc-dev.service` (gunicorn on `127.0.0.1:5001`, user `frc`, the same "other" CPU set as the dashboard, Nice 10). It read the same MongoDB and relayed to the production supervisor's socket (waterfall data only). Copy at `/var/tmp/frc-dev`.
- Headless Chrome over an SSH tunnel, driven over the DevTools protocol. Scripted checks covered each feature; all passed with no JS errors. A final regression run passed too.
- The supervisor changes (60-min history, `span=`, noise history) are unit-tested only and **not deployed**.

**Per issue** (one commit each; #59/#60 and #61/#62 share commits; #63/#64/#65 share one):
- **#66** `CONFIG.bands` is the single band table: edges, frequency/wavelength labels, colours, contest/HF flags, dials, and later the segments. Everything lists bands highest-first. A "Band labels" setting offers both / MHz / m. The 2200 m edges were fixed, and 12 m got its own colour.
- **#68** Spots are canvas symbols (`spot_symbols.js`). A refresh builds the new layer before removing the old one. There is one RX marker and one lazy popup. Geo lookups use a bbox prefilter plus a location cache: on 18,163 real spots, **82.4 s → 0.38 s** first load and 18 ms per refresh, with identical results.
- **#67** `CONFIG.modes`: shape = mode (WSPR circle, FT8 square, FT4 triangle; CW/RTTY reserved). Mode pills are generated from it, and unknown modes get a pill automatically.
- **#59/#60** Band chips allow any combination, with All/Contest/Clear presets. The legend lists only the selected bands. The URL form is `band=40m,20m`. Table/States/Bands columns follow the Map's selection.
- **#61/#62** Auto reload defaults to 5 min and refreshes data, not the page. Every setting is saved. `viewstate.js` gives URL → session → default precedence. The shell keeps `view=` plus all settings in the address bar and forwards them into the iframes. Back/Forward move between tabs, and there is a Copy link button.
- **#72** `solar.js`: subsolar point (NOAA), night and civil/nautical/astronomical twilight as caps around the antisolar point, plus the gray line. Checked against equinox/solstice and W3USR's sunset.
- **#63/#64/#65** Waterfall:
  - Rows are drawn at their own timestamps, with a UTC axis and a 5–60 min span.
  - Rows measured at a steady 2.00 s. The issue comment's "785 s" came from earlier sessions' rows, which the supervisor keeps across channel restarts.
  - In auto mode the Floor box reads "auto", and each band shows its floor and a colour scale.
  - A per-viewer Bands panel offers reorder, hide, and Full/CW/SSB/RTTY zoom (AA3B's segments). Tier 2 (radiod segment channels) is deferred, as the issue says.
- **#69** New **States** tab: US states/Canadian provinces × band, grouped by call area, with missing ones listed and a "try <band>" hint. DC counts with MD. Full ARRL/RAC sections are not done.
- **#71** `aeqd.js`: a station-centred azimuthal equidistant Leaflet CRS, now the default (Mercator is an option). Round-trip error is 5e-12°; bearings and distances match the great-circle values. It includes a graticule, seam cutting near the antipode, AE night caps, and SP/LP in popups.
- **#70** New **Bands** tab: one card per band with Open/Marginal/Closed status (relative to the band's own last hour), a sparkline, busiest heading and trend, a direction map (compressed or true distance, rim bars) and a mini waterfall from the existing channels.
- **#73** `services/spacewx.py`: a server-side SWPC fetcher sharing one cached file across gunicorn workers under a file lock. `/api/spacewx` and `/api/aurora` feed a strip on every tab plus an aurora overlay. `SPACEWX_ENABLED=0` turns it off. Without internet the values show as stale. REQUIREMENTS v1.1 adds FR-SWX-01..07. SWPC's old `products/solar-wind/*` names now 404, so `json/rtsw/` and the summaries are used instead.
- **#74** `services/psws.py` + `/api/psws`:
  - hf-timestd WWV/WWVH Doppler and SNR: a read-only, indexed read of `L1_metrology_measurements` in its 108 GB SQLite store, taking about 0.1 s.
  - Per-band count and farthest spot per 15 min.
  - A supervisor noise-floor history.
  - The magnetometer (mag-recorder) is inactive on W3USR-06, so that part is hidden.

**Station observations (not changed)**: psk-recorder's FT8 decodes faded from about 21:40 UTC on Nov 15 and stopped around 23:20 UTC. It had been running since Oct 12 and logs `ANCHOR PAIR AUDIT` disagreements of about −16,996 s. WSPR is unaffected.

**Open decisions for the developer**: deploy before the Nov 18 freeze or after the contest? Whether to build on hf-timestd's internal SQLite schema or agree on an interface with its maintainers. MUF data source and terms (KC2G/GIRO) for FR-SWX-07. Whether AE should stay the default map.

**Later the same day**: `dashboard-backlog` was deployed to W3USR-06 production (backup `/opt/git/sigmond/frc-pre-backlog-backup-202611161421.tar`). The board was updated: 11 issues → Done; #65/#67/#69/#73/#74 → In progress, each with a status comment.

---

### Session 18: Live CW and RTTY Decoding in the Listen Bar (branch `cw-rtty-decoder`)
**Date**: November 16, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: The first step of a KiwiSDR-style receiver: decode CW and RTTY live from the click-to-listen audio, in the browser. There is no station or supervisor change. Not deployed.

**Activities**:
- `static/js/decoders.js` (pure DSP; runs in the browser and in Node):
  - **CwDecoder** finds the strongest tone, then takes a *coherent* I/Q average over about ⅓ of a dot and its magnitude. Averaging magnitudes left a ~500 Hz noise bandwidth, and fixing that gained ~10 dB.
  - The CW squelch and threshold come from 4-s percentiles of the envelope (noise = 30th percentile, signal = 95th; decode only above 12 dB). This fixed real-air noise being decoded as 60 WPM "E/I" between transmissions.
  - CW speed is learned adaptively (fast for the first 12 elements), and it decodes letters, figures, punctuation and prosigns.
  - **RttyDecoder** handles 45.45/50/75 Bd and 170/425/850 Hz shift. It finds the mark/space pair and detects start edges at the zero crossing, accepting the edge when either of the last two quarter-bit readings was clearly mark (a straddling reading near 0 used to lose edges and cascade). Bits are read over each bit's middle 60 %, and frames are checked against the start and stop bits. It decodes ITA2 Baudot with US figures, LTRS/FIGS and unshift-on-space.
- `static/js/decode_ui.js` adds a decode area to the listen bar:
  - Auto picks CW in CW mode, RTTY when the *signal* (1.5 kHz from the SSB dial) is in a band's RTTY segment, and nothing on phone.
  - CW/RTTY/Off can be forced, and RTTY has baud, shift and Reverse settings.
  - The status line shows tone/WPM/level, or mark/space and the error count. Text scrolls, retunes add a marker line, and Copy and Clear are provided.
  - `listen.js` feeds every audio chunk to it, and its own Auto listen mode now picks LSB in RTTY segments.
- **Tests**: `tests/decoders.test.js` + `tests/decoder_signals.js` (Node, synthetic):
  - CW at 18/25/35 WPM, down to 3 dB SNR in 2.5 kHz.
  - RTTY in LSB and USB polarity, down to 6 dB, with zero framing errors at 12–20 dB.
  - Reverse-polarity behaviour and noise-only quietness.
- **Real off-air check**: W3USR-06 listen audio was recorded and decoded offline. A 24 WPM 20 m CW exchange decoded as "G M H 5N 55N SC", matching a hand decode of the keying. No RTTY was on the air on that weekday afternoon, so real-air RTTY is still unverified.
- **Browser**: on a dev copy on the station, the page decodes synthetic CW exactly, Auto chooses correctly, and live station audio reaches the decoder. There were no JS errors.

**Next** (see the KiwiSDR-style tab discussion): a full-span waterfall tab, FT8/FT4/WSPR live decode text (from the recorders or ft8_lib on the tuned audio), and possibly server-side CW/RTTY so their decodes become spots (#67).

---

### Session 19: Live FT8 and FT4 Decoding in the Listen Bar (branch `browser-ft8-ft4-decoding`)
**Date**: November 16, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Decode FT8 and FT4 in the browser from the click-to-listen audio, alongside CW/RTTY (Session 18). There is no station or supervisor change; Flask gains `/api/time`. Not deployed.

**Activities**:
- `static/js/ft8.js` ports the decoder in ft8_lib (Kārlis Goba, MIT; notice kept in the file), the library the station's `decode_ft8` is built from:
  - the monitor (Hann STFT, 2x time and frequency oversampling, 0.5 dB uint8 cells);
  - Costas sync search and Gray-mapped soft bits;
  - LDPC(174,91) belief propagation, CRC-14 and the 77-bit unpacking (standard, free text, telemetry, nonstandard calls).
- The LDPC and CRC tables were converted by script from `constants.c`, not retyped. The FFT is a small mixed-radix one, because the frames are 3840 (FT8) and 1152 (FT4) points.
- Additions over ft8_lib:
  - SNR in 2500 Hz: the tone power over the noise floor, where the floor is the 10th percentile of cells within ±250 Hz. That follows the passband and still works on a crowded band. A per-column time percentile failed for strong signals, because the quiet ends of a slot are only ~11 % of it.
  - DT relative to the nominal 0.5 s.
  - The WSJT-X call hashes, so `<...>` shows a call once it has been heard.
  - An encoder, used by the tests.
  - `FtxReceiver`, which slices streamed audio into UTC slots. Arrival times map to the sample clock (the fastest chunk over 8 s sets it). It builds the waterfall per symbol and decodes at slot end.
- **Clock.** This PC's clock turned out to be 2.3 s slow (Windows Time not running). That put every DT near −1.8 s and hid all FT4 signals, since ft8_lib only searches FT4 DT −1.1…+0.56 s. Fixes:
  - `GET /api/time` lets the browser time slots against the server (best of 5 round trips, synced at page load). A receiver restarts if a sync lands mid-slot.
  - The remaining audio delay is learnt from the median DT of a slot with enough decodes and is carried across retunes.
  - The live FT4 search is widened to DT +1.7 s; the 7.5 s slot has room.
- `decode_ui.js`:
  - Auto picks FT8/FT4 on a band's dial (USB), and both can be forced.
  - Decodes print WSJT-X style (UTC, dB, DT, audio Hz, message): CQs green, the station's own call orange.
  - The status line shows the slot countdown, the last slot's count, and any timing or clock correction.
  - The decode box now appends nodes instead of rewriting its text.
- **Verification**:
  - Real 20 m audio was recorded through `/api/listen` on W3USR-06 and sliced into UTC slots. The station's `decode_ft8` and the port give identical messages: **169/169 FT8 over 8 slots, 47/47 FT4 over 9 slots**.
  - Fed through `FtxReceiver` with the recorded arrival times (plus 300–400 ms of extra jitter), it gives the same decodes, ±1–2 marginal ones per slot.
  - Synthetic GFSK: FT8 decodes to −18 dB (4/6) and FT4 to −14 dB. SNR is within ±2 dB, and DT within one search step.
  - Headless Chrome on a dev copy (frc-dev on 127.0.0.1:5001, as before): about 20 FT8 decodes per slot and 4–7 FT4 per slot live, DT about +0.1, no JS errors.
  - Cost: about 2.7 ms per FT8 symbol while listening, plus 50–80 ms at slot end.
- **Tests**: `tests/ft8.test.js`:
  - pack/unpack;
  - multi-signal synthetic slots (frequency, DT and SNR checked);
  - noise-only;
  - the live slicer with jitter, a clock 1.4 s off and FT4 0.7 s late;
  - two real slots in `tests/data/` checked against `decode_ft8`'s output.

**Not done**: WSPR (needs a Fano decoder and 2-minute slots), contest message types ft8_lib skips (ARRL Field Day 0.3/0.4, RTTY Roundup i3=3, EU VHF, WWROF i3=5, DXpedition 0.1; these print nothing), and A-priori/multi-pass subtraction (WSJT-X decodes about 3 dB deeper).

---

### Session 20: Issue #76, Frequency Strips Wider Than the Waterfall (branch `fix-76-waterfall-alignment`)
**Date**: November 16, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: The fix for #76, which was filed after FT8/FT4 decoding (Session 19) went to production. Branch off `browser-ft8-ft4-decoding`.

**Activities**:
- **Bands tab.** The CW/DIGI/PHONE strip and the frequency axis spanned the whole card, but the mini-waterfall canvas was 38 px narrower to leave room for its time ticks. Segments, DIGI ticks and the upper-frequency label drifted right, by more the further right they were.
- **Waterfall tab.** The same fault, as the issue suspected: the FT8/FT4/WSPR dial markers and the axis were 58 px wider than the canvas (UTC time axis). The 20 m FT8 marker was 12 px right of 14.074 MHz. Click-to-tune, hover and the passband overlay use the canvas's own box and were never affected.
- **Fix.** `.bv-wf` and `.wf-body` are now two-column grids. Everything on a frequency scale (strip or markers, canvas, axis, the Bands "no data" message) is in column 1, and the time ticks are in column 2, so the widths match by construction.
- **Verified** in headless Chrome on a dev copy (frc-dev, 127.0.0.1:5001) at 1500 px and 820 px, all six bands on both tabs:
  - the strip, marker and axis edges equal the canvas edges;
  - the upper label ends at the canvas edge;
  - the FT8 marker is within 0.1 px of its frequency (production before the fix: 12.2 px).

---

### Session 21: States Tab Reworked for ARRL Sweepstakes Sections
**Date**: November 18, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Make the States tab follow the ARRL November Sweepstakes rules (v2.2), ahead of SS Phone (Nov 21–23). Not deployed (W3USR-06 freeze from Nov 18).

**Activities**:
- The rows are now the **85 ARRL/RAC sections** (the SS multipliers), not states and provinces. They are grouped by call area, with AK/PAC/PR/VI in a KL7·KH6·KP2·KP4 group and Ontario split into GH/ONE/ONN/ONS. The count of 85 was confirmed against the 2024 SS information package. NYC and Long Island are one section, NLI.
- `tools/build_arrl_sections.py` builds `static/vendor/sections/arrl_rac_sections.json` (470 kB):
  - US split states use ARRL's county lists (arrl.org/section-boundaries, fetched today) over Census `cb_2023` counties. The script fails if any county is unassigned or any listed county is not found.
  - MD and DC are MDC; HI and the Pacific possessions are PAC.
  - Ontario uses RAC's census-division split (2012, with Hamilton and Niagara moved to GTA in 2020 and GTA renamed GH in 2023). Muskoka and Kawartha Lakes are not named by RAC and are assigned to ONS.
  - YT, NT and NU are TER.
  - Spot-checked against 39 cities.
- Rule-driven behaviour:
  - Only the six SS bands are shown (rule 2.3); the Map's selection can narrow them.
  - DX spots are tallied but not counted (rule 2.1).
  - A **Stations** column gives the distinct calls heard per section (rule 2.2: each station once, regardless of band).
  - A line gives the next or current SS weekend (CW: first full weekend; Phone: third; 2100Z Sat–0259Z Mon).
- A grid centre that falls just offshore gets the nearest section within about 50 km, by a vote over probe points.
- Verified on a local mock server with headless Chrome, with the expected sections, band exclusion, DX and offshore cases. Lookup costs about 0.09 ms per distinct location.

**Open**: confirm the Muskoka and Kawartha Lakes assignment with RAC. Section accuracy is limited by grid-square precision near section lines.

---

### Session 22: Acknowledgments, Credits and Logos (Issue #77)
**Date**: November 18, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: Put the FRC, W3USR and HamSCI logos, the credits and the funding line on the dashboard and in the docs, as asked in #77.

**Activities**:
- The brand reads "Frankford Radio Club – HamSCI Contesting Dashboard", the name FRC asked for (an earlier "HamSCI · FRC PSWS Dashboard" was deployed to W3USR-06 the same day).
- A compact footer on every tab repeats the three logos, the credits, the funding and the AI note. The header now wraps onto two rows below 1280 px so the longer name never pushes the settings off-screen.
- `static/img/logos/` comes from W2NAF's handoff branch `acknowledgment-logos` (`bcf51ca`). The FRC logo (`frc-logo.png`) is the keystone badge from the logo FRC supplied, with a transparent background.
- The header in `both.html` shows the FRC, W3USR and HamSCI logos side by side, each linked to its organization. An **About** button opens a panel with the credits, funding and AI note. Both are in the shell, so they appear on every tab.
- Headless Chrome on a local mock checked the header at 1500, 1024, 820 and 600 px and checked the About panel. No external requests are added.
- `README.md` has logos, credits and the full funding list (NASA 80NSSC25K7026 and AGS-2432821 added). `OPERATOR_GUIDE.md` has a Credits and Funding section. The funding list in this file now includes NASA.

ARDC is listed as a funder on the dashboard and in the docs too, at the developer's direction (#77 itself lists only FRC, NASA and NSF).

---

### Session 23: Full HF Tab, 0–30 MHz Waterfall
**Date**: December 8, 2026
**Model**: Claude Opus 5.5 (claude-opus-5-5)
**Contributor**: Owen Ruzanski (KD3ALD)
**Scope**: A new dashboard tab with one waterfall of the whole receiver range, 0–30 MHz. Not committed or deployed.

**Activities**:
- **Supervisor.** `WaterfallManager` takes a config section and band edges, so a second instance owns one `[fullspan]` channel (0–30 MHz, `bins = 4000`) with its own start/idle-release, at `/x/frc-dashboard/fullspan`. `plan_band` gives 4000 × 7.5 kHz: a 17,280-point, 5-smooth FFT, about 1/19 of one contest-band FFT. ka9q-radio's `spectrum.c` was read to confirm that a real front end skips bins below DC (so a span from 0 Hz is safe) and that 4000 float bins (16 kB) fit radiod's and ka9q-python's 64 kB status packets. Config template, `help.toml` and `validate` were updated, with 3 new unit tests (28 pass).
- **Flask.** The `/spectrum` page and the `/api/spectrum` relay; `_spectrum_relay` is shared with `/api/waterfall`.
- **Page** (`templates/spectrum.html`, `static/js/spectrum.js`):
  - a spectrum trace and waterfall, with each screen column showing the strongest bin it covers;
  - a strip of ham bands, shortwave broadcast bands and WWV/CHU, with labels placed by available room;
  - scroll zoom, drag pan, band presets, and a "… in detail ›" link to the Waterfall tab;
  - hover readout naming the band or service;
  - settings and zoom in the URL (`hf*` params).
  A **Full HF** tab in `both.html` loads lazily and idles while hidden.
- **Listen bar.** Moved into `templates/partials/listen_bar.html`, shared with the Waterfall tab. `listen.js` now labels the band from `CONFIG.bands` (not the page's channels), and Auto picks AM outside the ham bands, snapped to 5 kHz.
- **Verified** with headless Chrome (Playwright) on a local mock server: the real blueprints with a synthetic 0–30 MHz source. 37/37 checks passed at 1500 and 600 px:
  - strip, trace, waterfall and axis edges equal;
  - the 10 MHz carrier at its exact pixel;
  - strip/wheel/drag zoom, with no listen on drag;
  - WWV click → AM 10.0000 MHz, and 40 m click → CW;
  - hidden-tab idle and resume;
  - shared-link restore.
  No page errors.

**Not done**: deployment, and measuring radiod `filter_drops`/CPU with the tab open (see sigmond/README.md § Full HF tab). The 7.5 kHz resolution is fixed: zoom only crops. A KiwiSDR-style server-side zoom channel would be the next step if finer detail is wanted.

**Deployed to W3USR-06 on December 10, 2026.** The station runs a file copy that mixes the watchdog base, an older CW skimmer build (`cwskim.py`), the States work and #77. So the Full HF changes were three-way merged into the station's own copies of the 8 shared files. Two conflicts were adjacent additions, kept both. Five other files matched the base and were replaced, and three files are new. All were kept in CRLF like the station copy. Before installing, a staged copy on the station passed 40/40 supervisor tests (the Full HF and skimmer suites) and rendered every page. The backup is `/opt/git/sigmond/frc-pre-fullhf-backup-202612102109.tar`. After `frc-dashboard@default` restarted, the supervisor logged `fullspan started: hf 4000x7500.0Hz (samprate 129600000.0)`. radiod `filter_drops` were 0/2 min before the deploy and 0/2 min with Full HF polled, out of 53 channels including the six band channels. radiod CPU difference was within noise. The WWV carriers showed in their exact bins.

**Also on December 8, after the first commit**: the branches were split per feature (`full-hf-spectrum`, `sweepstakes-sections`, `acknowledgments-77`), merged into `dashboard-integration` and pushed. The top-level README was brought up to date on `dashboard-integration`. It now has the FRC name and logos, a tab-by-tab feature table, both ingest paths (sigmond and WSPRDaemon) in the architecture and data flow, Waterfall and click-to-listen sections, and the current spot schema. Stale troubleshooting (ExtraMarkers, a CDN suggestion that broke offline-first) was replaced. All internal links were checked.

### Session 24: Lean Version for PSWS Stations (branch `psws-lean`)
**Date**: December 24–26, 2026
**Models**: Claude Opus 5.5 (claude-opus-5-5) and Claude Sonnet 5.5 (claude-sonnet-5-5) for the code; Claude Opus 5.6 (claude-opus-5-6) for the guide updates
**Contributor**: Michael Hauan (AC0G)
**Commits**: `4260277`..`ea632a7`, on top of `dashboard-integration` at `4eca74a`
**Scope**: The same pages at a cost every PSWS station can carry, after a side-by-side trial against the original on W2NAF.

**Activities**:
- **SQLite replaces MongoDB.** `frc-spot-store` alone writes `/var/lib/frc/spots.db`: nine fields per spot, about 75 bytes, one unique key, 7-day retention. `storedb/storedb.py` writes the same table.
- **Less work per request.** `/spots` and `/tbspots` send compact rows; the PSWS bins are counted in SQL; the browser asks only for spots newer than the last it holds; hidden pages stop polling; time windows are bounded to 1–1440 minutes.
- **nginx serves the dashboard at `/frc/`.** One gunicorn worker listens on a unix socket; nginx serves the static files.
- **Installers.** The shell scripts carry the executable bit. They did not before, so `install.sh` stopped at `ensure-user.sh`.

**Verified**: 24 comparison runs of original and SQLite prototype on W2NAF: 22 the same, 2 different because one store had taken in the newest minute before the other. Test suites: 237 pytest, 40 node. Running on AC0G-ND and W2NAF since December 24, 2026.

**Not done**: spots stored in MongoDB do not move across; `docs/REQUIREMENTS.md` still describes the MongoDB design.

## Version History

| Version | Date | Changes | Model Used |
|---------|------|---------|------------|
| 1.0 | January 22, 2026 | Initial creation of CLAUDE.md | Claude Sonnet 4.5 (claude-sonnet-4-5-20250929) |
| 1.1 | February 2, 2026 | Added Session 4: project planning and issue board setup | Claude Opus 4.5 (claude-opus-4-5-20251101) |
| 1.2 | February 9, 2026 | Added Session 5: Milestone 1 issues created, workload balanced, FRC milestone added | Claude Opus 4.6 (claude-opus-4-6) |
| 1.3 | February 13, 2026 | Added Session 6: Leaflet vendored + offline basemap (Issue #37) | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 1.4 | February 21, 2026 | Added Session 7: receiver config extracted to .env (Issue #38) | Claude Opus 4.6 (claude-opus-4-6) |
| 1.5 | February 21, 2026 | Added Session 8: connection status indicator (Issue #36, FR-UI-03) | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 1.6 | February 21, 2026 | Added Session 9: DB health check, 3-state indicator, smarter timestamp | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 1.7 | February 27, 2026 | Added Session 10: Milestone 1 audit, #36/#38/#40/#41 fixes, polyline removal, lastInterval sync, doc updates | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 1.8 | March 1, 2026 | Added Session 11: 404 error diagnosis — OSM tile layer conflict with offline basemap | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 1.9 | March 1, 2026 | Added Session 12: Issue #37 complete — offline basemap, favicon, shadow fix, label a11y, lastInterval cross-iframe sync | Claude Sonnet 4.6 (claude-sonnet-4-6) |
| 2.0 | October 8, 2026 | Added Session 13: sigmond modules (frc-spot-store, frc-dashboard) for ka9q-radio stations | Claude Opus 5.5 (claude-opus-5-5) |
| 2.1 | October 19, 2026 | Added Session 14: Waterfall tab (radiod spectrum channels) and radiod cost findings | Claude Opus 5.5 (claude-opus-5-5) |
| 2.2 | October 21, 2026 | Added Session 15: click-to-listen audio (built; station deployment pending) | Claude Opus 5.5 (claude-opus-5-5) |
| 2.3 | November 15, 2026 | Added Session 16: click-to-listen deployed to W3USR-06; encoding, AGC and retune fixes | Claude Opus 5.5 (claude-opus-5-5) |
| 2.4 | November 16, 2026 | Added Session 17: issues #59–#74 on branch dashboard-backlog | Claude Opus 5.5 (claude-opus-5-5) |
| 2.5 | November 16, 2026 | Added Session 18: live CW/RTTY decoding (branch cw-rtty-decoder) | Claude Opus 5.5 (claude-opus-5-5) |
| 2.6 | November 16, 2026 | Added Session 19: live FT8/FT4 decoding (branch browser-ft8-ft4-decoding) | Claude Opus 5.5 (claude-opus-5-5) |
| 2.7 | November 16, 2026 | Added Session 20: issue #76 waterfall alignment fix | Claude Opus 5.5 (claude-opus-5-5) |
| 2.8 | November 18, 2026 | Added Session 21: States tab → ARRL/RAC Sweepstakes sections | Claude Opus 5.5 (claude-opus-5-5) |
| 2.9 | November 18, 2026 | Added Session 22: #77 logos, credits and funding | Claude Opus 5.5 (claude-opus-5-5) |
| 3.0 | December 8, 2026 | Added Session 23: Full HF (0–30 MHz) tab | Claude Opus 5.5 (claude-opus-5-5) |
| 3.1 | December 26, 2026 | Added Session 24: lean version for PSWS stations | Claude Opus 5.6 (claude-opus-5-6) |
| 3.2 | December 26, 2026 | Added Session 25: one sigmond component | Claude Opus 5.6 (claude-opus-5-6) |

### Session 25: One sigmond Component (branch `sigmond-component`)
**Date**: December 26, 2026
**Model**: Claude Opus 5.6 (claude-opus-5-6)
**Contributor**: Michael Hauan (AC0G)
**Scope**: Lets sigmond install, pin and update this repository as one component.

**Activities**:
- Root `deploy.toml` and `scripts/install.sh` cover both services; `frc-contesting` joins their contract answers.
- The installer removes the old hand-made links into `/opt/git/sigmond/`; `cpu-affinity.sh` leaves a drop-in sigmond wrote alone.
- Tests in `sigmond/tests/`; install steps in `sigmond/README.md` rewritten.

---

## License and Attribution

This documentation file is part of the HamSCI Contesting and DXing Dashboard project. The project is licensed under the GNU General Public License v3.0. All AI assistance provided by Claude (Anthropic) should be acknowledged in project documentation and publications as appropriate.

**Recommended Citation Format**:
```
This project was developed with assistance from Claude (Anthropic) AI assistant.
See CLAUDE.md for detailed contribution history.
```

---

## Additional Resources

### HamSCI and PSWS
- HamSCI Community: https://hamsci.org/
- PSWS Database: http://psws.hamsci.org
- WSPRDaemon: http://wsprdaemon.org/

### Amateur Radio Resources
- CQ Zones Map: http://www.cqmaps.com/zones.htm
- ITU Zones Map: http://www.dxmaps.com/ituzone.html
- WSPR Activity: https://wsprnet.org/
- PSK Reporter: https://pskreporter.info/
- Reverse Beacon Network: http://reversebeacon.net/

### Technical Documentation
- Leaflet Documentation: https://leafletjs.com/reference.html
- Turf.js Documentation: https://turfjs.org/
- Flask Documentation: https://flask.palletsprojects.com/
- MongoDB Documentation: https://www.mongodb.com/docs/

---

*This file should be updated after each significant Claude session to maintain an accurate record of AI contributions to the project.*
