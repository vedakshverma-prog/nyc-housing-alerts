import hashlib
import json
from pathlib import Path
import requests
from bs4 import BeautifulSoup

WEBHOOK_URL = "https://discord.com/api/webhooks/1585403192303427737/GODrj3zV1619OyAwc1F3QVJ3jPgVJfYnUGzs45VdtADAraxeBRR7Kqi4qXGjYQWzFvli"

URLS = [
    ("ELH Re-Rentals", "https://elhrerentals.com"),
    ("SJP Re-Rentals", "https://sjpny.com/affordable-rerentals"),
    ("HDC Re-Rentals", "https://www.nychdc.com/find-re-rentals"),
    ("Reside NY", "https://residenewyork.com"),
]

STATE_FILE = Path("state.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HousingAlertBot/1.0)"}


def fetch_text_hash(url: str) -> tuple[str, str]:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()
    clean_text = " ".join(soup.get_text(" ", strip=True).split())
    digest = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()
    return digest, clean_text[:200]


def send_discord(message: str) -> None:
    if WEBHOOK_URL == "PASTE_YOUR_WEBHOOK_URL_HERE":
        print("[SKIP] No Discord webhook URL pasted yet.")
        return
    resp = requests.post(WEBHOOK_URL, json={"content": message}, timeout=15)
    resp.raise_for_status()


def main() -> None:
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}

    for name, url in URLS:
        try:
            digest, preview = fetch_text_hash(url)
            prev = state.get(url)
            if prev is None:
                print(f"[FIRST RUN] {name}")
            elif prev != digest:
                print(f"[CHANGED] {name}")
                send_discord(f"🚨 **Change detected: {name}**\n{url}\n> {preview}")
            else:
                print(f"[SAME] {name}")
            state[url] = digest
        except Exception as exc:
            print(f"[ERR] {name}: {exc}")

    STATE_FILE.write_text(json.dumps(state, indent=2))
    send_discord("Test alert from my NYC housing bot!")


if __name__ == "__main__":
    main()
