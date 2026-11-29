#!/usr/bin/env python3
"""Fetch a YouTube channel's video lists and captions (json3 + info.json) with yt-dlp.

Why web_embedded: this environment's IP is bot-blocked by YouTube for the normal
yt-dlp clients. The only recipe verified to return captions is
--extractor-args "youtube:player_client=web_embedded" combined with the sleeps
and retries below. Do not change the client without re-testing.

Fallback when web_embedded stops working: the Composio tool
SCRAPECREATORS_GET_YOUTUBE_VIDEO_TRANSCRIPT (1 credit per live lookup; pass
cache_max_age to get free cache hits).

Resumable: a download archive (<out>/raw/archive.txt) is used. Because yt-dlp
records an id in the archive even when no caption came back, ids still missing
captions are removed from the archive before each retry pass.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CAP_RECIPE = [
    "--skip-download", "--ignore-no-formats-error", "--no-abort-on-error",
    "--write-auto-subs", "--write-subs", "--sub-langs", "en-orig,en", "--sub-format", "json3",
    "--write-info-json", "--no-write-comments",
    "--extractor-args", "youtube:player_client=web_embedded",
    "--sleep-requests", "1", "--sleep-subtitles", "2", "--sleep-interval", "2",
    "--max-sleep-interval", "4", "--retries", "3",
    "--download-archive", "archive.txt", "--force-write-archive",
    "-o", "%(id)s.%(ext)s", "-a", "batch.txt",
]


def ytdlp_cmd():
    exe = shutil.which("yt-dlp")
    return [exe] if exe else [sys.executable, "-m", "yt_dlp"]


def channel_base(channel):
    if channel.startswith("http"):
        u = channel.split("?")[0].rstrip("/")
        return re.sub(r"/(videos|shorts|streams|playlists|featured|live)$", "", u)
    return "https://www.youtube.com/" + (channel if channel.startswith("@") else "@" + channel)


def list_flat(url, fmt, limit=None):
    cmd = ytdlp_cmd() + ["--flat-playlist", "--no-warnings", "--print", fmt]
    if limit:
        cmd += ["--playlist-end", str(limit)]
    r = subprocess.run(cmd + [url], capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if "|" in ln]
    if r.returncode != 0 and not lines:
        raise RuntimeError(f"yt-dlp listing failed (rc={r.returncode}) for {url}: {r.stderr.strip()[-200:]}")
    return lines


def write_atomic(path, text):
    """Write via temp file + os.replace so a failed run never clobbers good data."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def has_caps(raw, vid):
    return C.find_caption([raw], vid) is not None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--channel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tabs", default="videos,shorts,streams")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids-file")
    ap.add_argument("--passes", type=int, default=3)
    a = ap.parse_args(argv)

    base = channel_base(a.channel)
    lists = os.path.join(a.out, "lists")
    raw = os.path.join(a.out, "raw")
    os.makedirs(lists, exist_ok=True)
    os.makedirs(raw, exist_ok=True)
    fmt = "%(id)s|%(title)s|%(duration)s|%(view_count)s"

    listed, failures = [], []
    for tab in [t.strip() for t in a.tabs.split(",") if t.strip()]:
        try:
            lines = list_flat(f"{base}/{tab}", fmt, a.limit)
        except RuntimeError as e:
            failures.append(str(e))
            print(f"ERROR listing {tab}: {e}", file=sys.stderr)
            continue
        if not lines:
            failures.append(f"{tab}: empty listing; existing list kept")
            print(f"ERROR: {tab} listing empty; existing list kept", file=sys.stderr)
            continue
        write_atomic(os.path.join(lists, tab + ".txt"), "\n".join(lines) + "\n")
        listed += [ln.split("|", 1)[0] for ln in lines]
        print(f"listed {tab}: {len(lines)}")

    playlists = {}
    try:
        for ln in list_flat(f"{base}/playlists", "%(id)s|%(title)s"):
            rec = C.split_list_line(ln, 2)
            ids = [x.split("|", 1)[0] for x in list_flat(
                f"https://www.youtube.com/playlist?list={rec['id']}", "%(id)s|%(title)s")]
            playlists[rec["id"]] = {"title": rec["title"], "video_ids": ids}
    except RuntimeError as e:
        failures.append(str(e))
        print(f"ERROR listing playlists: {e}", file=sys.stderr)
        playlists = {}
    if playlists:
        write_atomic(os.path.join(lists, "playlists.json"), json.dumps(playlists, indent=1, ensure_ascii=False))
    else:
        print("note: no playlists listed; existing playlists.json (if any) kept")
    print(f"playlists: {len(playlists)}")

    targets = list(dict.fromkeys(listed))
    if a.ids_file:
        targets = [ln.strip().split("|")[0] for ln in open(a.ids_file, encoding="utf-8") if ln.strip()]
    missing = [v for v in targets if not has_caps(raw, v)]
    for n in range(1, a.passes + 1):
        if not missing:
            break
        arch = os.path.join(raw, "archive.txt")
        if os.path.exists(arch):
            drop = {f"youtube {v}" for v in missing}
            keep = [ln for ln in open(arch, encoding="utf-8").read().splitlines() if ln.strip() not in drop]
            with open(arch, "w", encoding="utf-8") as f:
                f.write("\n".join(keep) + ("\n" if keep else ""))
        with open(os.path.join(raw, "batch.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(f"https://www.youtube.com/watch?v={v}" for v in missing) + "\n")
        print(f"pass {n}: fetching {len(missing)} ids")
        subprocess.run(ytdlp_cmd() + CAP_RECIPE, cwd=raw)
        missing = [v for v in targets if not has_caps(raw, v)]

    print(f"SUMMARY listed={len(targets)} captions_fetched={len(targets) - len(missing)} missing={len(missing)}")
    if missing:
        print("missing ids: " + " ".join(missing))
    if failures:
        print("LISTING FAILURES: " + "; ".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
