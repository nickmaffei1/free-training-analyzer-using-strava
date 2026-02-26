# free training analyzer using strava

A personal training intelligence agent that connects to Strava, computes advanced load metrics, and delivers a formatted weekly HTML email report.

Built for runners and endurance athletes who want TrainingPeaks-style analytics without the subscription.

```
Strava API
    │
    ▼
┌─────────────────────────────────────────────────┐
│                  sync_activities.py              │
│   OAuth2 token refresh → paginate activities     │
│   → calculate TSS → upsert to SQLite            │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
              ┌────────────────┐
              │   health.db    │  SQLite — 1 row per activity
              │  (SQLite)      │  fields: tss, distance, HR,
              └───────┬────────┘  power, elevation, type
                      │
          ┌───────────┴────────────┐
          │                        │
          ▼                        ▼
┌─────────────────┐     ┌──────────────────────┐
│  fitness.py     │     │  load_metrics.py      │
│  CTL / ATL / TSB│     │  Ramp Rate            │
│  (daily curve)  │     │  Monotony + Strain    │
│                 │     │  TSB zone analysis    │
└────────┬────────┘     └──────────┬───────────┘
         │                         │
         └────────────┬────────────┘
                      │
                      ▼
         ┌────────────────────────┐
         │   weekly_report.py     │
         │   anomaly detection    │
         │   narrative summary    │
         │   HTML render + send   │
         └────────────┬───────────┘
                      │
                      ▼
            Gmail (HTML email)
            + reports/ archive
```

---

## What it does

Every Sunday at 6pm (via macOS launchd), the agent:

1. Syncs recent Strava activities and recalculates TSS
2. Computes your current fitness curve (CTL/ATL/TSB)
3. Calculates ramp rate, training monotony, and strain
4. Detects anomalies (overreaching, acute spikes, sudden drops)
5. Generates a narrative summary
6. Sends a formatted HTML email to your inbox

---

## Architecture

```
personal-health-agent/
├── scripts/
│   ├── authorize_strava.py     # One-time OAuth2 setup (localhost:8888 callback)
│   ├── sync_activities.py      # Full historical backfill
│   └── weekly_report.py        # Main report — runs via launchd
├── src/
│   ├── strava/
│   │   ├── auth.py             # Token refresh + cache
│   │   └── client.py           # API client
│   ├── storage/
│   │   └── db.py               # SQLite init, upsert, queries
│   ├── analysis/
│   │   ├── tss.py              # TSS calculation (power, HR, pace)
│   │   ├── fitness.py          # CTL/ATL/TSB curve
│   │   ├── anomaly.py          # Spike + overreaching detection
│   │   └── load_metrics.py     # Ramp rate, monotony, strain, zones
│   └── agent/
│       └── email_template.py   # HTML email renderer (inline CSS)
├── config/
│   ├── .env                    # API keys (gitignored)
│   ├── health.db               # SQLite store (gitignored)
│   └── token_cache.json        # Strava token cache (gitignored)
└── reports/
    └── weekly_YYYY-MM-DD.html  # Generated report archive
```

---

## Setup

### 1. Install dependencies

```bash
pip install requests python-dotenv
```

### 2. Register a Strava app

Go to [strava.com/settings/api](https://www.strava.com/settings/api) and create an app.

Set **Authorization Callback Domain** to `localhost`.

### 3. Configure environment

Create `config/.env`:

```
STRAVA_CLIENT_ID=your_client_id
STRAVA_CLIENT_SECRET=your_client_secret
STRAVA_REFRESH_TOKEN=      # filled in by authorize script
GMAIL_APP_PASSWORD=your_16_char_app_password
REPORT_EMAIL=you@gmail.com
RACE_DATE=2026-06-15        # optional: ISO date for countdown badge
RACE_NAME=My Race           # optional: label for countdown badge
```

For Gmail App Password: Google Account → Security → 2-Step Verification → App passwords.

### 4. Authorize Strava (one-time)

```bash
python3 scripts/authorize_strava.py
```

Opens a browser window, captures the OAuth callback on `localhost:8888`, and saves tokens to `config/`.

Required scope: `read,activity:read_all`

### 5. Backfill historical activities

```bash
python3 scripts/sync_activities.py
```

Paginates through your full Strava history, calculates TSS for each activity, stores in SQLite.

### 6. Send a report manually

```bash
python3 scripts/weekly_report.py
```

### 7. Schedule weekly (macOS launchd)

Create `~/Library/LaunchAgents/com.yourname.healthagent.weekly.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.yourname.healthagent.weekly</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>/path/to/personal-health-agent/scripts/weekly_report.py</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key><integer>0</integer>
        <key>Hour</key><integer>18</integer>
        <key>Minute</key><integer>0</integer>
    </dict>
    <key>WorkingDirectory</key>
    <string>/path/to/personal-health-agent</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.yourname.healthagent.weekly.plist
```

---

## Configuration

Edit thresholds in `src/analysis/tss.py` to match your physiology:

```python
FTP_WATTS    = 365     # Running power FTP (watts) — from best 60-min effort
LTHR         = 176     # Lactate threshold heart rate (bpm)
REST_HR      = 50      # Resting heart rate (bpm)
FTP_PACE_MS  = 3.271   # Threshold pace in m/s (3.271 = 8:12/mi = 5:06/km)
```

**How to find your values:**
- **FTP_WATTS**: Best average power from a recent hard 60-min effort in Strava (Garmin running power only)
- **LTHR**: Heart rate at the end of a 30-min all-out time trial, or from a lab test
- **FTP_PACE_MS**: Your threshold pace from a recent 5K/10K race effort (`distance_meters / seconds`)

---

## TSS calculation

TSS priority order per activity:

| Method | When used | Formula |
|--------|-----------|---------|
| **Power TSS** | `device_watts=True` (Garmin running power) | `(sec × NP × IF) / (FTP × 3600) × 100` |
| **hrTSS** | Heart rate present, no power data | Banister TRIMP normalized to LTHR |
| **rTSS** | Distance + elapsed time only | Grade-adjusted pace, normalized to threshold |

---

## Fitness metrics

### CTL / ATL / TSB

TrainingPeaks standard exponential weighted averages:

```
CTL_today = CTL_yesterday + (TSS_today - CTL_yesterday) / 42
ATL_today = ATL_yesterday + (TSS_today - ATL_yesterday) / 7
TSB       = CTL - ATL
```

| TSB Range | Zone | Meaning |
|-----------|------|---------|
| > +15 | Peak | Race-ready |
| 0 to +15 | Fresh | Recovered, good for hard training |
| -10 to 0 | Neutral | Balanced, sustainable |
| -10 to -30 | Productive | Optimal training stimulus |
| < -30 | Overreaching | Rest required |

### Ramp Rate

CTL change per 7 days. Safe ceiling: **5–7 pts/week**. Above 7 = elevated injury risk.

### Training Monotony (Foster 1998)

```
Monotony = mean(daily_TSS) / stdev(daily_TSS)
Strain   = weekly_TSS × Monotony
```

Target monotony: **< 1.5**. Above 2.0 = overtraining risk from insufficient variation.

---

## Weekly report email

**Sections:**

1. Fitness snapshot — CTL / ATL / TSB cards with 7-day change
2. Narrative — auto-generated prose summary of weekly training
3. Load metrics — ramp rate, monotony, strain, session TSS targets
4. Weekly load table — TSS / miles / hours / sessions (last 6 weeks)
5. Activity log — last 14 days, color-coded by sport type
6. Anomaly flags — severity-tagged alerts
7. Upcoming schedule (customizable in `build_upcoming()`)
8. Health note

Dark athletic theme, inline CSS only (email client compatible). Tested with Gmail.

---

## Anomaly detection

| Flag | Trigger | Severity |
|------|---------|----------|
| Overreaching | TSB < -30 with CTL > 20 | High |
| Acute spike | ATL > 1.5× CTL | Medium |
| Weekly spike | Week-over-week TSS > +30% | Medium |
| Sudden drop | TSS dropped >40% after a big week | Medium |

Deduplication: same anomaly type suppressed within 7-day window. Partial-week false positives filtered automatically.

---

## Rate limits

Strava free tier: **100 requests / 15 min**, **1000 requests / day**.

The sync script sleeps 0.5s between pages. A full backfill of 1,800+ activities uses ~20 requests.

---

## Troubleshooting

**`401 Unauthorized` from Strava**
- Re-run `authorize_strava.py` — your token may have been revoked or used a limited scope
- Confirm your app's callback domain is `localhost` (not `localhost:8888`)

**`KeyError: GMAIL_APP_PASSWORD`**
- Ensure `config/.env` has `GMAIL_APP_PASSWORD=` set
- Gmail App Passwords require 2-Step Verification to be enabled

**Email not arriving**
- Check Gmail's Spam folder (first send may be filtered)
- Confirm `RECIPIENT` in `weekly_report.py` matches your Gmail address

**TSS is 0 or None for some activities**
- Activities without HR, power, or pace data (e.g., strength sessions with no GPS) will fall back to 0 TSS
- Manually set TSS for these in the DB if needed

**launchd job not firing**
- `launchctl list | grep healthagent` — check it's loaded
- Check `reports/weekly_report_error.log` for Python errors
- Test manually: `python3 scripts/weekly_report.py`

---

## Known limitations

- TSS is running-focused. Cross-training (cycling, swimming) uses hrTSS fallback, which may differ from TrainingPeaks
- Trail run TSS undercounts real stress — technical terrain neuromuscular cost and descent damage aren't captured in pace/power. The report flags high-vert runs with a warning
- No web UI — terminal and email only
- Python 3.9+ required (`Optional[X]` used for compatibility; `X | Y` union syntax not supported below 3.10)

---

## Stack

- Python 3.9+ — stdlib only (`requests`, `python-dotenv`)
- Strava API v3 — OAuth2
- SQLite — local activity store
- Gmail SMTP — HTML email via `smtplib`
- macOS launchd — weekly scheduler

No frameworks. No database server. Runs entirely on your local machine.

---

## License

MIT
