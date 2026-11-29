"""Shared helpers for the creator-style-study toolkit (stdlib only)."""
import glob
import json
import os
import re

CURLY = {"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "}
TS_RE = re.compile(r"^\[(\d+:\d{2}(?::\d{2})?)\]\s*(.*)$")
TAG_RE = re.compile(r"\[[^\]\n]{1,40}\]")


def straighten(s):
    for k, v in CURLY.items():
        s = s.replace(k, v)
    return s


def norm_tokens(text):
    """Lowercase, straighten quotes, drop [tags], drop apostrophes, strip punctuation."""
    s = straighten(TAG_RE.sub(" ", text)).lower().replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", s).split()


def fmt_ts(sec):
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_ts(ts):
    parts = [int(p) for p in ts.split(":")]
    sec = 0
    for p in parts:
        sec = sec * 60 + p
    return sec


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", straighten(s).lower()).strip("-")
    return s or "uncategorized"


def split_list_line(line, fields):
    """id|title|duration|views (title may contain '|'). Returns dict."""
    line = line.rstrip("\n")
    if not line.strip():
        return None
    if fields == 2:
        vid, _, title = line.partition("|")
        return {"id": vid.strip(), "title": title.strip()}
    vid, _, rest = line.partition("|")
    parts = rest.rsplit("|", 2)
    if len(parts) == 3:
        title, dur, views = parts
    else:
        title, dur, views = rest, "", ""
    return {"id": vid.strip(), "title": title.strip(), "duration": to_num(dur), "views": to_num(views)}


def to_num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return [ln for ln in f.read().splitlines() if ln.strip()]


def load_lists(d):
    """Auto-detect layout. Returns (videos: {id: {...,tab}}, playlists: {pid: {title, video_ids}})."""
    videos, playlists = {}, {}
    new = os.path.isdir(os.path.join(d, "lists"))
    if new:
        base = os.path.join(d, "lists")
        files = {os.path.basename(p)[:-4]: p for p in glob.glob(os.path.join(base, "*.txt"))}
        pj = os.path.join(base, "playlists.json")
        if os.path.exists(pj):
            with open(pj, encoding="utf-8") as f:
                playlists = json.load(f)
    else:
        files = {}
        for p in glob.glob(os.path.join(d, "list_*.txt")):
            files[os.path.basename(p)[5:-4]] = p
    if not [t for t in files if t != "playlists"]:
        raise ValueError(f"no list files found in {d} (expected lists/<tab>.txt or list_<tab>.txt)")
    for tab in sorted(files, key=lambda t: (t != "videos", t)):
        if tab == "playlists":
            continue
        for ln in read_lines(files[tab]):
            rec = split_list_line(ln, 4)
            if rec and rec["id"] not in videos:
                rec["tab"] = tab
                videos[rec["id"]] = rec
    if not new and "playlists" in files:
        for ln in read_lines(files["playlists"]):
            rec = split_list_line(ln, 2)
            members = []
            mp = os.path.join(d, "playlists", rec["id"] + ".txt")
            if os.path.exists(mp):
                members = [split_list_line(x, 2)["id"] for x in read_lines(mp)]
            playlists[rec["id"]] = {"title": rec["title"], "video_ids": members}
    return videos, playlists


def _info_has_manual_en(d, vid):
    try:
        with open(os.path.join(d, vid + ".info.json"), encoding="utf-8") as f:
            subs = json.load(f).get("subtitles") or {}
    except (OSError, ValueError):
        return False
    return "en" in subs


def _word_count(path):
    try:
        return sum(len(t.split()) for _, _, t in read_json3(path))
    except ValueError:
        return 0


def find_caption(raw_dirs, vid):
    """Prefer en-orig, then en, then any <id>.*.json3.

    Exception: when info.json lists a manual "en" track and it has at least
    0.8x the words of the en-orig ASR track, the manual (punctuated) track wins.
    """
    for d in raw_dirs:
        orig = os.path.join(d, f"{vid}.en-orig.json3")
        en = os.path.join(d, f"{vid}.en.json3")
        if os.path.exists(orig) and os.path.exists(en) and _info_has_manual_en(d, vid):
            if _word_count(en) >= 0.8 * _word_count(orig):
                return en
        for p in (orig, en):
            if os.path.exists(p):
                return p
        others = sorted(glob.glob(os.path.join(glob.escape(d), glob.escape(vid) + ".*.json3")))
        if others:
            return others[0]
    return None


def read_json3(path):
    """Return list of (start_s, end_s, text) events, skipping empty ones."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = " ".join("".join(s.get("utf8", "") for s in segs).split())
        if not text:
            continue
        st = ev.get("tStartMs", 0) / 1000.0
        out.append((st, st + ev.get("dDurationMs", 0) / 1000.0, text))
    out.sort(key=lambda e: e[0])
    return out


def read_corpus_file(path):
    """Return (header dict, [(start_s, text)] paragraphs)."""
    header, paras = {}, []
    in_body = False
    with open(path, encoding="utf-8") as f:
        for ln in f.read().splitlines():
            if not in_body:
                if ln.strip() == "---":
                    in_body = True
                elif ": " in ln:
                    k, _, v = ln.partition(": ")
                    header[k.strip()] = v.strip()
                continue
            m = TS_RE.match(ln)
            if m:
                paras.append((parse_ts(m.group(1)), m.group(2)))
            elif ln.strip() and paras:
                paras[-1] = (paras[-1][0], paras[-1][1] + " " + ln.strip())
    return header, paras


def iter_corpus(corpus):
    for p in sorted(glob.glob(os.path.join(corpus, "*", "*.txt"))):
        header, paras = read_corpus_file(p)
        if header.get("id"):
            yield p, header, paras
