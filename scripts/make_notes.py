#!/usr/bin/env python3
"""Make class notes from the recording and save beside the video.

Pipeline: extract audio -> 30-min chunks -> Gemini transcribes + summarises
each chunk in simple Bangla -> combined notes file out/notes.md, uploaded
to the same Drive subject folder as the recording.
Env: GEMINI_API_KEY, SUBJECT, CLASS_DATE. No key -> skip quietly.
"""
import os, subprocess, sys
from pathlib import Path

OUT = Path("out")
VIDEO = OUT / "class.mp4"


def main():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or not VIDEO.exists():
        print("notes skipped: no GEMINI_API_KEY or no recording")
        return 0
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO),
                    "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k",
                    str(OUT / "audio.mp3")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(OUT / "audio.mp3"),
                    "-f", "segment", "-segment_time", "1800", "-c", "copy",
                    str(OUT / "chunk-%02d.mp3")], check=True)
    chunks = sorted(OUT.glob("chunk-*.mp3"))
    subject = os.environ.get("SUBJECT", "Class")
    date = os.environ.get("CLASS_DATE", "")
    parts = [f"# {subject} Class Notes — {date}\n"]
    import requests
    for i, chunk in enumerate(chunks, 1):
        up = requests.post(
            f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={key}",
            headers={"X-Goog-Upload-Protocol": "raw",
                     "Content-Type": "audio/mpeg"},
            data=chunk.read_bytes(), timeout=300)
        up.raise_for_status()
        uri = up.json()["file"]["uri"]
        prompt = (
            "এই class recording-এর অংশটা শুনে সহজ বাংলায় notes বানাও: "
            "১) মূল topic, ২) sir যা যা বুঝিয়েছেন point আকারে, "
            "৩) উদাহরণ/অঙ্ক থাকলে সেটা, ৪) exam-এর জন্য গুরুত্বপূর্ণ কথা। "
            "English technical term English-এই রাখো। কিছু বাদ দিয়ো না।")
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={key}",
            json={"contents": [{"parts": [
                {"file_data": {"mime_type": "audio/mpeg", "file_uri": uri}},
                {"text": prompt}]}]}, timeout=600)
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        parts.append(f"\n## অংশ {i}\n\n{text}\n")
    (OUT / "notes.md").write_text("\n".join(parts), encoding="utf-8")
    print(f"notes written from {len(chunks)} chunks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
