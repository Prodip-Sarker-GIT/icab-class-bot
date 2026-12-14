#!/usr/bin/env python3
"""Read today's ICAB CMS class schedule.

Prodip's instruction: no fixed weekday. The bot checks the CMS website
schedule and joins at whatever time the website says, so schedule changes
are picked up automatically.

Env: CMS_REG, CMS_PASSWORD. Output (stdout, JSON):
{"classes": [{"subject": "...", "date": "2026-12-14", "start": "19:00",
              "end": "22:00", "join_url": "..."}]}
Exit 0 with empty list when no class today.
"""
import json, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

BASE = "https://cms.icab.org.bd"
TZ = ZoneInfo("Asia/Dhaka")


def login(session):
    reg, pw = os.environ.get("CMS_REG"), os.environ.get("CMS_PASSWORD")
    if not reg or not pw:
        print(json.dumps({"classes": [], "error": "CMS credentials missing"}))
        sys.exit(0)
    r = session.get(f"{BASE}/login", timeout=30)
    soup = BeautifulSoup(r.text, "html.parser")
    token = soup.find("input", {"name": "_token"})
    data = {"registration_no": reg, "password": pw}
    if token:
        data["_token"] = token.get("value", "")
    session.post(f"{BASE}/login", data=data, timeout=30)


def parse_schedule(html, today):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n")
    classes = []
    # Rows mentioning a subject + time range; join link from anchors.
    links = [a.get("href", "") for a in soup.find_all("a", href=True)
             if "teams" in a.get("href", "").lower() or "join" in a.get_text().lower()]
    for m in re.finditer(
        r"(Accounting|Business Law|Information Technology|Business,? Technology (?:and|&) Finance|BTF)"
        r"[^\n]*?(\d{1,2}:\d{2})\s*(?:AM|PM)?\s*[-–]\s*(\d{1,2}:\d{2})\s*(?:AM|PM)?",
        text, re.I):
        classes.append({
            "subject": m.group(1).title(),
            "date": today,
            "start": m.group(2),
            "end": m.group(3),
            "join_url": links[0] if links else "",
        })
    return classes


def main():
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0"
    try:
        login(session)
        for path in ["/student/class-schedule", "/class-schedule", "/student/dashboard"]:
            r = session.get(BASE + path, timeout=30)
            if r.ok and "class" in r.text.lower():
                classes = parse_schedule(r.text, today)
                if classes:
                    print(json.dumps({"classes": classes}))
                    return
        print(json.dumps({"classes": []}))
    except Exception as e:
        print(json.dumps({"classes": [], "error": str(e)}))


if __name__ == "__main__":
    main()
