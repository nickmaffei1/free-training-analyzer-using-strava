"""CTL / ATL / TSB — fitness, fatigue, and form curves.

Formulas (TrainingPeaks standard):
    CTL (Chronic Training Load / Fitness):
        CTL_today = CTL_yesterday + (TSS_today - CTL_yesterday) / 42

    ATL (Acute Training Load / Fatigue):
        ATL_today = ATL_yesterday + (TSS_today - ATL_yesterday) / 7

    TSB (Training Stress Balance / Form):
        TSB = CTL - ATL

    Interpretation:
        TSB > +10       Fresh / possibly detrained
        TSB -10 to +10  Neutral / race-ready zone
        TSB -10 to -30  Productive training load
        TSB < -30       Overreaching / risky
"""

from datetime import date, timedelta
from typing import List, Dict
import sqlite3

from src.storage.db import get_conn


def compute_fitness_curve(start_date: str = "2020-01-01") -> List[Dict]:
    """Compute daily CTL/ATL/TSB from start_date to today.

    Returns list of dicts sorted ascending by date.
    """
    conn = get_conn()

    # Build daily TSS map from DB
    rows = conn.execute("""
        SELECT DATE(start_date_local) as day, SUM(tss) as daily_tss
        FROM activities
        WHERE tss IS NOT NULL AND DATE(start_date_local) >= ?
        GROUP BY day
        ORDER BY day
    """, (start_date,)).fetchall()

    daily_tss = {row["day"]: row["daily_tss"] for row in rows}

    # Walk every calendar day and compute CTL/ATL/TSB
    start = date.fromisoformat(start_date)
    today = date.today()

    ctl = 0.0
    atl = 0.0
    curve = []

    current = start
    while current <= today:
        day_str = current.isoformat()
        tss = daily_tss.get(day_str, 0.0)

        ctl = ctl + (tss - ctl) / 42
        atl = atl + (tss - atl) / 7
        tsb = ctl - atl

        curve.append({
            "date": day_str,
            "tss": tss,
            "ctl": round(ctl, 1),
            "atl": round(atl, 1),
            "tsb": round(tsb, 1),
        })

        current += timedelta(days=1)

    return curve


def get_current_fitness() -> Dict:
    """Return today's CTL/ATL/TSB snapshot."""
    curve = compute_fitness_curve()
    return curve[-1] if curve else {}


def get_fitness_summary(weeks: int = 8) -> Dict:
    """Return fitness curve for last N weeks plus current snapshot."""
    curve = compute_fitness_curve()
    today = date.today()
    cutoff = (today - timedelta(weeks=weeks)).isoformat()
    recent = [d for d in curve if d["date"] >= cutoff]
    current = curve[-1] if curve else {}

    # Peak CTL in window
    peak_ctl = max((d["ctl"] for d in recent), default=0)
    peak_ctl_date = next((d["date"] for d in recent if d["ctl"] == peak_ctl), None)

    return {
        "current": current,
        "peak_ctl": round(peak_ctl, 1),
        "peak_ctl_date": peak_ctl_date,
        "curve": recent,
    }


def tsb_status(tsb: float) -> str:
    if tsb > 10:
        return "Fresh"
    elif tsb >= -10:
        return "Neutral / Race-ready"
    elif tsb >= -30:
        return "Productive load"
    else:
        return "Overreaching"
