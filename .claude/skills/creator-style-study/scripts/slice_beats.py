#!/usr/bin/env python3
"""Slice per-video beat sheets into one file per section, plus index tables.

Beat sheets follow the fixed template in ../references/beat-sheet-template.md
(one markdown file per video). Analysts who study one dimension of a creator's
style (science, history, humour, structure) should read the slice for that
dimension instead of every beat sheet.

usage: slice_beats.py --beats <dir> --out <dir>

Writes into <out>:
  <section>.md      every video's content for that section, under a per-video heading
  index.tsv         one row per video: metadata, opening type, counts, close
  beat_types.tsv    one row per video: beat count, type sequence, seconds per type
  quotes.json       [{"video_id", "quote", "timestamp"}] ready for verify_quotes.py
  summary.md        per-series aggregates (counts, opening types, time share by beat type)
"""
import argparse
import csv
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

SECTIONS = [
    "PREMISE", "OPENING", "THESIS", "BEATS", "SCIENCE", "HISTORY", "TANGENTS",
    "HUMOR AND PERSONA", "TEACHING MOVES", "BUSINESS", "CLOSE", "QUOTES", "COUNTS",
    "UNSCRIPTED VS SCRIPTED",
]
SECTION_RE = re.compile(
    r"^(%s)(\s*\[[^\]]*\])?\s*:\s*(.*)$" % "|".join(re.escape(s) for s in SECTIONS)
)
TITLE_RE = re.compile(r"^#\s+(.*)\s+\(([^()\s]+)\)\s*$")
TS = r"(\d+:\d\d(?::\d\d)?)"
BEAT_RE = re.compile(r"^-\s*\[" + TS + r"\s*[-–—]\s*" + TS + r"\]\s*([A-Z][A-Z/\- ]*?)\s*\|")
QUOTE_RE = re.compile(r'^>\s*["“](.+)["”]\s*[—–-]+\s*(\S+)\s*(?:@\s*([\d:]+))?')
COUNT_RE = re.compile(r"([A-Za-z][\w-]*)\s*[=~]\s*~?\s*([\d:]+)")


def seconds(ts):
    parts = [int(p) for p in ts.split(":")]
    total = 0
    for p in parts:
        total = total * 60 + p
    return total


def parse(path):
    video = {"id": os.path.splitext(os.path.basename(path))[0], "title": "", "meta": {}, "sections": {}}
    current = None
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            title = TITLE_RE.match(line)
            if title and not video["title"]:
                video["title"], video["id"] = title.group(1).strip(), title.group(2)
                continue
            if line.startswith("SERIES:"):
                for field in line.split("|"):
                    if ":" in field:
                        key, value = field.split(":", 1)
                        video["meta"][key.strip().upper()] = value.strip()
                continue
            head = SECTION_RE.match(line)
            if head:
                current = head.group(1)
                first = ((head.group(2) or "").strip() + " " + head.group(3).strip()).strip()
                video["sections"][current] = [first] if first else []
                continue
            if current is not None:
                video["sections"][current].append(line)
    for name, lines in video["sections"].items():
        while lines and not lines[-1].strip():
            lines.pop()
    return video


def slug(name):
    return name.lower().replace(" ", "-")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--beats", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    files = sorted(f for f in os.listdir(args.beats) if f.endswith(".md"))
    if not files:
        print("no beat sheets found in %s" % args.beats, file=sys.stderr)
        return 1
    os.makedirs(args.out, exist_ok=True)
    videos = [parse(os.path.join(args.beats, f)) for f in files]
    videos.sort(key=lambda v: (v["meta"].get("SERIES", ""), v["meta"].get("DATE", ""), v["id"]))

    for name in SECTIONS:
        with open(os.path.join(args.out, slug(name) + ".md"), "w", encoding="utf-8") as out:
            out.write("# %s: all videos\n" % name)
            for v in videos:
                body = v["sections"].get(name)
                if not body:
                    continue
                out.write("\n## %s | %s | %s | %s\n" % (
                    v["id"], v["meta"].get("SERIES", "?"), v["meta"].get("LENGTH", "?"), v["title"]))
                out.write("\n".join(body) + "\n")

    quotes, index_rows, type_rows = [], [], []
    per_series = defaultdict(list)
    for v in videos:
        sec = v["sections"]
        counts = dict(COUNT_RE.findall(" ".join(sec.get("COUNTS", []))))
        opening = " ".join(sec.get("OPENING", []))
        opening_type = re.search(r"type\s*=\s*([^|]+)", opening)
        for line in sec.get("QUOTES", []):
            hit = QUOTE_RE.match(line.strip())
            if hit:
                quotes.append({"video_id": hit.group(2), "quote": hit.group(1), "timestamp": hit.group(3) or ""})
        sequence, per_type = [], Counter()
        for line in sec.get("BEATS", []):
            beat = BEAT_RE.match(line.strip())
            if beat:
                kind = beat.group(3).strip()
                sequence.append(kind)
                per_type[kind] += max(0, seconds(beat.group(2)) - seconds(beat.group(1)))
        row = {
            "id": v["id"], "series": v["meta"].get("SERIES", ""), "date": v["meta"].get("DATE", ""),
            "length": v["meta"].get("LENGTH", ""), "words": v["meta"].get("WORDS", ""),
            "wpm": v["meta"].get("WPM", ""), "title": v["title"],
            "opening_type": opening_type.group(1).strip() if opening_type else "",
            "science": counts.get("science", ""), "history": counts.get("history", ""),
            "tangents": counts.get("tangents", ""), "jokes": counts.get("jokes", ""),
            "questions": counts.get("direct-questions-to-viewer", ""),
            "first_cook": counts.get("minutes-before-first-cooking-action", ""),
            "close": " ".join(sec.get("CLOSE", []))[:160],
            "quotes": sum(1 for q in quotes if q["video_id"] == v["id"]),
        }
        index_rows.append(row)
        type_rows.append({
            "id": v["id"], "series": row["series"], "beats": len(sequence),
            "sequence": ">".join(sequence),
            "seconds_by_type": json.dumps(dict(per_type.most_common())),
        })
        per_series[row["series"]].append((row, per_type))

    for name, rows in (("index.tsv", index_rows), ("beat_types.tsv", type_rows)):
        with open(os.path.join(args.out, name), "w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()), delimiter="\t")
            writer.writeheader()
            writer.writerows(rows)
    with open(os.path.join(args.out, "quotes.json"), "w", encoding="utf-8") as out:
        json.dump(quotes, out, indent=1, ensure_ascii=False)

    def mean(values):
        nums = [float(x) for x in values if str(x).replace(".", "", 1).isdigit()]
        return "%.1f" % statistics.mean(nums) if nums else "-"

    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as out:
        out.write("# Beat sheet summary\n\n%d videos, %d quotes\n\n" % (len(videos), len(quotes)))
        out.write("| series | videos | science | history | tangents | jokes | questions | median first cook |\n")
        out.write("|---|---|---|---|---|---|---|---|\n")
        for series, items in sorted(per_series.items()):
            rows = [r for r, _ in items]
            firsts = sorted(seconds(r["first_cook"]) for r in rows if re.fullmatch(r"[\d:]+", r["first_cook"] or "") and ":" in r["first_cook"])
            median = "%d:%02d" % divmod(firsts[len(firsts) // 2], 60) if firsts else "-"
            out.write("| %s | %d | %s | %s | %s | %s | %s | %s |\n" % (
                series, len(rows), mean(r["science"] for r in rows), mean(r["history"] for r in rows),
                mean(r["tangents"] for r in rows), mean(r["jokes"] for r in rows),
                mean(r["questions"] for r in rows), median))
        out.write("\n## Opening types by series\n\n")
        for series, items in sorted(per_series.items()):
            kinds = Counter((r["opening_type"] or "unstated").split(":")[0].strip().lower() for r, _ in items)
            out.write("- %s: %s\n" % (series, ", ".join("%s x%d" % kv for kv in kinds.most_common())))
        out.write("\n## Share of running time by beat type, per series\n\n")
        for series, items in sorted(per_series.items()):
            total = Counter()
            for _, per_type in items:
                total.update(per_type)
            whole = sum(total.values()) or 1
            out.write("- %s: %s\n" % (series, ", ".join(
                "%s %d%%" % (kind, round(100 * secs / whole)) for kind, secs in total.most_common(12))))
    print("videos: %d; quotes: %d; sections written: %d" % (len(videos), len(quotes), len(SECTIONS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
