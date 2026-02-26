"""Strava OAuth2 token management — refresh access token using stored refresh token."""

import os
import json
import time
from pathlib import Path

from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / "config" / ".env")

TOKEN_CACHE_PATH = Path(__file__).parent.parent.parent / "config" / "token_cache.json"
TOKEN_URL = "https://www.strava.com/oauth/token"


def get_access_token() -> str:
    """Return a valid access token, refreshing if expired or not cached."""
    cached = _load_cached_token()
    if cached and cached["expires_at"] > time.time() + 60:
        return cached["access_token"]
    return _refresh_access_token()


def _load_cached_token() -> Optional[dict]:
    if TOKEN_CACHE_PATH.exists():
        return json.loads(TOKEN_CACHE_PATH.read_text())
    return None


def _refresh_access_token() -> str:
    client_id = os.environ["STRAVA_CLIENT_ID"]
    client_secret = os.environ["STRAVA_CLIENT_SECRET"]
    refresh_token = os.environ["STRAVA_REFRESH_TOKEN"]

    resp = requests.post(TOKEN_URL, data={
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    })
    resp.raise_for_status()
    data = resp.json()

    token_cache = {
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "expires_at": data["expires_at"],
    }
    TOKEN_CACHE_PATH.write_text(json.dumps(token_cache, indent=2))

    # Update .env refresh token if it changed
    if data["refresh_token"] != refresh_token:
        _update_env_refresh_token(data["refresh_token"])

    return data["access_token"]


def _update_env_refresh_token(new_token: str) -> None:
    env_path = Path(__file__).parent.parent.parent / "config" / ".env"
    lines = env_path.read_text().splitlines()
    updated = [
        f"STRAVA_REFRESH_TOKEN={new_token}" if line.startswith("STRAVA_REFRESH_TOKEN=") else line
        for line in lines
    ]
    env_path.write_text("\n".join(updated) + "\n")
