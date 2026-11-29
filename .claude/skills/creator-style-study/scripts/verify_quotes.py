#!/usr/bin/env python3
"""Verify that quotes appear in the corpus transcripts (exact, near, missing)."""
import argparse
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

MD_RE = re.compile(r'^\s*>\s*["“](.+)["”]\s*(?:[—–-]+\s*([A-Za-z0-9_-]+)(?:\s*@\s*(\d+:\d{2}(?::\d{2})?))?)?\s*$')
NEAR = 0.85


QUOTE_CHARS = ('"', "\u201c", "\u201d")
TS_TOLERANCE_S = 30


def load_quotes_ex(path):
    """Return (quotes, unparsed). unparsed = blockquote lines with a quoted string that fail to parse."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith(".json"):
        return [{"video_id": q.get("video_id"), "quote": q["quote"]} for q in json.loads(text)], []
    out, bad = [], []
    for n, ln in enumerate(text.splitlines(), 1):
        m = MD_RE.match(ln)
        if m:
            out.append({"video_id": m.group(2), "quote": m.group(1), "timestamp": m.group(3)})
        elif ln.lstrip().startswith(">") and any(c in ln for c in QUOTE_CHARS):
            bad.append({"line": n, "text": ln.strip()})
    return out, bad


def load_quotes(path):
    return load_quotes_ex(path)[0]


def best_window(q, toks):
    """Best fuzzy match of q in toks. Returns (score, start, end); score = matched tokens / len(q).

    Windows of n..1.4n tokens are tried so removed stutters/repeats do not hurt.
    """
    n = len(q)
    if not n or not toks:
        return 0.0, 0, 0
    wmax = min(len(toks), max(n, int(n * 1.4 + 0.999)))
    qs = set(q)
    pre = [0]
    for t in toks:
        pre.append(pre[-1] + (t in qs))
    cands = sorted(((pre[i + wmax] - pre[i], i) for i in range(len(toks) - wmax + 1)), reverse=True)[:100]
    best = (0.0, 0, 0)
    for hits, i in cands:
        if hits == 0:
            break
        for w in range(min(n, wmax), wmax + 1):
            sm = difflib.SequenceMatcher(None, q, toks[i:i + w], autojunk=False)
            matched = sum(b.size for b in sm.get_matching_blocks())
            score = matched / n
            if score > best[0]:
                best = (score, i, i + w)
    return best


def load_docs(corpus):
    docs = {}
    for _, h, paras in C.iter_corpus(corpus):
        toks, starts, ends = [], [], []
        for k, (st, t) in enumerate(paras):
            pt = C.norm_tokens(t)
            toks += pt
            nxt = paras[k + 1][0] if k + 1 < len(paras) else st
            starts += [st] * len(pt)
            ends += [nxt] * len(pt)
        docs[h["id"]] = (toks, starts, ends)
    return docs


def find_exact(qt, toks):
    n = len(qt)
    return [i for i in range(len(toks) - n + 1) if toks[i:i + n] == qt] if n else []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--quotes", required=True)
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    docs = load_docs(a.corpus)
    quotes, unparsed = load_quotes_ex(a.quotes)
    if not quotes and not unparsed:
        print("error: no quotes loaded from " + a.quotes, file=sys.stderr)
        return 2
    results, missing = [], 0
    for u in unparsed:
        print(f"UNPARSED line {u['line']}: {u['text'][:80]}")
    for q in quotes:
        qt = C.norm_tokens(q["quote"])
        vid = q.get("video_id")
        pool = {vid: docs[vid]} if vid in docs else ({} if vid else docs)
        claimed = C.parse_ts(q["timestamp"]) if q.get("timestamp") else None
        res = {"video_id": vid, "quote": q["quote"], "timestamp": q.get("timestamp")}
        hits = [(v, i) for v, d in pool.items() for i in find_exact(qt, d[0])]
        if hits:
            def dist(h):
                if claimed is None:
                    return 0
                st, en = pool[h[0]][1][h[1]], pool[h[0]][2][h[1]]
                return max(st - claimed, claimed - en, 0)
            v, i = min(hits, key=dist)
            res.update(status="exact", ratio=1.0, matched_in=sorted({h[0] for h in hits}),
                       matched_text=" ".join(qt))
        else:
            best, bv, bi, be = 0.0, None, 0, 0
            for v, d in pool.items():
                r, i, e = best_window(qt, d[0])
                if r > best:
                    best, bv, bi, be = r, v, i, e
            res.update(status="near" if best >= NEAR else "missing", ratio=round(best, 3),
                       matched_in=[bv] if bv else [])
            if bv and res["status"] == "near":
                res["matched_text"] = " ".join(pool[bv][0][bi:be])
            v, i = bv, bi
        if v is not None and res["status"] != "missing":
            st, en = pool[v][1][i], pool[v][2][i]
            res["found_timestamp"] = C.fmt_ts(st)
            if claimed is not None and max(st - claimed, claimed - en, 0) > TS_TOLERANCE_S:
                res["timestamp_mismatch"] = True
        missing += res["status"] == "missing"
        results.append(res)
        flag = " TS-MISMATCH(found @ %s)" % res["found_timestamp"] if res.get("timestamp_mismatch") else ""
        print(f"{res['status'].upper():8} {res['ratio']:.2f} {','.join(res['matched_in'][:3])} @ {res.get('found_timestamp', '-')}{flag} | {q['quote'][:70]}")
        if res["status"] == "near":
            print(f"         found: {res['matched_text'][:100]}")
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            json.dump(results + [{"status": "unparsed", **u} for u in unparsed], f, indent=1, ensure_ascii=False)
    return 1 if (missing or unparsed) else 0


if __name__ == "__main__":
    sys.exit(main())
