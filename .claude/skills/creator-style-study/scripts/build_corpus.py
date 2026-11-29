#!/usr/bin/env python3
"""Build a readable transcript corpus + manifest from json3 captions and list files."""
import argparse
import csv
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

GAP_S = 2.0
MAX_WORDS = 70


def paragraphs(events):
    paras, cur, start, last_end, words = [], [], None, None, 0
    for st, en, text in events:
        if cur and ((last_end is not None and st - last_end > GAP_S) or words > MAX_WORDS):
            paras.append((start, " ".join(cur)))
            cur, words = [], 0
        if not cur:
            start = st
        cur.append(text)
        words += len(text.split())
        last_end = max(en, last_end or en)
    if cur:
        paras.append((start, " ".join(cur)))
    return paras


def load_rules(path):
    if not path:
        return [], []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data, []
    return data.get("rules", []), data.get("playlist_priority", [])


def assign_series(title, vid, tab, playlists, rules, priority):
    for r in rules:
        if re.search(r["title_regex"], title):
            return r["series"]
    mine = [(pid, p["title"]) for pid, p in playlists.items() if vid in p.get("video_ids", [])]
    if mine:
        def rank(x):
            for i, key in enumerate(priority):
                if key in (x[0], x[1]):
                    return i
            return len(priority)
        mine = sorted(mine, key=rank)  # stable: original order breaks ties
        return mine[0][1]
    return tab


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", action="append", required=True)
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--series-rules")
    a = ap.parse_args(argv)

    try:
        videos, playlists = C.load_lists(a.lists)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rules, priority = load_rules(a.series_rules)
    for d in a.raw:
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json3"):
                    vid = fn.split(".")[0]
                    videos.setdefault(vid, {"id": vid, "title": "", "tab": "unlisted"})
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for vid, rec in videos.items():
        info = {}
        for d in a.raw:
            p = os.path.join(d, vid + ".info.json")
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    info = json.load(f)
                break
        title = info.get("title") or rec.get("title") or vid
        dur = info.get("duration") or rec.get("duration")
        views = info.get("view_count") if info.get("view_count") is not None else rec.get("views")
        likes = info.get("like_count")
        tab = rec.get("tab", "videos")
        series = assign_series(title, vid, tab, playlists, rules, priority)
        pls = [p["title"] for p in playlists.values() if vid in p.get("video_ids", [])]
        cap = C.find_caption(a.raw, vid)
        words, wpm, path = 0, None, ""
        paras = []
        if cap:
            try:
                paras = paragraphs(C.read_json3(cap))
            except ValueError as e:
                print(f"warning: skipping unreadable caption {cap}: {e}", file=sys.stderr)
        if paras:
            words = sum(len(t.split()) for _, t in paras)
            wpm = round(words / (dur / 60.0), 1) if dur else None
            sdir = os.path.join(a.out, C.slugify(series))
            os.makedirs(sdir, exist_ok=True)
            for old in glob.glob(os.path.join(glob.escape(a.out), "*", glob.escape(vid) + ".txt")):
                os.remove(old)
            path = os.path.join(sdir, vid + ".txt")
            head = [
                f"title: {title}", f"id: {vid}", f"url: https://www.youtube.com/watch?v={vid}",
                f"upload_date: {info.get('upload_date') or ''}", f"duration_s: {dur if dur is not None else ''}",
                f"views: {views if views is not None else ''}", f"likes: {likes if likes is not None else ''}",
                f"series: {series}", f"tab: {tab}", f"words: {words}", f"wpm: {wpm if wpm is not None else ''}",
                "---", "",
            ]
            body = [f"[{C.fmt_ts(s)}] {t}" for s, t in paras]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(head) + "\n\n".join(body) + "\n")
        rows.append({
            "id": vid, "title": title, "url": f"https://www.youtube.com/watch?v={vid}",
            "upload_date": info.get("upload_date") or "", "duration_s": dur, "views": views, "likes": likes,
            "series": series, "tab": tab, "playlists": pls, "words": words, "wpm": wpm,
            "has_transcript": bool(paras), "path": path,
            "description": (info.get("description") or "")[:500],
        })
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)
    with open(os.path.join(a.out, "manifest.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["id"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "playlists": ";".join(r["playlists"])})
    n_t = sum(r["has_transcript"] for r in rows)
    print(f"manifest rows: {len(rows)}; with transcript: {n_t}; without: {len(rows) - n_t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
