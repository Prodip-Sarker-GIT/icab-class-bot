#!/usr/bin/env python3
"""Read ICAB CMS class schedule (today + tomorrow).

Prodip's instruction: no fixed weekday. The bot checks the CMS website
schedule daily and joins at whatever time the website says.

Real CMS page (verified 14 Dec 2026 on Prodip's screen):
  https://cms.icab.org.bd/student/class-schedule
  Card layout: "DEC 14 MON" / "07:00 PM - 10:00 PM" / Online / Scheduled /
  "Accounting" / instructor / "Join Online" button (no href,
  activates 10 mins before start).

Env: CMS_REG, CMS_PASSWORD. Output JSON:
{"classes": [{"subject": "Accounting", "date": "2026-12-14",
              "start": "19:00", "end": "22:00", "join_url": ""}],
 "login_ok": true}
"""
import json, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

BASE = "https://cms.icab.org.bd"
TZ = ZoneInfo("Asia/Dhaka")
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
     "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
SUBJECTS = ["Accounting", "Business Law", "Information Technology",
            "Business, Technology and Finance",
            "Business Technology and Finance", "BTF"]


def login(session):
    reg, pw = os.environ.get("CMS_REG"), os.environ.get("CMS_PASSWORD")
    if not reg or not pw:
        return False
    r = session.get(f"{BASE}/login", timeout=30)
    soup = BeautifulSoup(r.text, "html.parser")
    token = soup.find("input", {"name": "_token"})
    data = {"registration_no": reg, "password": pw}
    if token:
        data["_token"] = token.get("value", "")
    r = session.post(f"{BASE}/login", data=data, timeout=30)
    return "login" not in r.url.lower()


def to24(hh, mm, ampm):
    hh = int(hh) % 12
    if ampm and ampm.upper() == "PM":
        hh += 12
    return f"{hh:02d}:{int(mm):02d}"


def parse_schedule(html, today, tomorrow):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    classes = []
    # Card pattern in visible order: DEC 14 MON / 07:00 PM - 10:00 PM /
    # ... / Accounting / instructor
    joined = "\n".join(lines)
    pat = re.compile(
        r"(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+(\d{1,2})\s+"
        r"(?:MON|TUE|WED|THU|FRI|SAT|SUN)\s*\n"
        r"(\d{1,2}):(\d{2})\s*(AM|PM)\s*[-–]\s*(\d{1,2}):(\d{2})\s*(AM|PM)"
        r"(?:[^\n]*\n){0,4}?\s*(" + "|".join(map(re.escape, SUBJECTS)) + r")\b",
        re.I)
    year = today.year
    for m in pat.finditer(joined):
        month = MONTHS[m.group(1).upper()]
        day = int(m.group(2))
        # Year rollover guard (Dec card seen in Jan and vice versa)
        y = year
        if month == 12 and today.month == 1:
            y = year - 1
        elif month == 1 and today.month == 12:
            y = year + 1
        date = f"{y:04d}-{month:02d}-{day:02d}"
        if date not in (today.strftime("%Y-%m-%d"),
                        tomorrow.strftime("%Y-%m-%d")):
            continue
        subject = m.group(9).title()
        if subject == "Btf":
            subject = "BTF"
        classes.append({
            "subject": subject,
            "date": date,
            "start": to24(m.group(3), m.group(4), m.group(5)),
            "end": to24(m.group(6), m.group(7), m.group(8)),
            "join_url": "",
        })
    # De-duplicate
    seen, out = set(), []
    for c in classes:
        k = (c["subject"], c["date"], c["start"])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def main():
    now = datetime.now(TZ)
    today, tomorrow = now.date(), now.date() + timedelta(days=1)
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0"
    try:
        ok = login(session)
        r = session.get(f"{BASE}/student/class-schedule", timeout=30)
        classes = parse_schedule(r.text, today, tomorrow) if r.ok else []
        print(json.dumps({"classes": classes, "login_ok": ok,
                          "schedule_status": r.status_code}))
    except Exception as e:
        print(json.dumps({"classes": [], "error": str(e)}))


if __name__ == "__main__":
    main()
