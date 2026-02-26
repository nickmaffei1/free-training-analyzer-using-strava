"""Fetch all Strava activities and store them with TSS scores."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.strava.client import get_activities
from src.storage.db import init_db, upsert_activity, get_latest_start_date
from src.analysis.tss import calculate_tss, tss_method


def sync_all(max_pages: int = 20):
    init_db()

    total = 0
    for page in range(1, max_pages + 1):
        activities = get_activities(per_page=100, page=page)
        if not activities:
            break

        for a in activities:
            tss = calculate_tss(a)
            upsert_activity(a, tss=tss)
            method = tss_method(a)
            tss_str = f"{tss:.0f}" if tss is not None else "N/A"
            dist = a.get("distance", 0) / 1609.34
            print(f"  [{a['sport_type']:15s}] {a['name'][:35]:35s} {dist:5.1f}mi  TSS={tss_str:>5} ({method})")
            total += 1

        print(f"  --- page {page}: {len(activities)} activities ---")
        if len(activities) < 100:
            break
        time.sleep(0.5)  # respect rate limit

    print(f"\nSynced {total} activities to config/health.db")


if __name__ == "__main__":
    sync_all()
