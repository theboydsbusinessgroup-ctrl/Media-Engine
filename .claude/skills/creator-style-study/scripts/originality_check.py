#!/usr/bin/env python3
"""Find word n-grams a draft shares with corpus transcripts, and banned phrases."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


STOPS = set("""a an the and or but if so of to in on at by for with from as is are was were be been am it its this
that these those i me my we us our you your he she they them his her their there here then than not no do does did
have has had will would can could should just like what which who whom how when where why going gonna""".split())


def content_words(text):
    return sum(w not in STOPS for w in text.split())


def shared_runs(draft, docs, n):
    """docs: {id: tokens}. Returns [{start, end, text, sources}] maximal runs."""
    idx = {}
    for vid, toks in docs.items():
        for i in range(len(toks) - n + 1):
            idx.setdefault(tuple(toks[i:i + n]), set()).add(vid)
    hits = {}
    for i in range(len(draft) - n + 1):
        src = idx.get(tuple(draft[i:i + n]))
        if src:
            hits[i] = src
    runs, cur = [], None
    for i in sorted(hits):
        if cur and i == cur["last"] + 1:
            cur["last"] = i
            cur["sources"] |= hits[i]
        else:
            if cur:
                runs.append(cur)
            cur = {"first": i, "last": i, "sources": set(hits[i])}
    if cur:
        runs.append(cur)
    runs = [r for r in runs if content_words(" ".join(draft[r["first"]:r["last"] + n])) >= 2]
    return [{"start": r["first"], "end": r["last"] + n, "length": r["last"] + n - r["first"],
             "text": " ".join(draft[r["first"]:r["last"] + n]), "sources": sorted(r["sources"])} for r in runs]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--max-shared", type=int, default=0)
    ap.add_argument("--banned")
    a = ap.parse_args(argv)
    docs = {h["id"]: C.norm_tokens(" ".join(t for _, t in paras)) for _, h, paras in C.iter_corpus(a.corpus)}
    if not docs:
        print(f"error: no corpus documents loaded from {a.corpus}", file=sys.stderr)
        return 2
    print(f"corpus: {len(docs)} documents, {sum(len(t) for t in docs.values())} words")
    with open(a.draft, encoding="utf-8") as f:
        raw = f.read()
    runs = shared_runs(C.norm_tokens(raw), docs, a.n)
    banned_hits = []
    if a.banned:
        low = " " + " ".join(C.norm_tokens(raw)) + " "
        for ln in open(a.banned, encoding="utf-8").read().splitlines():
            ph = ln.strip()
            pt = C.norm_tokens(ph) if ph and not ph.startswith("#") else []
            if pt and " " + " ".join(pt) + " " in low:
                banned_hits.append(ph)
    print(f"shared runs (>= {a.n} words): {len(runs)}")
    for r in runs:
        print(f"  [{r['length']} words] \"{r['text']}\"  <- {', '.join(r['sources'])}")
    print(f"banned phrases found: {len(banned_hits)}")
    for b in banned_hits:
        print(f"  {b}")
    return 1 if len(runs) > a.max_shared or banned_hits else 0


if __name__ == "__main__":
    sys.exit(main())
