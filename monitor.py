import json
import os
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

# --- CONFIG ---
URLS = [
    "https://residenewyork.com",
    "https://elhrerentals.com",
    "https://www.sjpproperties.com",
    "https://www.nychdc.com",
]
STATE_FILE = "state.json"
WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# Words to skip so we don't alert on navigation menus or footers
IGNORE_TEXT = {
    "home", "about", "contact", "login", "sign in", "register",
    "privacy policy", "terms", "faq", "menu", "skip to content"
}


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def extract_listings(url):
    """Returns a dict of { 'Listing Text': 'https://full-exact-url' }"""
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    items = {}
    for a in soup.find_all("a", href=True):
        text = " ".join(a.get_text().split())
        href = a["href"].strip()

        # Skip empty, tiny, or non-page links (anchors, mailto, phone, JS)
        if len(text) < 4 or text.lower() in IGNORE_TEXT:
            continue
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        full_url = urljoin(url, href)
        items[text] = full_url

    return items


def send_discord_alert(site_url, new_items):
    lines = []
    for text, link in list(new_items.items())[:10]:  # Cap at 10 per alert
        lines.append(f"• [{text}]({link})")

    payload = {
        "embeds": [
            {
                "title": "🚨 New NYC Listing Detected",
                "description": "\n".join(lines),
                "color": 0x0C2340,  # Midnight navy (Yankees vibe)
                "footer": {"text": f"Source: {site_url}"},
            }
        ]
    }
    resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    resp.raise_for_status()


def main():
    old_state = load_state()
    new_state = {}
    changed = False

    for url in URLS:
        try:
            current_items = extract_listings(url)
            new_state[url] = list(current_items.keys())

            # First run for this site: save baseline silently
            if url not in old_state:
                print(f"[BASELINE SAVED] {url} ({len(current_items)} links)")
                changed = True
                continue

            old_set = set(old_state[url])
            new_items = {
                text: link
                for text, link in current_items.items()
                if text not in old_set
            }

            if new_items:
                print(f"[NEW] {url} -> {len(new_items)} new item(s)")
                send_discord_alert(url, new_items)
                changed = True
            else:
                print(f"[SAME] {url}")

        except Exception as e:
            print(f"[ERROR] {url}: {e}")
            if url in old_state:
                new_state[url] = old_state[url]

    if changed or not os.path.exists(STATE_FILE):
        save_state(new_state)


if __name__ == "__main__":
    main()
