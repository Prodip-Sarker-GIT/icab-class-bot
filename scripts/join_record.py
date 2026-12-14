#!/usr/bin/env python3
"""Join Teams class in headless Xvfb Chrome and record screen+audio with ffmpeg.

Runs on GitHub Actions. Meeting URL from MEETING_URL env, or fetched from
ICAB CMS using CMS_REG/CMS_PASSWORD secrets. Mic/camera OFF, no interaction,
never Teams built-in Record. Output: out/class.mp4 (verified before exit).
"""
import os, subprocess, sys, time
from pathlib import Path

OUT = Path("out"); OUT.mkdir(exist_ok=True)
DURATION = int(os.environ.get("RECORD_SECONDS", str(3 * 3600 + 900)))


def notify(message, status=None):
    url, secret = os.environ.get("NOTIFY_URL"), os.environ.get("NOTIFY_SECRET")
    if not url or not secret:
        return
    import json, urllib.request
    body = {"message": message}
    if status:
        body["status"] = status
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-notify-secret": secret})
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print("notify failed:", e)


def main():
    join_at = os.environ.get("JOIN_AT", "").strip()  # "HH:MM" Asia/Dhaka
    if join_at:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Asia/Dhaka"))
        hh, mm = map(int, join_at.split(":"))
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        wait = (target - now).total_seconds()
        if wait > 0:
            print(f"waiting {wait:.0f}s until {join_at} Dhaka")
            time.sleep(wait)
    url = os.environ.get("MEETING_URL", "").strip()
    if not url:
        print("MEETING_URL empty; CMS fetch not configured in this run")
        notify("⚠️ Meeting link paini — CMS theke link ana jayni.")
        return 1

    env = dict(os.environ, DISPLAY=":99")
    subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1920x1080x24", "-ac"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    subprocess.run(["pulseaudio", "--start", "--exit-idle-time=-1"], env=env)
    subprocess.run(["pactl", "load-module", "module-null-sink",
                    "sink_name=class_sink", "rate=48000"], env=env)
    subprocess.run(["pactl", "set-default-sink", "class_sink"], env=env)

    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "x11grab", "-video_size", "1920x1080", "-framerate", "24", "-i", ":99",
         "-f", "pulse", "-ac", "2", "-ar", "48000", "-i", "class_sink.monitor",
         "-t", str(DURATION), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
         str(OUT / "class.mp4")], env=env)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, args=[
            "--no-sandbox", "--window-size=1920,1080",
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        deadline = time.time() + 300
        joined = False
        while time.time() < deadline:
            page.wait_for_timeout(5000)
            try:
                txt = page.evaluate("() => document.body.innerText.slice(0,900)")
            except Exception:
                txt = ""
            low = txt.lower()
            if "continue on this browser" in low:
                page.get_by_text("Continue on this browser").first.click(timeout=5000)
                continue
            if "type your name" in low:
                loc = page.locator("input[placeholder*='name' i]")
                if loc.count() and loc.first.is_visible():
                    loc.first.fill("Prodip Sarker")
                for label in ["Turn camera off", "Mute mic"]:
                    try:
                        b = page.get_by_role("button", name=label)
                        if b.count() and b.first.is_visible():
                            b.first.click(timeout=3000)
                    except Exception:
                        pass
                page.get_by_role("button", name="Join now").first.click(timeout=5000)
                continue
            if "someone will let you in" in low:
                notify("⏳ Lobby-te achi, admit-er opekkhay.", "Lobby")
                continue
            if "leave" in low:
                joined = True
                notify("✅ Class-e dhukechi, recording cholche.", "Recording")
                break
        if not joined:
            notify("⚠️ Class-e dhukte parini (lobby/loading).", "Blocked")
        # stay until recording duration ends or meeting ends
        end = time.time() + DURATION
        while time.time() < end:
            page.wait_for_timeout(30000)
            try:
                txt = page.evaluate("() => document.body.innerText.slice(0,400)")
            except Exception:
                break
            if "you left" in txt.lower() or "meeting has ended" in txt.lower():
                break
        browser.close()
    ff.terminate()
    try:
        ff.wait(timeout=30)
    except Exception:
        ff.kill()
    f = OUT / "class.mp4"
    ok = f.exists() and f.stat().st_size > 1_000_000
    print("output ok:", ok, f.stat().st_size if f.exists() else 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
