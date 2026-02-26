"""Weekly training intelligence report -- runs every Sunday at 6pm via launchd."""

import sys
import os
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.strava.client import get_activities
from src.storage.db import init_db, upsert_activity, get_conn
from src.analysis.tss import calculate_tss
from src.analysis.fitness import get_fitness_summary, tsb_status, compute_fitness_curve
from src.analysis.anomaly import detect_anomalies
from src.analysis.load_metrics import compute_weekly_load_metrics
from src.agent.email_template import render

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / "config" / ".env")

REPORTS_DIR = Path(__file__).parent.parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)
RECIPIENT = os.environ["REPORT_EMAIL"]


def sync_recent():
    init_db()
    activities = get_activities(per_page=50, page=1)
    two_weeks_ago = (date.today() - timedelta(weeks=2)).isoformat()
    for a in activities:
        if a.get("start_date_local", "") >= two_weeks_ago:
            upsert_activity(a, tss=calculate_tss(a))


def get_weekly_tss(weeks=6):
    conn = get_conn()
    rows = conn.execute("""
        SELECT strftime('%Y-W%W', start_date_local) as week,
            ROUND(SUM(tss)) as tss,
            ROUND(SUM(CASE WHEN type='Run' OR sport_type='TrailRun'
                THEN distance/1609.34 ELSE 0 END), 1) as run_miles,
            ROUND(SUM(moving_time) / 3600.0, 1) as hours,
            COUNT(*) as activities
        FROM activities WHERE tss IS NOT NULL
        GROUP BY week ORDER BY week DESC LIMIT ?
    """, (weeks,)).fetchall()
    return [dict(r) for r in rows]


def get_recent_activities(days=14):
    conn = get_conn()
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    rows = conn.execute("""
        SELECT name, sport_type, type, start_date_local, moving_time,
            distance, total_elevation_gain, average_heartrate,
            weighted_average_watts, tss
        FROM activities
        WHERE start_date_local >= ?
        ORDER BY start_date_local DESC
    """, (cutoff,)).fetchall()
    return [dict(r) for r in rows]


def build_narrative(fitness, weekly, activities) -> str:
    current = fitness["current"]
    ctl = current["ctl"]
    atl = current["atl"]
    tsb = current["tsb"]
    peak_ctl = fitness["peak_ctl"]

    run_acts = [a for a in activities if a["type"] in ("Run", "TrailRun") or a["sport_type"] in ("Run", "TrailRun")]
    total_miles = sum((a.get("distance") or 0) / 1609.34 for a in run_acts)
    total_tss = sum(a.get("tss") or 0 for a in activities)
    long_run = max(run_acts, key=lambda a: a.get("distance") or 0, default=None)

    # CTL trend
    curve = fitness["curve"]
    ctl_14d_ago = curve[-15]["ctl"] if len(curve) >= 15 else 0
    ctl_change = round(ctl - ctl_14d_ago, 1)
    ctl_direction = "up" if ctl_change > 0.5 else "down" if ctl_change < -0.5 else "holding flat"

    status = tsb_status(tsb)

    para1 = (
        f"CTL is {ctl_direction} {abs(ctl_change)} points over the past two weeks, sitting at {ctl} "
        f"against a recent peak of {peak_ctl}. "
        f"Fatigue (ATL {atl}) is running above fitness right now -- that's expected this deep into a build. "
        f"Form (TSB {'+' if tsb >= 0 else ''}{tsb}) puts you in the {status.lower()} zone."
    )

    para2 = ""
    if long_run:
        lr_miles = (long_run.get("distance") or 0) / 1609.34
        lr_hr = long_run.get("average_heartrate")
        lr_tss = long_run.get("tss")
        para2 = (
            f"The long run ({lr_miles:.1f} mi"
            + (f", avg HR {int(lr_hr)} bpm" if lr_hr else "")
            + (f", TSS {lr_tss:.0f}" if lr_tss else "")
            + f") was the week's anchor effort. "
            f"Two weeks of running totals {total_miles:.1f} miles and {total_tss:.0f} TSS across {len(activities)} sessions."
        )

    return "\n\n".join(filter(None, [para1, para2]))


def build_upcoming() -> str:
    # Customize this with your weekly training plan.
    # Called each Sunday -- update before the week starts.
    return "(No upcoming schedule set -- edit build_upcoming() in weekly_report.py)"


def build_health_note(tsb: float) -> str:
    # Customize this with any personal health or lifestyle context
    # you want appended to each weekly report.
    note = "Training stress within normal range. "
    if tsb < -20:
        note += "TSB is on the deeper side -- monitor energy and sleep as early indicators of accumulated fatigue. "
    note += "Ensure recovery days are genuinely easy to support adaptation."
    return note


def send_html_email(html: str, today: str):
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    days_to_hat = (date(2026, 3, 21) - date.today()).days
    subject = f"Training Report {today} | {days_to_hat}d to race"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = RECIPIENT
    msg["To"] = RECIPIENT
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(RECIPIENT, os.environ["GMAIL_APP_PASSWORD"])
        server.sendmail(RECIPIENT, RECIPIENT, msg.as_string())

    print(f"HTML email sent to {RECIPIENT}")


def main():
    today = date.today().isoformat()

    print("Syncing recent activities...")
    sync_recent()

    print("Computing fitness...")
    fitness = get_fitness_summary(weeks=8)
    weekly = get_weekly_tss(weeks=6)
    activities = get_recent_activities(days=14)
    curve = compute_fitness_curve()

    current = fitness["current"]
    tsb_7d_change = round(current["tsb"] - (curve[-8]["tsb"] if len(curve) >= 8 else 0), 1)

    anomalies = detect_anomalies(fitness["curve"], weekly)
    load_metrics = compute_weekly_load_metrics(fitness["curve"])
    current_week = date.today().strftime("%Y-W%W")
    clean_anomalies = [
        a for a in anomalies
        if a["date"] != current_week and not (
            a["type"] == "weekly_spike" and
            any(w["week"] == a["date"] and w["activities"] < 3 for w in weekly)
        )
    ]

    narrative = build_narrative(fitness, weekly, activities)
    upcoming = build_upcoming()
    health_note = build_health_note(current["tsb"])

    html = render(
        today=today,
        ctl=current["ctl"],
        atl=current["atl"],
        tsb=current["tsb"],
        tsb_7d_change=tsb_7d_change,
        tsb_status=tsb_status(current["tsb"]),
        peak_ctl=fitness["peak_ctl"],
        peak_ctl_date=fitness["peak_ctl_date"],
        weekly_tss=weekly,
        activities=activities,
        anomalies=clean_anomalies,
        narrative=narrative,
        upcoming=upcoming,
        health_note=health_note,
        load_metrics=load_metrics,
    )

    filename = REPORTS_DIR / f"weekly_{today}.html"
    filename.write_text(html)
    print(f"Report saved to {filename}")

    send_html_email(html, today)


if __name__ == "__main__":
    main()
