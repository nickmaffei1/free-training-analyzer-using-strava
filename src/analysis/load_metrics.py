"""Advanced training load metrics beyond basic CTL/ATL/TSB.

Sources:
- Foster (1998): Training Monotony and Strain
  https://fellrnr.com/wiki/Training_Monotony
- TrainingPeaks Coach Blog: Ramp Rate, TSB optimal zones
  https://www.trainingpeaks.com/coach-blog/a-coachs-guide-to-atl-ctl-tsb/
- CTS Jason Koop: Trail/Ultra TSS limitations
  https://trainright.com/tracking-training-trail-ultramarathon-runners/

Metrics added:
1. Ramp Rate       — CTL change per week (safe: <5-7 pts/week)
2. Training Monotony — daily TSS consistency (low = varied = better)
3. Training Strain  — weekly TSS * monotony (combined stress indicator)
4. Optimal zone checks — TSB race-ready zone (+15 to +25), productive zone (-10 to -30)
5. Downhill TSS warning — trail runs with high descent undercount real stress
"""

import statistics
from typing import List, Dict, Optional, Tuple
from datetime import date, timedelta


# --- Ramp Rate ---

def weekly_ramp_rate(curve: List[Dict]) -> Optional[float]:
    """CTL change over the last 7 days. Safe ceiling: 5-7 pts/week."""
    if len(curve) < 8:
        return None
    return round(curve[-1]["ctl"] - curve[-8]["ctl"], 1)


def ramp_rate_status(ramp: float) -> Tuple[str, str]:
    """Return (status_label, severity) for a given weekly ramp rate."""
    if ramp > 7:
        return "Aggressive ramp — injury risk elevated", "high"
    elif ramp > 5:
        return "At ramp ceiling — monitor closely", "medium"
    elif ramp >= 0:
        return "Controlled build", "ok"
    elif ramp >= -3:
        return "Slight deload", "ok"
    else:
        return "Significant fitness loss", "medium"


# --- Training Monotony (Foster 1998) ---

def training_monotony(daily_tss: List[float]) -> Optional[float]:
    """Monotony = mean(daily_tss) / stdev(daily_tss).

    Optimal: < 1.5. Concerning: > 2.0.
    High monotony = doing the same thing every day = overtraining risk.
    Low monotony = varied load = healthy stimulus + recovery pattern.
    """
    if len(daily_tss) < 3:
        return None
    mean = statistics.mean(daily_tss)
    stdev = statistics.stdev(daily_tss)
    if stdev == 0:
        return 10.0  # all identical days = maximum monotony
    return round(min(mean / stdev, 10.0), 2)


def training_strain(daily_tss: List[float]) -> Optional[float]:
    """Strain = weekly_tss * monotony.

    Captures both volume AND variety. High strain when load is high
    AND training is monotonous (no recovery days).
    """
    mono = training_monotony(daily_tss)
    if mono is None:
        return None
    return round(sum(daily_tss) * mono, 1)


def monotony_status(monotony: float) -> Tuple[str, str]:
    if monotony < 1.5:
        return "Healthy variety", "ok"
    elif monotony < 2.0:
        return "Low variety — add easier days", "medium"
    else:
        return "Monotonous load — overtraining risk", "high"


# --- TSB Optimal Zone Analysis ---

def tsb_zone(tsb: float) -> Dict:
    """
    Zones based on Joe Friel / TrainingPeaks framework:
      +15 to +25  = Peak performance / race-ready (but risk of fitness loss if extended)
      0   to +15  = Fresh / recovered
      -10 to 0    = Neutral
      -10 to -30  = Productive training load (optimal stimulus zone)
      below -30   = Overreaching / high injury risk

    For ultramarathons, target race-day TSB: +5 to +15.
    """
    if tsb >= 15:
        return {"zone": "Peak", "description": "Race-ready. Fitness may decline if sustained >2 weeks.", "color": "#10b981"}
    elif tsb >= 0:
        return {"zone": "Fresh", "description": "Well recovered. Good for hard training or B-race.", "color": "#3b82f6"}
    elif tsb >= -10:
        return {"zone": "Neutral", "description": "Balanced. Sustainable indefinitely.", "color": "#f59e0b"}
    elif tsb >= -30:
        return {"zone": "Productive", "description": "Optimal training stimulus. Where fitness is built.", "color": "#8b5cf6"}
    else:
        return {"zone": "Overreaching", "description": "Deep fatigue. Consecutive rest days required.", "color": "#ef4444"}


def workout_tss_targets(ctl: float) -> Dict:
    """
    Contextual TSS targets per session based on current CTL.
    From TrainingPeaks coach framework (CTL=50 baseline, scaled proportionally).
    """
    return {
        "easy":     round(ctl * 0.7, 0),    # ~35-40 at CTL 50
        "moderate": round(ctl * 1.3, 0),    # ~60-70 at CTL 50
        "hard":     round(ctl * 1.7, 0),    # ~75-90 at CTL 50
        "long_run": round(ctl * 2.5, 0),    # ~125+ at CTL 50
    }


# --- Trail/Ultra TSS Corrections ---

def trail_tss_warning(activity: Dict) -> Optional[str]:
    """
    Flag activities where power/pace TSS likely undercounts real stress.

    Known limitations (from TrainingPeaks + CTS research):
    - Technical trail surfaces (roots, rocks) add neuromuscular cost not in pace/power
    - Steep downhill running: muscular damage exceeds what VO2/power predicts
    - GPS undercounts distance on winding singletrack (typically 3-8%)
    - Short steep pitches GPS misses entirely

    Rule of thumb: Add 10-20% to TSS for very technical trail runs.
    """
    sport = activity.get("sport_type", activity.get("type", ""))
    if sport not in ("TrailRun", "Hike"):
        return None

    vert = activity.get("total_elevation_gain", 0) or 0
    dist = activity.get("distance", 1) or 1
    vert_ft_per_mile = (vert * 3.28084) / (dist / 1609.34)

    # High descent indicator: elevation gained vs elapsed distance
    # We don't have descent data from list endpoint, so use vert density as proxy
    if vert_ft_per_mile > 200:
        return f"High vert density ({vert_ft_per_mile:.0f} ft/mi) — actual stress likely 15-20% higher than TSS shows due to descent muscle damage and technical terrain."
    elif vert_ft_per_mile > 100:
        return f"Moderate vert ({vert_ft_per_mile:.0f} ft/mi) — TSS may undercount by 5-10% on technical surfaces."
    return None


# --- Weekly Summary Computation ---

def compute_weekly_load_metrics(curve: List[Dict]) -> Dict:
    """Compute all advanced metrics for the most recent 7-day window."""
    if len(curve) < 7:
        return {}

    last_7 = curve[-7:]
    daily_tss = [d["tss"] for d in last_7]
    current = curve[-1]

    ramp = weekly_ramp_rate(curve)
    ramp_label, ramp_sev = ramp_rate_status(ramp) if ramp is not None else ("N/A", "ok")
    mono = training_monotony(daily_tss)
    mono_label, mono_sev = monotony_status(mono) if mono is not None else ("N/A", "ok")
    strain = training_strain(daily_tss)
    zone = tsb_zone(current["tsb"])
    targets = workout_tss_targets(current["ctl"])

    return {
        "ramp_rate": ramp,
        "ramp_status": ramp_label,
        "ramp_severity": ramp_sev,
        "monotony": mono,
        "monotony_status": mono_label,
        "monotony_severity": mono_sev,
        "strain": strain,
        "tsb_zone": zone,
        "session_targets": targets,
    }
