#!/usr/bin/env python3
"""Pack corpus transcripts into close-read batches (reads <corpus>/manifest.json)."""
import argparse
import json
import os
import sys


def load_manifest(corpus):
    path = os.path.join(corpus, "manifest.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("videos", [])
    return data if isinstance(data, list) else []


def rel_path(corpus, p):
    if os.path.isabs(p):
        r = os.path.relpath(p, corpus)
        if not r.startswith(".."):
            return r.replace(os.sep, "/")
    return p.replace(os.sep, "/")


def sheet_done(beats, vid):
    f = os.path.join(beats, vid + ".md")
    if not os.path.isfile(f):
        return False
    with open(f, encoding="utf-8", errors="replace") as fh:
        return any(line.startswith("COUNTS:") for line in fh)


def csv(s):
    return {x.strip() for x in (s or "").split(",") if x.strip()}


def select(videos, corpus, series, exclude, beats):
    rows = []
    for v in videos:
        if not v.get("has_transcript") or not v.get("path"):
            continue
        rel = rel_path(corpus, v["path"])
        names = {str(v.get("series") or ""), os.path.dirname(rel)}
        if series and not (names & series):
            continue
        if exclude and (names & exclude):
            continue
        if beats and sheet_done(beats, v["id"]):
            continue
        rows.append((str(v.get("series") or ""), str(v.get("upload_date") or ""), int(v.get("words") or 0), rel))
    rows.sort(key=lambda r: (r[0], r[1], r[3]))
    return rows


def pack(rows, max_words, max_videos):
    batches, cur, words = [], [], 0
    for _, _, w, rel in rows:
        if cur and (words + w > max_words or len(cur) >= max_videos):
            batches.append((cur, words))
            cur, words = [], 0
        cur.append(rel)
        words += w
    if cur:
        batches.append((cur, words))
    return batches


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--series")
    ap.add_argument("--exclude-series")
    ap.add_argument("--max-words", type=int, default=22000)
    ap.add_argument("--max-videos", type=int, default=20)
    ap.add_argument("--mode", choices=["episode", "short", "live"], default="episode")
    ap.add_argument("--prefix", default="batch")
    ap.add_argument("--beats")
    a = ap.parse_args(argv)

    videos = load_manifest(a.corpus)
    if videos is None:
        print("error: manifest.json not found in " + a.corpus, file=sys.stderr)
        return 1
    rows = select(videos, a.corpus, csv(a.series), csv(a.exclude_series), a.beats)
    if not rows:
        print("error: nothing left to batch (no matching videos with transcripts and unfinished sheets)", file=sys.stderr)
        return 1
    words_by_rel = {r[3]: r[2] for r in rows}
    out = []
    for i, (paths, words) in enumerate(pack(rows, a.max_words, a.max_videos), 1):
        name = "%s-%02d" % (a.prefix, i)
        out.append({"b": name, "mode": a.mode, "paths": paths})
        print("%s  videos=%d  words=%d" % (name, len(paths), sum(words_by_rel[p] for p in paths)))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
