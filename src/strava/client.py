"""Strava API v3 client — fetch activities and athlete data."""

from typing import Any, List, Optional

import requests

from .auth import get_access_token

BASE_URL = "https://www.strava.com/api/v3"


def _get(endpoint: str, params: dict = None) -> Any:
    token = get_access_token()
    resp = requests.get(
        f"{BASE_URL}{endpoint}",
        headers={"Authorization": f"Bearer {token}"},
        params=params or {},
    )
    resp.raise_for_status()
    return resp.json()


def get_athlete() -> dict:
    """Fetch authenticated athlete profile."""
    return _get("/athlete")


def get_activities(per_page: int = 30, page: int = 1, after: int = None) -> List[dict]:
    """Fetch list of athlete activities.

    Args:
        per_page: Number of activities per page (max 200).
        page: Page number.
        after: Unix timestamp — only return activities after this time.
    """
    params = {"per_page": per_page, "page": page}
    if after:
        params["after"] = after
    return _get("/athlete/activities", params=params)


def get_activity(activity_id: int) -> dict:
    """Fetch full detail for a single activity."""
    return _get(f"/activities/{activity_id}")


def get_athlete_stats(athlete_id: int) -> dict:
    """Fetch totals and PRs for an athlete."""
    return _get(f"/athletes/{athlete_id}/stats")
