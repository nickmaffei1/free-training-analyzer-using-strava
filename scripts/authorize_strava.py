"""One-time Strava OAuth2 authorization script.

Run this once to get a refresh token with activity:read_all scope.
It opens your browser, catches the redirect on localhost, exchanges
the code for tokens, and saves them to config/.env and config/token_cache.json.
"""

import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / "config" / ".env")

CLIENT_ID = os.environ["STRAVA_CLIENT_ID"]
CLIENT_SECRET = os.environ["STRAVA_CLIENT_SECRET"]
REDIRECT_URI = "http://localhost:8888/callback"
SCOPE = "read,activity:read_all"
AUTH_URL = (
    f"https://www.strava.com/oauth/authorize"
    f"?client_id={CLIENT_ID}"
    f"&redirect_uri={REDIRECT_URI}"
    f"&response_type=code"
    f"&approval_prompt=force"
    f"&scope={SCOPE}"
)

received_code = None


class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global received_code
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if "code" in params:
            received_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Authorized! You can close this tab.</h2>")
        else:
            self.send_response(400)
            self.end_headers()
            error = params.get("error", ["unknown"])[0]
            self.wfile.write(f"<h2>Error: {error}</h2>".encode())

        threading.Thread(target=self.server.shutdown).start()

    def log_message(self, format, *args):
        pass  # suppress request logs


def exchange_code(code: str) -> dict:
    resp = requests.post("https://www.strava.com/oauth/token", data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
    })
    if not resp.ok:
        print(f"Token exchange failed: {resp.status_code} — {resp.text}")
        resp.raise_for_status()
    return resp.json()


def save_tokens(token_data: dict):
    env_path = ROOT / "config" / ".env"
    cache_path = ROOT / "config" / "token_cache.json"

    # Update .env with new refresh token
    lines = env_path.read_text().splitlines()
    updated = []
    for line in lines:
        if line.startswith("STRAVA_REFRESH_TOKEN="):
            updated.append(f"STRAVA_REFRESH_TOKEN={token_data['refresh_token']}")
        else:
            updated.append(line)
    env_path.write_text("\n".join(updated) + "\n")

    # Save token cache
    cache_path.write_text(json.dumps({
        "access_token": token_data["access_token"],
        "refresh_token": token_data["refresh_token"],
        "expires_at": token_data["expires_at"],
    }, indent=2))

    print(f"  access_token:  {token_data['access_token'][:12]}...")
    print(f"  refresh_token: {token_data['refresh_token'][:12]}...")
    print(f"  scope:         {token_data.get('scope', 'N/A')}")
    print(f"  athlete:       {token_data['athlete']['firstname']} {token_data['athlete']['lastname']}")


def main():
    print(f"Opening browser for Strava authorization...")
    print(f"Scope requested: {SCOPE}\n")
    webbrowser.open(AUTH_URL)

    server = HTTPServer(("localhost", 8888), CallbackHandler)
    print("Waiting for callback on http://localhost:8888/callback ...")
    server.serve_forever()

    if not received_code:
        print("No code received. Exiting.")
        sys.exit(1)

    print(f"\nExchanging code for tokens...")
    token_data = exchange_code(received_code)
    save_tokens(token_data)
    print("\nTokens saved to config/.env and config/token_cache.json")
    print("You're authorized. Run your agent.")


if __name__ == "__main__":
    main()
