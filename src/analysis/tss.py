"""Training Stress Score (TSS) calculations.

Methods (in priority order per activity):
1. Power TSS  — when device_watts=True (Garmin running power or cycling power)
   Formula: TSS = (sec × NP × IF) / (FTP × 3600) × 100
   where NP = weighted_average_watts, IF = NP / FTP

2. hrTSS      — heart rate based, used when no power data
   Uses Banister TRIMP normalized to lactate threshold HR.
   Formula: hrTSS = (duration_hrs × hrr × 100) adjusted by zone coefficient
   where hrr = (avg_hr - rest_hr) / (lthr - rest_hr)

3. rTSS       — pace based for runs without power or HR
   Formula: rTSS = (sec × NGP × IF) / (FTP_pace × 3600) × 100
   where NGP approximated from average pace + grade adjustment

Config (set to your thresholds):
    FTP_WATTS    — running power FTP in watts (threshold power for ~60min effort)
    LTHR         — lactate threshold heart rate (HR at ~1hr race effort)
    REST_HR      — resting heart rate
    FTP_PACE_MS  — threshold pace in m/s (e.g. 10:00/mi = 2.68 m/s)
"""

from typing import Optional

# --- USER CONFIG --- update these to your actual thresholds
FTP_WATTS = 365       # running power FTP (watts) — estimated from best 60min efforts
LTHR = 176            # lactate threshold HR (TrainingPeaks)
REST_HR = 50          # resting heart rate (TrainingPeaks)
FTP_PACE_MS = 3.271   # threshold pace in m/s (8:12 min/mi = 1609.34/492)

# Grade-adjusted pace multiplier per 1% grade (approximation)
GRADE_FACTOR = 0.033


def calculate_tss(activity: dict) -> Optional[float]:
    """Calculate TSS for an activity using the best available method."""
    if activity.get("device_watts") and activity.get("weighted_average_watts"):
        return _power_tss(activity)
    if activity.get("average_heartrate"):
        return _hr_tss(activity)
    if activity.get("distance") and activity.get("moving_time"):
        return _pace_tss(activity)
    return None


def _power_tss(activity: dict) -> float:
    """Power-based TSS using Garmin running power or cycling power.

    TSS = (sec × NP × IF) / (FTP × 3600) × 100
    """
    sec = activity["moving_time"]
    np_watts = activity["weighted_average_watts"]
    intensity_factor = np_watts / FTP_WATTS
    tss = (sec * np_watts * intensity_factor) / (FTP_WATTS * 3600) * 100
    return round(tss, 1)


def _hr_tss(activity: dict) -> float:
    """Heart rate based TSS (Banister TRIMP normalized to LTHR).

    hrTSS = duration_hrs × hrr_ratio × zone_coefficient × 100
    where hrr_ratio = (avg_hr - rest_hr) / (lthr - rest_hr)
    zone_coefficient = 0.64 × e^(1.92 × hrr_ratio)  [male formula]
    normalized so that 1hr at LTHR = 100 TSS
    """
    import math

    sec = activity["moving_time"]
    avg_hr = activity["average_heartrate"]

    hrs = sec / 3600
    hrr = (avg_hr - REST_HR) / (LTHR - REST_HR)
    hrr = max(0.0, min(hrr, 1.5))  # clamp

    # Banister TRIMP (male)
    trimp = hrs * hrr * 0.64 * math.exp(1.92 * hrr)

    # TRIMP at threshold (1 hr at LTHR = 100 TSS by definition)
    lthr_hrr = 1.0
    trimp_at_threshold = 1.0 * lthr_hrr * 0.64 * math.exp(1.92 * lthr_hrr)

    tss = (trimp / trimp_at_threshold) * 100
    return round(tss, 1)


def _pace_tss(activity: dict) -> float:
    """Pace-based rTSS for runs without power or HR.

    Adjusts average pace for elevation gain (normalized graded pace).
    TSS = (sec × NGP × IF) / (FTP_pace × 3600) × 100
    """
    sec = activity["moving_time"]
    distance = activity["distance"]  # meters
    elevation = activity.get("total_elevation_gain", 0)

    avg_speed = distance / sec  # m/s

    # Grade adjustment: add ~3.3% speed equivalent per 1% average grade
    avg_grade = (elevation / distance) if distance > 0 else 0
    ngp = avg_speed * (1 + GRADE_FACTOR * avg_grade * 100)

    intensity_factor = ngp / FTP_PACE_MS
    tss = (sec * ngp * intensity_factor) / (FTP_PACE_MS * 3600) * 100
    return round(tss, 1)


def tss_method(activity: dict) -> str:
    """Return which TSS method will be used for this activity."""
    if activity.get("device_watts") and activity.get("weighted_average_watts"):
        return "power"
    if activity.get("average_heartrate"):
        return "hrTSS"
    if activity.get("distance") and activity.get("moving_time"):
        return "rTSS"
    return "none"
