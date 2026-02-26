"""Weekly health intelligence summary via Claude API.

Combines:
- CTL/ATL/TSB fitness snapshot
- Weekly TSS + mileage trends
- Anomaly flags
- Personal health context (from src/claude_projects/data/)
"""

import os
import json
from datetime import date, timedelta
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / "config" / ".env")

CONTEXT_DIR = Path(__file__).parent.parent / "claude_projects" / "data"
MODEL = "claude-haiku-4-5-20251001"  # cost-efficient for summaries


def _get_weekly_tss(weeks: int = 8):
    from src.storage.db import get_conn
    conn = get_conn()
    rows = conn.execute("""
        SELECT
            strftime('%Y-W%W', start_date_local) as week,
            ROUND(SUM(tss)) as tss,
            ROUND(SUM(CASE WHEN type='Run' OR sport_type='TrailRun' THEN distance/1609.34 ELSE 0 END), 1) as run_miles,
            COUNT(*) as activities
        FROM activities
        WHERE tss IS NOT NULL
        GROUP BY week
        ORDER BY week DESC
        LIMIT ?
    """, (weeks,)).fetchall()
    return [dict(r) for r in rows]


def _get_anomalies(curve, weekly_tss):
    from src.analysis.anomaly import detect_anomalies
    return detect_anomalies(curve, weekly_tss)


def _load_health_context() -> str:
    """Load all .md files from the context directory."""
    if not CONTEXT_DIR.exists():
        return "(No personal health context found)"
    parts = []
    for md_file in sorted(CONTEXT_DIR.glob("*.md")):
        if md_file.name == "README.md":
            continue
        parts.append(md_file.read_text())
    return "\n\n---\n\n".join(parts) if parts else "(No personal health context found)"


def build_prompt(fitness_summary: dict, weekly_tss: list, anomalies: list, health_context: str) -> str:
    current = fitness_summary["current"]
    peak = fitness_summary["peak_ctl"]
    peak_date = fitness_summary["peak_ctl_date"]

    from src.analysis.fitness import tsb_status
    status = tsb_status(current["tsb"])

    weekly_str = "\n".join(
        f"  {w['week']}: TSS={w['tss']:.0f}, run_miles={w['run_miles']}, activities={w['activities']}"
        for w in weekly_tss
    )

    anomaly_str = "\n".join(
        f"  [{a['severity'].upper()}] {a['date']} — {a['type']}: {a['message']}"
        for a in anomalies[:5]
    ) or "  None detected"

    return f"""You are a personal training intelligence agent.

## Personal Health Context
{health_context}

## Current Fitness Snapshot (today: {current['date']})
- CTL (Fitness):  {current['ctl']} (peak last 8 weeks: {peak} on {peak_date})
- ATL (Fatigue):  {current['atl']}
- TSB (Form):     {current['tsb']} -> {status}
- Today's TSS:    {current['tss']}

## Weekly Training Load (last 8 weeks, most recent first)
{weekly_str}

## Anomalies Detected
{anomaly_str}

## Your Task
Write a concise weekly training intelligence report. Include:
1. **Fitness trend** -- is CTL building, plateauing, or declining?
2. **Form & readiness** -- what does TSB say about upcoming race readiness?
3. **Load management** -- any red flags or weeks to watch?
4. **One actionable recommendation** for this week

Be direct and specific. No fluff.
"""


def generate_summary() -> str:
    from src.analysis.fitness import get_fitness_summary

    fitness_summary = get_fitness_summary(weeks=8)
    weekly_tss = _get_weekly_tss(weeks=8)
    anomalies = _get_anomalies(fitness_summary["curve"], weekly_tss)
    health_context = _load_health_context()

    prompt = build_prompt(fitness_summary, weekly_tss, anomalies, health_context)

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    message = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}]
    )

    return message.content[0].text
