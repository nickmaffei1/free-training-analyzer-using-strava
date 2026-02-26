"""HTML email template for weekly training intelligence report."""

from datetime import date
from typing import List, Dict, Optional


def tsb_color(tsb: float) -> str:
    if tsb > 10:
        return "#10b981"   # green - fresh
    elif tsb >= -10:
        return "#f59e0b"   # amber - neutral/race-ready
    elif tsb >= -30:
        return "#3b82f6"   # blue - productive load
    else:
        return "#ef4444"   # red - overreaching


def ctl_trend_arrow(change: float) -> str:
    if change > 0.5:
        return "&#x2191;"  # up arrow
    elif change < -0.5:
        return "&#x2193;"  # down arrow
    return "&#x2192;"      # flat


def render(
    today: str,
    ctl: float,
    atl: float,
    tsb: float,
    tsb_7d_change: float,
    tsb_status: str,
    peak_ctl: float,
    peak_ctl_date: str,
    weekly_tss: List[Dict],
    activities: List[Dict],
    anomalies: List[Dict],
    narrative: str,
    upcoming: str,
    health_note: str,
    load_metrics: Optional[Dict] = None,
) -> str:

    # --- Metric cards ---
    tsb_col = tsb_color(tsb)
    tsb_sign = "+" if tsb >= 0 else ""
    tsb_change_sign = "+" if tsb_7d_change >= 0 else ""

    # --- Weekly TSS rows ---
    weekly_rows = ""
    for i, w in enumerate(weekly_tss[:6]):
        bg = "#1e293b" if i % 2 == 0 else "#0f172a"
        hrs = f"{w.get('hours', 0):.1f}h" if w.get('hours') else "-"
        weekly_rows += f"""
        <tr style="background:{bg};">
          <td style="padding:10px 16px;color:#94a3b8;font-size:13px;font-family:-apple-system,sans-serif;">{w['week']}</td>
          <td style="padding:10px 16px;color:#f1f5f9;font-size:13px;font-weight:600;font-family:-apple-system,sans-serif;">{int(w['tss'])}</td>
          <td style="padding:10px 16px;color:#f1f5f9;font-size:13px;font-family:-apple-system,sans-serif;">{w['run_miles']} mi</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:13px;font-family:-apple-system,sans-serif;">{hrs}</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:13px;font-family:-apple-system,sans-serif;">{w['activities']} sessions</td>
        </tr>"""

    # --- Activity rows ---
    activity_rows = ""
    for i, a in enumerate(activities):
        bg = "#1e293b" if i % 2 == 0 else "#0f172a"
        dist = f"{a['distance']/1609.34:.1f} mi" if a.get('distance') else "-"
        mins = f"{a['moving_time']//60} min" if a.get('moving_time') else "-"
        hr = f"{int(a['average_heartrate'])} bpm" if a.get('average_heartrate') else "-"
        tss_val = f"{a['tss']:.0f}" if a.get('tss') else "-"
        sport_colors = {
            "Run": "#3b82f6", "TrailRun": "#10b981",
            "WeightTraining": "#8b5cf6", "Ride": "#f59e0b",
        }
        sport = a.get("sport_type", a.get("type", ""))
        dot_color = sport_colors.get(sport, "#64748b")
        from datetime import datetime
        dt = datetime.strptime(a['start_date_local'][:10], "%Y-%m-%d")
        day_label = dt.strftime("%b %-d")
        activity_rows += f"""
        <tr style="background:{bg};">
          <td style="padding:9px 16px;color:#94a3b8;font-size:12px;font-family:-apple-system,sans-serif;">{day_label}</td>
          <td style="padding:9px 16px;font-family:-apple-system,sans-serif;">
            <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:{dot_color};margin-right:6px;vertical-align:middle;"></span>
            <span style="color:#f1f5f9;font-size:12px;">{a['name'][:32]}</span>
          </td>
          <td style="padding:9px 16px;color:#cbd5e1;font-size:12px;font-family:-apple-system,sans-serif;">{dist}</td>
          <td style="padding:9px 16px;color:#cbd5e1;font-size:12px;font-family:-apple-system,sans-serif;">{mins}</td>
          <td style="padding:9px 16px;color:#cbd5e1;font-size:12px;font-family:-apple-system,sans-serif;">{hr}</td>
          <td style="padding:9px 16px;color:#f59e0b;font-size:12px;font-weight:600;font-family:-apple-system,sans-serif;">{tss_val}</td>
        </tr>"""

    # --- Anomaly rows ---
    anomaly_blocks = ""
    severity_colors = {"high": "#ef4444", "medium": "#f59e0b", "low": "#3b82f6"}
    for a in anomalies[:3]:
        col = severity_colors.get(a["severity"], "#64748b")
        anomaly_blocks += f"""
        <tr>
          <td style="padding:10px 16px 10px 0;">
            <span style="display:inline-block;padding:2px 8px;border-radius:4px;background:{col}22;color:{col};font-size:11px;font-weight:700;font-family:-apple-system,sans-serif;text-transform:uppercase;">{a['severity']}</span>
          </td>
          <td style="padding:10px 0;color:#cbd5e1;font-size:13px;font-family:-apple-system,sans-serif;">{a['message']}</td>
        </tr>"""

    if not anomaly_blocks:
        anomaly_blocks = '<tr><td colspan="2" style="padding:10px 0;color:#10b981;font-size:13px;font-family:-apple-system,sans-serif;">No anomalies detected this week.</td></tr>'

    # --- Narrative paragraphs ---
    narrative_html = "".join(
        f'<p style="margin:0 0 14px 0;color:#cbd5e1;font-size:15px;line-height:1.7;font-family:-apple-system,sans-serif;">{p.strip()}</p>'
        for p in narrative.strip().split("\n\n") if p.strip()
    )

    # --- Upcoming schedule lines ---
    upcoming_html = "".join(
        f'<p style="margin:0 0 8px 0;color:#cbd5e1;font-size:14px;line-height:1.6;font-family:-apple-system,sans-serif;">{line.strip()}</p>'
        for line in upcoming.strip().split("\n") if line.strip()
    )

    import os
    race_date_str = os.environ.get("RACE_DATE", "")
    if race_date_str:
        try:
            race_date = date.fromisoformat(race_date_str)
            days_to_race = (race_date - date.fromisoformat(today)).days
            race_label = os.environ.get("RACE_NAME", "Race")
            countdown_badge = f"""
            <div style="background:#f59e0b22;border:1px solid #f59e0b44;border-radius:8px;padding:10px 16px;text-align:center;">
              <p style="margin:0;color:#f59e0b;font-size:24px;font-weight:800;font-family:-apple-system,sans-serif;">{days_to_race}</p>
              <p style="margin:2px 0 0;color:#94a3b8;font-size:11px;font-family:-apple-system,sans-serif;">days to {race_label}</p>
            </div>"""
        except ValueError:
            countdown_badge = ""
    else:
        countdown_badge = ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Training Report {today}</title>
</head>
<body style="margin:0;padding:0;background:#0a0f1a;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#0a0f1a;">
<tr><td align="center" style="padding:24px 16px;">
<table width="600" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;width:100%;">

  <!-- HEADER -->
  <tr>
    <td style="background:linear-gradient(135deg,#0f172a 0%,#1e293b 100%);border-radius:12px 12px 0 0;padding:32px 32px 24px;border-bottom:2px solid #f59e0b;">
      <table width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr>
          <td>
            <p style="margin:0 0 4px 0;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">PERSONAL HEALTH AGENT</p>
            <h1 style="margin:0;color:#f1f5f9;font-size:22px;font-weight:700;font-family:-apple-system,sans-serif;">Weekly Training Report</h1>
            <p style="margin:6px 0 0;color:#64748b;font-size:13px;font-family:-apple-system,sans-serif;">{today}</p>
          </td>
          <td align="right" valign="top">{countdown_badge}
          </td>
        </tr>
      </table>
    </td>
  </tr>

  <!-- FITNESS CARDS -->
  <tr>
    <td style="background:#0f172a;padding:24px 32px;">
      <table width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr>
          <!-- CTL -->
          <td width="31%" style="background:#1e293b;border-radius:10px;padding:16px;text-align:center;">
            <p style="margin:0 0 4px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;font-family:-apple-system,sans-serif;">CTL</p>
            <p style="margin:0;color:#3b82f6;font-size:32px;font-weight:800;line-height:1;font-family:-apple-system,sans-serif;">{ctl}</p>
            <p style="margin:6px 0 0;color:#475569;font-size:11px;font-family:-apple-system,sans-serif;">Fitness</p>
            <p style="margin:4px 0 0;color:#64748b;font-size:11px;font-family:-apple-system,sans-serif;">Peak {peak_ctl} &bull; {peak_ctl_date}</p>
          </td>
          <td width="4%"></td>
          <!-- ATL -->
          <td width="31%" style="background:#1e293b;border-radius:10px;padding:16px;text-align:center;">
            <p style="margin:0 0 4px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;font-family:-apple-system,sans-serif;">ATL</p>
            <p style="margin:0;color:#8b5cf6;font-size:32px;font-weight:800;line-height:1;font-family:-apple-system,sans-serif;">{atl}</p>
            <p style="margin:6px 0 0;color:#475569;font-size:11px;font-family:-apple-system,sans-serif;">Fatigue</p>
          </td>
          <td width="4%"></td>
          <!-- TSB -->
          <td width="31%" style="background:#1e293b;border-radius:10px;padding:16px;text-align:center;border:1px solid {tsb_col}44;">
            <p style="margin:0 0 4px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;font-family:-apple-system,sans-serif;">TSB</p>
            <p style="margin:0;color:{tsb_col};font-size:32px;font-weight:800;line-height:1;font-family:-apple-system,sans-serif;">{tsb_sign}{tsb}</p>
            <p style="margin:6px 0 0;color:{tsb_col};font-size:11px;font-family:-apple-system,sans-serif;">{tsb_status}</p>
            <p style="margin:4px 0 0;color:#64748b;font-size:11px;font-family:-apple-system,sans-serif;">{tsb_change_sign}{tsb_7d_change:.1f} vs 7d ago</p>
          </td>
        </tr>
      </table>
    </td>
  </tr>

  <!-- NARRATIVE -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 16px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">THIS WEEK</p>
      {narrative_html}
    </td>
  </tr>

  <!-- WEEKLY LOAD TABLE -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 12px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">WEEKLY LOAD</p>
      <table width="100%" cellpadding="0" cellspacing="0" border="0" style="border-radius:8px;overflow:hidden;">
        <tr style="background:#334155;">
          <td style="padding:10px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Week</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">TSS</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Miles</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Hours</td>
          <td style="padding:10px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Sessions</td>
        </tr>
        {weekly_rows}
      </table>
    </td>
  </tr>

  <!-- ACTIVITY LOG -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 12px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">ACTIVITY LOG</p>
      <table width="100%" cellpadding="0" cellspacing="0" border="0" style="border-radius:8px;overflow:hidden;">
        <tr style="background:#334155;">
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Date</td>
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Activity</td>
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Dist</td>
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Time</td>
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">HR</td>
          <td style="padding:9px 16px;color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">TSS</td>
        </tr>
        {activity_rows}
      </table>
    </td>
  </tr>

  <!-- LOAD METRICS -->
  {f'''<tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 12px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">LOAD METRICS</p>
      <table width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr>
          <td width="48%" style="background:#1e293b;border-radius:8px;padding:14px 16px;vertical-align:top;">
            <p style="margin:0 0 4px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Ramp Rate</p>
            <p style="margin:0;color:#f1f5f9;font-size:20px;font-weight:700;font-family:-apple-system,sans-serif;">{load_metrics.get("ramp_rate", 0):+.1f} <span style="font-size:12px;color:#64748b;">pts/week</span></p>
            <p style="margin:6px 0 0;color:{"#ef4444" if load_metrics.get("ramp_severity") == "high" else "#f59e0b" if load_metrics.get("ramp_severity") == "medium" else "#10b981"};font-size:12px;font-family:-apple-system,sans-serif;">{load_metrics.get("ramp_status", "")}</p>
            <p style="margin:4px 0 0;color:#475569;font-size:11px;font-family:-apple-system,sans-serif;">Safe ceiling: 5-7 pts/week</p>
          </td>
          <td width="4%"></td>
          <td width="48%" style="background:#1e293b;border-radius:8px;padding:14px 16px;vertical-align:top;">
            <p style="margin:0 0 4px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Monotony</p>
            <p style="margin:0;color:#f1f5f9;font-size:20px;font-weight:700;font-family:-apple-system,sans-serif;">{load_metrics.get("monotony", 0):.2f} <span style="font-size:12px;color:#64748b;">/ strain {load_metrics.get("strain", 0):.0f}</span></p>
            <p style="margin:6px 0 0;color:{"#ef4444" if load_metrics.get("monotony_severity") == "high" else "#f59e0b" if load_metrics.get("monotony_severity") == "medium" else "#10b981"};font-size:12px;font-family:-apple-system,sans-serif;">{load_metrics.get("monotony_status", "")}</p>
            <p style="margin:4px 0 0;color:#475569;font-size:11px;font-family:-apple-system,sans-serif;">Target: &lt;1.5 (varied load)</p>
          </td>
        </tr>
      </table>
      <table width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:10px;">
        <tr>
          <td style="background:#1e293b;border-radius:8px;padding:14px 16px;">
            <p style="margin:0 0 8px;color:#64748b;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-family:-apple-system,sans-serif;">Session TSS Targets (based on CTL {load_metrics.get("tsb_zone", {}).get("zone", "")})</p>
            <table width="100%" cellpadding="0" cellspacing="0" border="0">
              <tr>
                <td style="color:#10b981;font-size:12px;font-family:-apple-system,sans-serif;padding:2px 0;">Easy</td>
                <td style="color:#f1f5f9;font-size:12px;font-weight:600;font-family:-apple-system,sans-serif;padding:2px 0;">{load_metrics.get("session_targets", {}).get("easy", 0):.0f} TSS</td>
                <td style="color:#f59e0b;font-size:12px;font-family:-apple-system,sans-serif;padding:2px 0;padding-left:24px;">Moderate</td>
                <td style="color:#f1f5f9;font-size:12px;font-weight:600;font-family:-apple-system,sans-serif;padding:2px 0;">{load_metrics.get("session_targets", {}).get("moderate", 0):.0f} TSS</td>
                <td style="color:#ef4444;font-size:12px;font-family:-apple-system,sans-serif;padding:2px 0;padding-left:24px;">Hard</td>
                <td style="color:#f1f5f9;font-size:12px;font-weight:600;font-family:-apple-system,sans-serif;padding:2px 0;">{load_metrics.get("session_targets", {}).get("hard", 0):.0f} TSS</td>
                <td style="color:#8b5cf6;font-size:12px;font-family:-apple-system,sans-serif;padding:2px 0;padding-left:24px;">Long run</td>
                <td style="color:#f1f5f9;font-size:12px;font-weight:600;font-family:-apple-system,sans-serif;padding:2px 0;">{load_metrics.get("session_targets", {}).get("long_run", 0):.0f} TSS</td>
              </tr>
            </table>
          </td>
        </tr>
      </table>
    </td>
  </tr>''' if load_metrics else ""}

  <!-- UPCOMING -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 12px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">UPCOMING</p>
      <div style="background:#1e293b;border-radius:8px;padding:16px 20px;border-left:3px solid #3b82f6;">
        {upcoming_html}
      </div>
    </td>
  </tr>

  <!-- ANOMALIES -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <p style="margin:0 0 12px;color:#f59e0b;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-family:-apple-system,sans-serif;">FLAGS</p>
      <table width="100%" cellpadding="0" cellspacing="0" border="0">
        {anomaly_blocks}
      </table>
    </td>
  </tr>

  <!-- HEALTH NOTE -->
  <tr>
    <td style="background:#0f172a;padding:0 32px 24px;">
      <div style="background:#1e293b;border-radius:8px;padding:16px 20px;border-left:3px solid #10b981;">
        <p style="margin:0 0 8px;color:#10b981;font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;font-family:-apple-system,sans-serif;">HEALTH NOTE</p>
        <p style="margin:0;color:#94a3b8;font-size:13px;line-height:1.6;font-family:-apple-system,sans-serif;">{health_note}</p>
      </div>
    </td>
  </tr>

  <!-- FOOTER -->
  <tr>
    <td style="background:#0f172a;border-radius:0 0 12px 12px;padding:16px 32px 24px;border-top:1px solid #1e293b;">
      <p style="margin:0;color:#334155;font-size:11px;font-family:-apple-system,sans-serif;">free training analyzer using strava &bull; {today}</p>
    </td>
  </tr>

</table>
</td></tr>
</table>
</body>
</html>"""
