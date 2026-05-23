"""Versiondle events scraper — fills only the 'events' field for each version.

Reads data/versions.json, scrapes each version's wiki page for the
'New Events' section, picks 2 random events (excluding Ley Line Overflow
and quest-like entries), and writes back only the events field.

Usage:
  pip install cloudscraper beautifulsoup4
  python scrape_events.py
"""

import json, re, sys, time, random
from pathlib import Path

try:
    import cloudscraper
    from bs4 import BeautifulSoup, Tag, NavigableString
except ImportError:
    print("Missing deps — run: pip install cloudscraper beautifulsoup4")
    sys.exit(1)

WIKI = "https://genshin-impact.fandom.com"
DATA_FILE = Path(__file__).parent / "data" / "versions.json"
DELAY = 1.5
SCRAPER = cloudscraper.create_scraper(browser={
    'browser': 'chrome',
    'platform': 'windows',
    'mobile': False,
    'desktop': True,
})
SCRAPER.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
})

EXCLUDE_EVENTS = {
    "Ley Line Overflow", "Ley Line Sprout",
    "Overflowing Ley Line", "Overflowing Ley Line Outcrop",
    "Marvelous Merchandise", "Overflowing Mastery",
}
QUEST_KEYWORDS = [
    "Act ", "Chapter ", "Quest", "Story", "Archon",
    "World Quest", "Commission", "Interlude",
]
SKIP_HREF_PREFIXES = ["File:", "Category:", "Template:", "Special:", "Help:"]


def fetch(url):
    try:
        resp = SCRAPER.get(url, timeout=30)
        resp.raise_for_status()
        time.sleep(DELAY)
        return BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  [WARN] Failed: {e}")
        return None


def is_event(name, href=""):
    t = name.strip()
    if not t or len(t) < 4:
        return False
    if t in EXCLUDE_EVENTS:
        return False
    if any(kw.lower() in t.lower() for kw in QUEST_KEYWORDS):
        return False
    if any(href.startswith("/wiki/" + p) for p in SKIP_HREF_PREFIXES):
        return False
    return True


def scrape_events(version):
    url = f"{WIKI}/wiki/Version/{version}"
    print(f"  Fetching {url}")
    soup = fetch(url)
    if not soup:
        return None

    events = set()

    # Structure: <dl><dt>New Events</dt></dl> → <ul> → <li> → <a>
    dt = soup.find("dt", string=re.compile(r"New\s*Events?", re.I))
    if dt:
        dl = dt.parent
        ul = dl.find_next_sibling("ul")
        if ul:
            for a in ul.find_all("a", href=True):
                txt = a.get_text(strip=True)
                href = a.get("href", "")
                if is_event(txt, href):
                    events.add(txt)

    if not events:
        for heading in soup.find_all(["h2", "h3", "span"]):
            text = heading.get_text(strip=True)
            if re.search(r"New\s*(Events|Contents?)", text, re.I):
                tag_name = heading.name
                level = int(tag_name[1]) if tag_name[1].isdigit() else 3
                el = heading.find_next_sibling()
                while el and not (el.name and el.name.startswith("h") and int(el.name[1]) <= level):
                    if isinstance(el, Tag):
                        for a in el.find_all("a", href=True):
                            txt = a.get_text(strip=True)
                            href = a.get("href", "")
                            if is_event(txt, href):
                                events.add(txt)
                    el = el.find_next_sibling()
                break

    result = sorted(events)
    print(f"    Found {len(result)} events: {result}")

    if len(result) < 2:
        return None

    random.shuffle(result)
    return result[:2]


def main():
    print("=== Versiondle Events Scraper ===\n")

    if not DATA_FILE.exists():
        print(f"ERROR: {DATA_FILE} not found. Run the main scraper first.")
        sys.exit(1)

    # Warm up — visit main page first to get cookies
    print("Warming up (main page)...")
    try:
        SCRAPER.get(f"{WIKI}/wiki/Version", timeout=30)
        time.sleep(2)
    except Exception as e:
        print(f"  Warm-up failed: {e}")

    with open(DATA_FILE, encoding="utf-8") as f:
        data = json.load(f)

    changed = False

    for entry in data["versions"]:
        ver = entry["version"]
        if entry.get("events") is not None:
            if isinstance(entry["events"], list) and len(entry["events"]) > 0:
                print(f"  [SKIP] {ver} — events already populated: {entry['events']}")
                continue

        print(f"\n  [SCRAPE] {ver}")
        ev = scrape_events(ver)
        if ev:
            entry["events"] = ev
            changed = True
            print(f"    -> events: {ev}")
        else:
            print(f"    -> No events found")

    if changed:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"\n✓ {DATA_FILE.name} updated ({len(data['versions'])} versions)")
    else:
        print("\n✓ No changes needed")


if __name__ == "__main__":
    main()
