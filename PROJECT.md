# Personal Health Agent — Project Document

> Last updated: 2026-02-26

---

## What This Is

A personal health intelligence agent built in Python. Connects to Strava via OAuth2, ingests activity data, computes training load metrics (TSS, CTL, ATL, TSB, Monotony, Strain, Ramp Rate), and delivers a formatted weekly HTML email report every Sunday at 6pm via launchd + Gmail SMTP.

Context from personal health notes (goals, race calendar, injury history) is loaded as a markdown file and woven into the narrative summary.

---

## Stack

- **Python 3.9** (system), no virtual env
- **Strava API v3** — OAuth2, token auto-refresh
- **SQLite** — local activity store (`config/health.db`)
- **Gmail SMTP** — HTML email via `smtplib` + App Password
- **macOS launchd** — Sunday 6pm scheduler
- **No external frameworks** — pure stdlib + `requests` + `python-dotenv`

---

## Project Structure

```
personal-health-agent/
├── CLAUDE.md                          # Claude Code operational guide
├── PROJECT.md                         # This file
├── .gitignore
├── config/
│   ├── .env                           # API keys (gitignored)
│   ├── health.db                      # SQLite activity store (gitignored)
│   └── token_cache.json               # Strava token cache (gitignored)
├── scripts/
│   ├── authorize_strava.py            # One-time OAuth2 authorization (localhost:8888 callback)
│   ├── sync_activities.py             # Full historical sync with TSS calculation
│   └── weekly_report.py              # Main report script (runs via launchd)
├── src/
│   ├── strava/
│   │   ├── auth.py                    # Token refresh + cache
│   │   └── client.py                  # API client (athlete, activities, stats)
│   ├── storage/
│   │   └── db.py                      # SQLite init, upsert, queries
│   ├── analysis/
│   │   ├── tss.py                     # TSS calculation (power, hrTSS, rTSS)
│   │   ├── fitness.py                 # CTL/ATL/TSB curve computation
│   │   ├── anomaly.py                 # Anomaly detection (spikes, drops, overreaching)
│   │   └── load_metrics.py            # Ramp rate, monotony, strain, TSB zones
│   ├── agent/
│   │   ├── summary.py                 # Claude API summary (stub — no API key yet)
│   │   └── email_template.py          # HTML email renderer (inline CSS, dark theme)
│   └── claude_projects/
│       └── data/
│           └── your_context.md          # Personal health context (gitignored, user-supplied)
├── reports/
│   └── weekly_YYYY-MM-DD.html         # Generated reports
└── tasks/
    ├── todo.md
    └── lessons.md
```

---

## Setup

### 1. Strava App

Register at [strava.com/settings/api](https://www.strava.com/settings/api).
Set Authorization Callback Domain to `localhost`.

### 2. Config

Create `config/.env`:
```
STRAVA_CLIENT_ID=your_client_id
STRAVA_CLIENT_SECRET=your_client_secret
STRAVA_REFRESH_TOKEN=your_refresh_token
GMAIL_APP_PASSWORD=your_16_char_app_password
```

### 3. Authorize Strava (one-time)

```bash
python3 scripts/authorize_strava.py
```

Opens browser, catches OAuth callback on `localhost:8888`, saves tokens to `config/`.
Requires scope: `read,activity:read_all`.

### 4. Initial Sync

```bash
python3 scripts/sync_activities.py
```

Fetches all historical activities (paginates up to 1800+ activities), calculates TSS for each, stores in SQLite.

### 5. Run Report Manually

```bash
python3 scripts/weekly_report.py
```

### 6. Schedule Weekly (macOS launchd)

```bash
launchctl load ~/Library/LaunchAgents/com.yourname.healthagent.weekly.plist
```

Fires every Sunday at 18:00. Plist at:
`~/Library/LaunchAgents/com.yourname.healthagent.weekly.plist`

---

## TSS Calculation Methods

Priority order per activity:

| Method | Trigger | Formula |
|--------|---------|---------|
| **Power TSS** | `device_watts=True` (Garmin running power) | `(sec × NP × IF) / (FTP_watts × 3600) × 100` |
| **hrTSS** | Heart rate present, no power | Banister TRIMP normalized to LTHR |
| **rTSS** | Distance + time only | `(sec × NGP × IF) / (FTP_pace × 3600) × 100` with grade adjustment |

Thresholds stored in `src/analysis/tss.py`:
```python
FTP_WATTS = 365        # running power FTP
LTHR      = 176        # lactate threshold HR
REST_HR   = 50         # resting HR
FTP_PACE_MS = 3.271    # threshold pace m/s (8:12/mi)
```

---

## Fitness Metrics

### CTL / ATL / TSB (TrainingPeaks standard)

```
CTL_today = CTL_yesterday + (TSS_today - CTL_yesterday) / 42
ATL_today = ATL_yesterday + (TSS_today - ATL_yesterday) / 7
TSB = CTL - ATL
```

| TSB Range | Zone | Meaning |
|-----------|------|---------|
| > +15 | Peak | Race-ready. Fitness may decline if extended. |
| 0 to +15 | Fresh | Recovered. Good for hard training. |
| -10 to 0 | Neutral | Balanced. Sustainable indefinitely. |
| -10 to -30 | Productive | Optimal training stimulus. Where fitness is built. |
| < -30 | Overreaching | Deep fatigue. Rest required. |

### Ramp Rate

CTL change per 7 days. Safe ceiling: **5–7 pts/week**.

### Training Monotony (Foster 1998)

```
Monotony = mean(daily_TSS) / stdev(daily_TSS)
Strain   = weekly_TSS × Monotony
```

Target monotony: **< 1.5**. Above 2.0 = overtraining risk.

### Trail TSS Correction

Pace/power TSS undercounts trail stress due to:
- Technical surface neuromuscular cost
- Downhill eccentric muscle damage
- GPS distance undercount on singletrack (3–8%)

Rule of thumb: Add 10–20% for high-vert technical trail runs.

---

## Weekly Report Email

Sent every Sunday at 6pm to configured Gmail address.

**Sections:**
1. Header with race countdown badge (configurable via RACE_DATE env var)
2. Fitness cards — CTL / ATL / TSB with 7-day change
3. Narrative — auto-generated prose summary
4. Weekly load table — TSS / miles / hours / sessions (last 6 weeks)
5. Load metrics — ramp rate, monotony, strain, session TSS targets
6. Activity log — last 14 days, color-coded by sport
7. Upcoming schedule
8. Anomaly flags
9. Health note

**Tech:** `smtplib` SMTP_SSL → Gmail. HTML with inline CSS only (email client compatible). Dark athletic theme.

---

## Anomaly Detection

| Flag | Trigger | Severity |
|------|---------|----------|
| Overreaching | TSB < -30 with CTL > 20 | High |
| Acute spike | ATL > 1.5× CTL | Medium |
| Weekly spike | Week-over-week TSS > +30% | Medium |
| Sudden drop | Week-over-week TSS < -40% after big week | Medium |

Deduplication: same anomaly type suppressed within 7-day window.
Partial-week false positives filtered from weekly spike detection.

---

## Data

- **1,772 activities** stored (2020–2026)
- **962 miles** run in 2025
- **81,663 ft** vertical gain in 2025
- **TSS coverage**: 100% (all activities have calculated TSS)

---

## Context Ingestion

Personal health markdown files in `src/claude_projects/data/` are loaded into each report. May contain:
- Training thresholds (FTP, LTHR, max HR, resting HR)
- Race calendar and targets
- Injury history (knee)
- Nutrition protocol
- Fertility context (relevant for training load decisions)
- 2025 annual training summary

Future: automate ingestion from Claude Projects API when available.

---

## Known Limitations / TODOs

- [ ] TrainingPeaks TSS values differ from ours (~2× higher) — they include all sport types with their own NP/IF; our system is running-focused. Both consistent internally, don't mix.
- [ ] Downhill TSS undercount not yet corrected in stored values (flagged in trail_tss_warning, not applied)
- [ ] Claude API summary not wired (no API key) — narrative is rule-based
- [ ] No web UI — terminal + email only
- [ ] Strava rate limit: 100 req/15min, 1000 req/day — sync script sleeps 0.5s between pages
- [ ] Python 3.9 (system) — `X | Y` union types not supported, using `Optional[X]`

---

## Environment

```
Platform: macOS 14.6 (Darwin 24.6.0)
Python:   3.9.6 (system /usr/bin/python3)
Shell:    zsh
```
