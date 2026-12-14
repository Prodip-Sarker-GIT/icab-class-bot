#!/usr/bin/env python3
"""Read ICAB CMS class schedule (today + tomorrow) via real browser login.

Verified flow (14 Dec 2026, Prodip + live page):
- https://cms.icab.org.bd/auth/login -> "Login with ICAB IIS"
- https://authiis.icab.org.bd/login -> User Type: Student (default),
  "Mobile / Reg No." + Password, "Log In". Nothing else asked.
- Schedule: https://cms.icab.org.bd/student/class-schedule
  Card: "DEC 14 MON" / "07:00 PM - 10:00 PM" / Online / Scheduled /
  "Accounting" / instructor / "Join Online" (activates 10 min before).

Env: CMS_REG, CMS_PASSWORD. Output JSON with classes + login_ok.
"""
import json, os, re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

TZ = ZoneInfo("Asia/Dhaka")
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
     "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
SUBJECTS = ["Accounting", "Business Law", "Information Technology",
            "Business, Technology and Finance",
            "Business Technology and Finance", "BTF"]


def to24(hh, mm, ampm):
    hh = int(hh) % 12
    if ampm and ampm.upper() == "PM":
        hh += 12
    return f"{hh:02d}:{int(mm):02d}"


def parse_schedule(text, today, tomorrow):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = "\n".join(lines)
    pat = re.compile(
        r"(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+(\d{1,2})\s+"
        r"(?:MON|TUE|WED|THU|FRI|SAT|SUN)\s*\n"
        r"(\d{1,2}):(\d{2})\s*(AM|PM)\s*[-–]\s*(\d{1,2}):(\d{2})\s*(AM|PM)"
        r"(?:[^\n]*\n){0,4}?\s*(" + "|".join(map(re.escape, SUBJECTS)) + r")\b",
        re.I)
    classes = []
    for m in pat.finditer(joined):
        month, day = MONTHS[m.group(1).upper()], int(m.group(2))
        y = today.year
        if month == 12 and today.month == 1:
            y -= 1
        elif month == 1 and today.month == 12:
            y += 1
        date = f"{y:04d}-{month:02d}-{day:02d}"
        if date not in (today.strftime("%Y-%m-%d"),
                        tomorrow.strftime("%Y-%m-%d")):
            continue
        subject = m.group(9).title()
        classes.append({
            "subject": "BTF" if subject == "Btf" else subject,
            "date": date,
            "start": to24(m.group(3), m.group(4), m.group(5)),
            "end": to24(m.group(6), m.group(7), m.group(8)),
            "join_url": "",
        })
    seen, out = set(), []
    for c in classes:
        k = (c["subject"], c["date"], c["start"])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def main():
    reg, pw = os.environ.get("CMS_REG"), os.environ.get("CMS_PASSWORD")
    now = datetime.now(TZ)
    today, tomorrow = now.date(), now.date() + timedelta(days=1)
    if not reg or not pw:
        print(json.dumps({"classes": [], "login_ok": False,
                          "error": "CMS credentials missing"}))
        return
    login_ok, classes, err, debug = False, [], "", ""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto("https://cms.icab.org.bd/auth/login",
                      wait_until="networkidle", timeout=60000)
            btn = page.get_by_text("Login with ICAB IIS")
            if btn.count():
                with page.expect_navigation(timeout=60000):
                    btn.first.click()
                page.wait_for_load_state("networkidle", timeout=60000)
            page.wait_for_timeout(3000)
            # Student radio is default; click if present to be safe.
            # Force Student user type (default may differ in bot browser)
            try:
                page.get_by_text("Student", exact=True).first.click(timeout=5000)
            except Exception:
                pass
            page.wait_for_timeout(1000)
            reg_field = page.locator(
                "input[placeholder*='registration' i], "
                "input[placeholder*='mobile' i], input[type='text']").first
            reg_field.wait_for(state="visible", timeout=30000)
            reg_field.fill(reg)
            page.locator("input[type='password']").first.fill(pw)
            page.get_by_role("button", name=re.compile(r"log in", re.I)
                             ).first.click()
            page.wait_for_load_state("networkidle", timeout=60000)
            page.wait_for_timeout(3000)
            debug = "after-submit: " + page.url + " | " + page.inner_text("body")[:250].replace("\n", " ")
            page.goto("https://cms.icab.org.bd/student/class-schedule",
                      wait_until="networkidle", timeout=60000)
            text = page.inner_text("body")
            debug += " || schedule: " + page.url + " | " + text[:200].replace("\n", " ")
            login_ok = "class-schedule" in page.url and \
                "Log In" not in text[:200]
            classes = parse_schedule(text, today, tomorrow)
            browser.close()
    except Exception as e:
        err = (str(e)[:200] + " | url=" + page.url + " | " + page.inner_text("body")[:200].replace("\n", " ")) if "page" in dir() else str(e)[:300]
    out = {"classes": classes, "login_ok": login_ok, "debug": debug}
    if err:
        out["error"] = err
    print(json.dumps(out))


if __name__ == "__main__":
    main()
