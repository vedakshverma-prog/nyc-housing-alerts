import json
import os
from pathlib import Path
import requests
from bs4 import BeautifulSoup

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")

URLS = [
    ("ELH Re-Rentals", "https://elhrerentals.com"),
    ("SJP Re-Rentals", "https://sjpny.com/affordable-rerentals"),
    ("HDC Re-Rentals", "https://www.nychdc.com/find-re-rentals"),
    ("Reside NY", "https://residenewyork.com"),
]

STATE_FILE = Path("state.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HousingAlertBot/1.0)"}

# Words to ignore if they show up as noisy lines
IGNORE_WORDS = ["skip to content", "cookie", "privacy policy", "all rights reserved", "©"]


def fetch_lines(url: str) -> list[str]:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    # Grab individual lines so we can compare exact additions/removals
    raw_lines = [line.strip() for line in soup.get_text("\n").splitlines()]
    clean_lines = []
    for line in raw_lines:
        if len(line) < 4:
            continue
        if any(word in line.lower() for word in IGNORE_WORDS):
            continue
        if line not in clean_lines:
            clean_lines.append(line)
    return clean_lines


def send_discord(message: str) -> None:
    if not WEBHOOK_URL:
        print("[SKIP] No Discord webhook URL set.")
        return
    # Discord limits messages to 2,000 characters
    resp = requests.post(WEBHOOK_URL, json={"content": message[:1950]}, timeout=15)
    resp.raise_for_status()


def main() -> None:
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}

    for name, url in URLS:
        try:
            current_lines = fetch_lines(url)
            prev_lines = state.get(url)

            # First time running the new format (or old hash string format)
            if not isinstance(prev_lines, list):
                print(f"[BASELINE SAVED] {name} ({len(current_lines)} lines)")
                state[url] = current_lines
                continue

            added = [line for line in current_lines if line not in prev_lines]
            removed = [line for line in prev_lines if line not in current_lines]

            if added:
                print(f"[NEW CONTENT] {name}: +{len(added)} lines")
                bullets = "\n".join(f"• {line}" for line in added[:10])
                extra = f"\n*(...and {len(added) - 10} more new lines)*" if len(added) > 10 else ""
                send_discord(f"🚨 **New update on {name}**\n{url}\n\n{bullets}{extra}")
            elif removed:
                print(f"[REMOVED ONLY] {name}: -{len(removed)} lines (skipping alert)")
            else:
                print(f"[SAME] {name}")

            state[url] = current_lines
        except Exception as exc:
            print(f"[ERR] {name}: {exc}")

    STATE_FILE.write_text(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
