"""Versiondle scraper — fills in missing data from the Genshin Impact wiki.

Fetches posterUrl, abyssF12, name, releaseDate, and events.
Preserves manually curated fields (region, new5Stars, all5Stars) from the root file.

Usage:
  pip install cloudscraper beautifulsoup4
  python scrape.py
"""

import json, re, sys, time, random
from datetime import datetime, timezone
from pathlib import Path

try:
    import cloudscraper
    from bs4 import BeautifulSoup, Tag
except ImportError:
    print("Missing deps - run: pip install cloudscraper beautifulsoup4")
    sys.exit(1)

WIKI       = "https://genshin-impact.fandom.com"
ROOT_FILE  = Path(__file__).parent / "versions.json"
DATA_FILE  = Path(__file__).parent / "data" / "versions.json"
DELAY      = 1.5
SCRAPER    = cloudscraper.create_scraper()

ABYSS_DATES = [
    "2021-01-01","2021-01-16","2021-02-01","2021-02-16",
    "2021-03-01","2021-03-16","2021-04-01","2021-04-16",
    "2021-05-01","2021-05-16","2021-06-01","2021-06-16",
    "2021-07-01","2021-07-16","2021-08-01","2021-08-16",
    "2021-09-01","2021-09-16","2021-10-01","2021-10-16",
    "2021-11-01","2021-11-16","2021-12-01","2021-12-16",
    "2022-01-01","2022-01-16","2022-02-01","2022-02-16",
    "2022-03-01","2022-03-16","2022-04-01","2022-04-16",
    "2022-05-01","2022-05-16","2022-06-01","2022-06-16",
    "2022-07-01","2022-07-16","2022-08-01","2022-08-16",
    "2022-09-01","2022-09-16","2022-10-01","2022-10-16",
    "2022-11-01","2022-11-16","2022-12-01","2022-12-16",
    "2023-01-01","2023-01-16","2023-02-01","2023-02-16",
    "2023-03-01","2023-03-16","2023-04-01","2023-04-16",
    "2023-05-01","2023-05-16","2023-06-01","2023-06-16",
    "2023-07-01","2023-07-16","2023-08-01","2023-08-16",
    "2023-09-01","2023-09-16","2023-10-01","2023-10-16",
    "2023-11-01","2023-11-16","2023-12-01","2023-12-16",
    "2024-01-01","2024-01-16","2024-02-01","2024-02-16",
    "2024-03-01","2024-03-16","2024-04-01","2024-04-16",
    "2024-05-01","2024-05-16","2024-06-01","2024-06-16",
    "2024-07-01","2024-07-16","2024-08-01","2024-08-16",
    "2024-09-01","2024-09-16","2024-10-01","2024-10-16",
    "2024-11-01","2024-11-16","2024-12-01","2024-12-16",
    "2025-01-01","2025-01-16","2025-02-01","2025-02-16",
    "2025-03-01","2025-03-16","2025-04-01","2025-04-16",
    "2025-05-01","2025-05-16","2025-06-01","2025-06-16",
    "2025-07-01","2025-07-16","2025-08-01","2025-08-16",
    "2025-09-01","2025-09-16",
]

# Events to exclude from "New Events" section
EXCLUDE_EVENTS = {"Ley Line Overflow", "Ley Line Sprout", "Overflowing Ley Line", "Overflowing Ley Line Outcrop"}
QUEST_KEYWORDS = ["Act ", "Chapter ", "Quest", "Story", "Archon", "World Quest", "Commission"]


def get(url):
    try:
        resp = SCRAPER.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        time.sleep(DELAY)
        return BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  [WARN] Failed to fetch {url}: {e}")
        return None


def parse_release_date(text):
    m = re.search(r"([A-Za-z]+ \d{1,2}, \d{4})", text)
    if not m: return None
    try: return datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError: return None


def clean(name):
    return re.sub(r"[\u00ad\u200b\u200c\u200d\ufeff]", "", name).strip()


def is_event_like(text):
    """Check if a link text sounds like an event (not a quest, not excluded)."""
    t = clean(text)
    if not t or len(t) < 4: return False
    if any(q in t for q in QUEST_KEYWORDS): return False
    if t in EXCLUDE_EVENTS: return False
    return True


def scrape_events_from_page(version):
    """Scrape the version page and pick 2 random events from the 'New Events' section,
    excluding Ley Line Overflow and quest-like entries."""
    url = f"{WIKI}/wiki/Version/{version}"
    print(f"  Scraping events from: {url}")
    soup = get(url)
    if not soup: return None

    all_links = []

    # Find the "New Events" (or "New Content") heading
    for heading in soup.find_all(["h2", "h3", "span"]):
        text = heading.get_text(strip=True)
        if re.search(r"New\s*(Events|Contents?)", text, re.I):
            # Collect links from sibling elements until next heading of same or higher level
            tag_name = heading.name  # h2 or h3
            level = int(tag_name[1])  # 2 or 3
            el = heading.find_next_sibling()
            while el and not (el.name and el.name.startswith("h") and int(el.name[1]) <= level):
                if isinstance(el, Tag):
                    for a in el.find_all("a", href=True):
                        href = a.get("href", "")
                        txt = a.get_text(strip=True)
                        if (href.startswith("/wiki/")
                            and txt and len(txt) > 2
                            and not any(x in href for x in ["File:", "Category:", "Template:", "Special:"])):
                            if is_event_like(txt):
                                all_links.append(txt)
                el = el.find_next_sibling()
            break  # Found the section, stop looking

    # Deduplicate while preserving order
    seen = set()
    unique_events = []
    for e in all_links:
        if e not in seen:
            seen.add(e)
            unique_events.append(e)

    print(f"    Found {len(unique_events)} events: {unique_events}")

    if len(unique_events) < 2:
        return None

    # Pick 2 random events (not always the same two)
    random.shuffle(unique_events)
    return unique_events[:2]


def scrape_version_page(version):
    url = f"{WIKI}/wiki/Version/{version}"
    print(f"  Scraping version page: {url}")
    soup = get(url)
    if not soup: return {}

    data = {}
    infobox = soup.find("aside", class_=re.compile(r"portable.infobox", re.I))
    if not infobox:
        for aside in soup.find_all("aside"):
            if aside.get("class") and any("infobox" in c.lower() for c in aside.get("class", [])):
                infobox = aside; break

    if infobox:
        secondary = infobox.find("h2", class_=re.compile(r"pi-secondary-font"))
        if secondary:
            name = secondary.get_text(strip=True)
            if name and name != f"Version {version}":
                data["name"] = name
        date_el = infobox.find("div", {"data-source": "date"})
        if date_el:
            val = date_el.find("div", class_="pi-data-value")
            if val:
                parsed = parse_release_date(val.get_text())
                if parsed: data["releaseDate"] = parsed
        for fig in infobox.find_all("figure"):
            a = fig.find("a")
            if a and a.get("href") and "Splashscreen" in a["href"]:
                data["posterUrl"] = a["href"]; break

    return data


def scrape_abyss(version):
    for date in ABYSS_DATES:
        url = f"{WIKI}/wiki/Spiral_Abyss/Floors/{date}"
        soup = get(url)
        if not soup: continue
        if version not in soup.get_text(): continue

        f12 = soup.find(id="Floor_12")
        if not f12:
            for el in soup.find_all(["h2","h3","span"], string=re.compile(r"Floor\s*12", re.I)):
                f12 = el; break
        if not f12: continue

        enemies, seen = [], set()
        for el in f12.find_all_next():
            if el.name == "a":
                h = el.get("href",""); n = clean(el.get_text(strip=True))
                if (h.startswith("/wiki/") and n and 3<len(n)<50 and n not in seen
                    and not any(x in h for x in ["File:","Category:","Spiral_Abyss"])):
                    enemies.append(n); seen.add(n)
            if el.name in ["h2","h3"] and el != f12:
                if re.search(r"Floor\s*13", el.get_text(), re.I): break
        if enemies:
            print(f"    Found abyss data from {date}: {enemies[:6]}")
            return enemies[:6]
    return None


def get_wiki_versions():
    soup = get(f"{WIKI}/wiki/Version")
    if not soup: return []
    vs = set()
    for a in soup.find_all("a", href=re.compile(r"^/wiki/Version/\d+\.\d+$")):
        m = re.search(r"/wiki/Version/(\d+\.\d+)$", a["href"])
        if m: vs.add(m.group(1))
    return sorted(vs, key=lambda x: [int(n) for n in x.split(".")])


def main():
    print("=== Versiondle Scraper ===\n")

    # Load root (manually curated) and data (previously scraped) files
    with open(ROOT_FILE, encoding="utf-8") as f:
        root_db = json.load(f)
    root_by_ver = {v["version"]: v for v in root_db["versions"]}

    if DATA_FILE.exists():
        with open(DATA_FILE, encoding="utf-8") as f:
            data_db = json.load(f)
    else:
        data_db = {"versions": []}
    data_by_ver = {v["version"]: v for v in data_db["versions"]}

    changed = False

    # Check for new versions from wiki
    wiki_versions = get_wiki_versions()
    if wiki_versions:
        for ver in wiki_versions:
            if ver not in data_by_ver and ver not in root_by_ver:
                print(f"[NEW] Version {ver} found -- adding skeleton entry")
                skeleton = {
                    "version": ver, "name": None, "releaseDate": None,
                    "region": None, "new5Stars": None, "all5Stars": None,
                    "banner4Stars": None, "abyssF12": None, "posterUrl": None,
                    "events": None,
                }
                data_db["versions"].append(skeleton)
                data_by_ver[ver] = skeleton
                changed = True

    # Scrape missing fields
    for entry in data_db["versions"]:
        ver = entry["version"]

        # Scrape version page for poster, name, releaseDate
        needs_page = any(not entry.get(f) for f in ["posterUrl", "name"])
        if needs_page:
            print(f"\n[FILL] Scraping version page for {ver} ...")
            scraped = scrape_version_page(ver)
            for field in ["name", "releaseDate", "posterUrl"]:
                if scraped.get(field) and not entry.get(field):
                    entry[field] = scraped[field]
                    changed = True
                    print(f"  * {field}: {str(scraped[field])[:80]}")

        # Scrape events (replaces old banner4Stars)
        if not entry.get("events"):
            print(f"\n[EVENTS] Scraping events for {ver} ...")
            events = scrape_events_from_page(ver)
            if events:
                entry["events"] = events
                changed = True
                print(f"  * events: {events}")
            else:
                print(f"  - No events found for {ver}")

        if not entry.get("abyssF12"):
            print(f"\n[ABYSS] Scraping Floor 12 data for {ver} ...")
            abyss = scrape_abyss(ver)
            if abyss:
                entry["abyssF12"] = abyss
                changed = True
                print(f"  * abyssF12: {abyss}")
            else:
                print(f"  - No abyss floor data found for {ver}")

    # Merge with manually curated fields from root file (never overwrite those)
    root_fields = ["region", "new5Stars", "all5Stars", "name", "releaseDate"]
    for entry in data_db["versions"]:
        r = root_by_ver.get(entry["version"], {})
        for f in root_fields:
            if r.get(f) and not entry.get(f):
                entry[f] = r[f]

    if changed:
        data_db["versions"].sort(key=lambda x: [int(n) for n in x["version"].split(".")])
        data_db["lastUpdated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data_db, f, indent=2, ensure_ascii=False)
        print(f"\n* {DATA_FILE.name} updated ({len(data_db['versions'])} versions)")
    else:
        print("\n* No changes needed")


if __name__ == "__main__":
    main()
