"""SQLite storage for Strava activities."""

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

DB_PATH = Path(__file__).parent.parent.parent / "config" / "health.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS activities (
                id              INTEGER PRIMARY KEY,
                name            TEXT,
                sport_type      TEXT,
                type            TEXT,
                start_date_local TEXT,
                moving_time     INTEGER,
                elapsed_time    INTEGER,
                distance        REAL,
                total_elevation_gain REAL,
                average_heartrate    REAL,
                max_heartrate        REAL,
                average_watts        REAL,
                weighted_average_watts REAL,
                device_watts         INTEGER,
                kilojoules           REAL,
                average_speed        REAL,
                average_cadence      REAL,
                suffer_score         REAL,
                tss                  REAL,
                raw_json             TEXT,
                synced_at            TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()


def upsert_activity(activity: dict, tss: Optional[float] = None):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO activities (
                id, name, sport_type, type, start_date_local,
                moving_time, elapsed_time, distance, total_elevation_gain,
                average_heartrate, max_heartrate, average_watts,
                weighted_average_watts, device_watts, kilojoules,
                average_speed, average_cadence, suffer_score, tss, raw_json
            ) VALUES (
                :id, :name, :sport_type, :type, :start_date_local,
                :moving_time, :elapsed_time, :distance, :total_elevation_gain,
                :average_heartrate, :max_heartrate, :average_watts,
                :weighted_average_watts, :device_watts, :kilojoules,
                :average_speed, :average_cadence, :suffer_score, :tss, :raw_json
            )
            ON CONFLICT(id) DO UPDATE SET
                tss = excluded.tss,
                synced_at = datetime('now')
        """, {
            "id": activity["id"],
            "name": activity["name"],
            "sport_type": activity.get("sport_type", activity.get("type")),
            "type": activity.get("type"),
            "start_date_local": activity.get("start_date_local"),
            "moving_time": activity.get("moving_time"),
            "elapsed_time": activity.get("elapsed_time"),
            "distance": activity.get("distance"),
            "total_elevation_gain": activity.get("total_elevation_gain"),
            "average_heartrate": activity.get("average_heartrate"),
            "max_heartrate": activity.get("max_heartrate"),
            "average_watts": activity.get("average_watts"),
            "weighted_average_watts": activity.get("weighted_average_watts"),
            "device_watts": 1 if activity.get("device_watts") else 0,
            "kilojoules": activity.get("kilojoules"),
            "average_speed": activity.get("average_speed"),
            "average_cadence": activity.get("average_cadence"),
            "suffer_score": activity.get("suffer_score"),
            "tss": tss,
            "raw_json": json.dumps(activity),
        })
        conn.commit()


def get_latest_start_date() -> Optional[str]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT start_date_local FROM activities ORDER BY start_date_local DESC LIMIT 1"
        ).fetchone()
        return row["start_date_local"] if row else None


def get_all_activities() -> List[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM activities ORDER BY start_date_local DESC"
        ).fetchall()
