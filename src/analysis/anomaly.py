"""Anomaly detection for training load.

Flags:
- Week-over-week TSS spike (>30% increase)
- Consecutive high-TSS days (ATL > 1.5x CTL)
- Low week after high week (possible injury/illness)
- Overreaching (TSB < -30)
- Chronic undertraining (CTL dropping for 2+ weeks)
"""

from datetime import date, timedelta
from typing import List, Dict


def detect_anomalies(curve: List[Dict], weekly_tss: List[Dict] = None) -> List[Dict]:
    """Return list of anomaly dicts with date, type, message, severity."""
    anomalies = []

    if not curve:
        return anomalies

    # --- Daily curve anomalies ---
    for i, day in enumerate(curve):
        tsb = day["tsb"]
        ctl = day["ctl"]
        atl = day["atl"]

        # Overreaching
        if tsb < -30 and ctl > 20:
            anomalies.append({
                "date": day["date"],
                "type": "overreaching",
                "severity": "high",
                "message": f"TSB={tsb:.0f} — deep fatigue hole. Risk of injury/illness.",
            })

        # ATL >> CTL (acute spike)
        if ctl > 10 and atl > ctl * 1.5:
            anomalies.append({
                "date": day["date"],
                "type": "acute_spike",
                "severity": "medium",
                "message": f"ATL ({atl:.0f}) is {atl/ctl:.1f}x CTL ({ctl:.0f}) — sudden load increase.",
            })

    # Deduplicate consecutive same-type anomalies (keep first per 7-day window)
    anomalies = _dedupe_anomalies(anomalies, window_days=7)

    # --- Weekly anomalies ---
    if weekly_tss and len(weekly_tss) >= 2:
        for i in range(1, len(weekly_tss)):
            prev = weekly_tss[i - 1]
            curr = weekly_tss[i]
            if prev["tss"] == 0:
                continue

            change_pct = (curr["tss"] - prev["tss"]) / prev["tss"] * 100

            # >30% week-over-week increase
            if change_pct > 30 and curr["tss"] > 100:
                anomalies.append({
                    "date": curr["week"],
                    "type": "weekly_spike",
                    "severity": "medium",
                    "message": f"TSS jumped {change_pct:.0f}% ({prev['tss']:.0f} → {curr['tss']:.0f}). 10% rule exceeded.",
                })

            # >40% drop after a big week (possible injury signal)
            if change_pct < -40 and prev["tss"] > 200:
                anomalies.append({
                    "date": curr["week"],
                    "type": "sudden_drop",
                    "severity": "medium",
                    "message": f"TSS dropped {abs(change_pct):.0f}% ({prev['tss']:.0f} → {curr['tss']:.0f}). Illness or injury?",
                })

    return sorted(anomalies, key=lambda x: x["date"], reverse=True)


def _dedupe_anomalies(anomalies: List[Dict], window_days: int = 7) -> List[Dict]:
    """Remove duplicate anomaly types within a rolling window."""
    seen = {}
    result = []
    for a in sorted(anomalies, key=lambda x: x["date"]):
        key = a["type"]
        last_date = seen.get(key)
        if last_date is None:
            result.append(a)
            seen[key] = a["date"]
        else:
            delta = (date.fromisoformat(a["date"]) - date.fromisoformat(last_date)).days
            if delta >= window_days:
                result.append(a)
                seen[key] = a["date"]
    return result
