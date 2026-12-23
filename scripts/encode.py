#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# TITAN ENCODER - runner گیت‌هاب اکشنز
# هر جاب فقط یک کیفیت را انکود می‌کند. ورودی‌ها از client_payload ورکر می‌آیند.

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

WORK = Path("work")
FONTS = WORK / "fonts"
VIDEO_EXT = {".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".webm"}


def log(msg):
    print(msg, flush=True)


def report(status, progress, message=""):
    base = os.environ.get("WORKER_URL", "").rstrip("/")
    job = os.environ.get("JOB_ID", "")
    if not base or not job:
        return
    body = json.dumps({
        "job_id": job,
        "status": status,
        "progress": int(max(0, min(100, progress))),
        "message": str(message)[:400],
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/gh-callback",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-worker-secret": os.environ.get("WORKER_SECRET", ""),
        },
    )
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as exc:
        log("گزارش پیشرفت نرفت: %s" % exc)


def die(msg):
    log("خطا: " + msg)
    report("failed", 0, msg)
    sys.exit(1)


def run(cmd, **kw):
    log("$ " + " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], **kw)


def ffprobe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
        capture_output=True, text=True).stdout
    try:
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return 0.0


def download_torrent(magnet):
    WORK.mkdir(exist_ok=True)
    cmd = [
        "aria2c", magnet,
        "--dir", str(WORK),
        "--seed-time=0",
        "--bt-stop-timeout=600",
        "--max-connection-per-server=16",
        "--split=16",
        "--file-allocation=none",
        "--summary-interval=60",
        "--console-log-level=warn",
        "--bt-tracker-connect-timeout=15",
    ]
    res = run(cmd)
    if res.returncode != 0:
        log("aria2 با کد %s تموم شد، ادامه می‌دیم." % res.returncode)


def pick_video():
    best, size = None, -1
    for p in WORK.rglob("*"):
        if p.is_file() and p.suffix.lower() in VIDEO_EXT and p.stat().st_size > size:
            best, size = p, p.stat().st_size
    if not best:
        die("هیچ فایل ویدیویی توی تورنت پیدا نشد.")
    log("ویدیوی انتخاب‌شده: %s (%.1f MB)" % (best.name, size / 1048576))
    return best


def download_subtitle(file_id, name):
    token = os.environ.get("BOT_TOKEN", "")
    if not file_id or not token:
        return None
    api = "https://api.telegram.org/bot%s/" % token
    try:
        with urllib.request.urlopen(api + "getFile?file_id=" + file_id, timeout=30) as r:
            info = json.loads(r.read().decode())
        remote = info["result"]["file_path"]
        ext = Path(name or remote).suffix or ".ass"
        dest = WORK / ("subtitle" + ext)
        with urllib.request.urlopen(api.replace("/bot", "/file/bot") + remote, timeout=120) as r:
            dest.write_bytes(r.read())
        log("زیرنویس ذخیره شد: %s" % dest)
        return dest
    except Exception as exc:
        log("زیرنویس دانلود نشد: %s" % exc)
        return None


def extract_fonts(video):
    FONTS.mkdir(parents=True, exist_ok=True)
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", str(video)],
        capture_output=True, text=True).stdout
    streams = []
    try:
        for s in json.loads(out).get("streams", []):
            if s.get("codec_type") == "attachment":
                streams.append(s)
    except Exception:
        pass
    if not streams:
        log("فونتی داخل فایل نیست.")
        return 0
    args = ["mkvextract", "attachments", str(video)]
    for i, s in enumerate(streams, start=1):
        fname = (s.get("tags") or {}).get("filename") or ("font%d.ttf" % i)
        args.append("%d:%s" % (i, str(FONTS / fname)))
    res = run(args, capture_output=True, text=True)
    if res.returncode != 0:
        log("استخراج فونت با خطا: %s" % (res.stderr or "")[:300])
    n = len([p for p in FONTS.glob("*") if p.is_file()])
    log("تعداد فونت استخراج‌شده: %d" % n)
    return n


def encode(video, sub, quality, fmt):
    height = {"1080": 1080, "720": 720, "480": 480}.get(str(quality), 720)
    vf = []
    if sub:
        vf.append("ass=%s" % sub.name)
    vf.append("scale=-2:%d" % height)
    vf = ",".join(vf)

    if fmt == "mkv":
        out = WORK / ("out_%sp.mkv" % quality)
        cmd = ["ffmpeg", "-y", "-i", str(video.resolve()), "-vf", vf,
               "-c:v", "libx265", "-preset", "medium", "-crf", "22",
               "-pix_fmt", "yuv420p10le",
               "-x265-params", "profile=main10:aq-mode=3",
               "-c:a", "copy", "-c:s", "copy",
               "-map", "0:v:0", "-map", "0:a?", "-map", "0:s?",
               "-progress", "pipe:1", "-nostats", str(out)]
    else:
        out = WORK / ("out_%sp.mp4" % quality)
        cmd = ["ffmpeg", "-y", "-i", str(video.resolve()), "-vf", vf,
               "-c:v", "libx264", "-preset", "medium", "-crf", "21",
               "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
               "-movflags", "+faststart",
               "-c:a", "aac", "-b:a", "128k", "-ac", "2",
               "-map", "0:v:0", "-map", "0:a:0",
               "-progress", "pipe:1", "-nostats", str(out)]

    total = ffprobe_duration(video) or 1.0
    log("$ " + " ".join(cmd))
    proc = subprocess.Popen(cmd, cwd=str(WORK), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    last = 0
    for line in proc.stdout:
        line = line.strip()
        m = re.match(r"out_time_ms=(\d+)", line)
        if m:
            sec = int(m.group(1)) / 1000000.0
            pct = min(88, int(sec / total * 88))
            if pct >= last + 5:
                last = pct
                report("running", pct, "انکود %sp %s" % (quality, fmt))
        elif line.startswith("progress=end"):
            break
    proc.wait()
    if proc.returncode != 0 or not out.exists():
        die("ffmpeg شکست خورد (کد %s)" % proc.returncode)
    log("خروجی آماده شد: %s (%.1f MB)" % (out.name, out.stat().st_size / 1048576))
    return out


def upload(path, caption, dest):
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    api_id = os.environ.get("TELEGRAM_API_ID", "")
    api_hash = os.environ.get("TELEGRAM_API_HASH", "")
    session = os.environ.get("TELEGRAM_SESSION", "")
    if not (api_id and api_hash and session):
        die("سکرت‌های تلگرام برای آپلود تنظیم نشده.")

    async def go():
        client = TelegramClient(StringSession(session), int(api_id), api_hash)
        await client.connect()
        if not await client.is_user_authorized():
            die("سشن تلگرام معتبر نیست. TELEGRAM_SESSION را دوباره بساز.")
        try:
            target = int(dest)
        except Exception:
            target = dest

        async def prog(sent, total):
            pct = 90 + int(sent / max(total, 1) * 9)
            report("running", pct, "آپلود %s" % path.name)

        await client.send_file(target, str(path), caption=caption[:1000],
                               supports_streaming=True, progress_callback=prog)
        await client.disconnect()

    asyncio.run(go())
    log("آپلود شد: %s" % path.name)


def main():
    quality = os.environ.get("QUALITY", "")
    try:
        qualities = [str(q) for q in json.loads(os.environ.get("QUALITIES", "[]") or "[]")]
    except Exception:
        qualities = []
    if quality not in qualities:
        log("کیفیت %s درخواست نشده، رد می‌شه." % quality)
        return

    try:
        formats = [str(f) for f in json.loads(os.environ.get("FORMATS", "[]") or "[]")]
    except Exception:
        formats = []
    if "both" in formats:
        formats = ["mkv", "mp4"]
    if not formats:
        formats = ["mkv"]

    magnet = os.environ.get("MAGNET", "")
    if not magnet:
        die("مگنت خالی است.")

    report("running", 2, "شروع %sp" % quality)
    download_torrent(magnet)
    report("running", 20, "دانلود تمام شد")

    video = pick_video()
    sub = download_subtitle(os.environ.get("SUB_FILE_ID", ""), os.environ.get("SUB_NAME", ""))
    extract_fonts(video)

    caption = os.environ.get("CAPTION", "")
    dest = os.environ.get("DEST_CHAT", "")
    if not dest:
        die("مقصد ارسال خالی است.")

    for fmt in formats:
        out = encode(video, sub, quality, fmt)
        report("running", 90, "آپلود %s" % fmt)
        upload(out, caption, dest)
        try:
            out.unlink()
        except Exception:
            pass

    shutil.rmtree(FONTS, ignore_errors=True)
    report("done", 100, "تمام شد")
    log("همه‌چیز تمام شد.")


if __name__ == "__main__":
    main()
