#!/usr/bin/env python3
"""Style metrics over a corpus built by build_corpus.py."""
import argparse
import bisect
import json
import os
import re
import statistics
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)*")
SECOND = {"you", "your", "you're", "yours", "you'll", "you've", "you'd", "yourself"}
FIRST_SG = {"i", "me", "my", "i'm", "i've", "i'll", "i'd", "myself", "mine"}
FIRST_PL = {"we", "us", "our", "let's", "we're", "we've", "we'll", "ours"}
NUMW = r"(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|ninety|hundred|half|quarter|a)"
UNITS = (r"(?:degrees?|fahrenheit|celsius|grams?|kilograms?|ounces?|pounds?|cups?|tablespoons?|teaspoons?|"
         r"quarts?|pints?|gallons?|liters?|litres?|milliliters?|inch(?:es)?|minutes?|hours?|seconds?|percent|"
         r"psi|calories|tbsp|tsp)")
NUM_UNIT_RE = re.compile(r"\b" + NUMW + r"\s+" + UNITS + r"\b|\b\d+\s*(?:°|%)")
YEAR_RE = re.compile(r"\b(?:1[5-9]\d\d|20[0-2]\d)\b")
STOP = set("""a an the and or but if so of to in on at by for with from as is are was were be been am it its this that
these those i me my we us our you your he she they them his her their there here then than not no do does did have has had
will would can could should just like what which who whom how when where why all some any one about up out into over
very really got get go going gonna im ive thats youre dont it's i'm uh um yeah okay oh well now too also more most""".split())


def tokens_of(text):
    return TOKEN_RE.findall(C.straighten(C.TAG_RE.sub(" ", text)).lower())


def compile_lexicon(terms):
    alts = []
    for t in terms:
        ws = [re.escape(w) for w in t.lower().split()]
        ws[-1] += r"(?:s|es|ed|d|ing)?"
        alts.append(r"\s+".join(ws))
    return re.compile(r"(?<![\w'])(?:" + "|".join(alts) + r")(?![\w'])")


def analyze(header, paras, lex_re):
    toks, para_of = [], []
    for i, (_, t) in enumerate(paras):
        pt = tokens_of(t)
        toks += pt
        para_of += [i] * len(pt)
    n = len(toks)
    clean = " ".join(C.TAG_RE.sub(" ", t) for _, t in paras)
    clean = " ".join(clean.split())
    joined = " ".join(toks)
    raw_lower = C.straighten(clean).lower()
    starts, pos = [], 0
    for w in toks:
        starts.append(pos)
        pos += len(w) + 1
    counts = {"second_person": sum(w in SECOND for w in toks),
              "first_person_singular": sum(w in FIRST_SG for w in toks),
              "first_person_plural": sum(w in FIRST_PL for w in toks),
              "year_mentions": len(YEAR_RE.findall(joined)),
              "numbers_units": len(NUM_UNIT_RE.findall(raw_lower))}
    timeline, first_ts, match_idx = {}, None, {}
    for cat, rx in lex_re.items():
        idxs = [bisect.bisect_right(starts, m.start()) - 1 for m in rx.finditer(joined)]
        counts["lex_" + cat] = len(idxs)
        bins = [0] * 10
        for i in idxs:
            bins[min(9, i * 10 // n)] += 1
        sizes = [max(1, (b + 1) * n // 10 - b * n // 10) for b in range(10)]
        timeline[cat] = [round(bins[b] / sizes[b] * 1000, 1) for b in range(10)]
        match_idx[cat] = idxs
    if match_idx.get("science"):
        i = min(match_idx["science"])
        sec = paras[para_of[i]][0]
        first_ts = {"seconds": sec, "timestamp": C.fmt_ts(sec)}
    terms = len(re.findall(r"[.!?]+(?=\s|$)", clean))
    sent = None
    if n and terms >= n / 40.0:
        ss = [s for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
        lens = [len(s.split()) for s in ss]
        sent = {"lens": lens, "q": sum(s.rstrip().endswith("?") for s in ss)}
    words = int(header.get("words") or n)
    dur = C.to_num(header.get("duration_s"))
    cw = clean.split()
    return {
        "counts": counts, "sent": sent, "n": n, "timeline": timeline, "first_science": first_ts,
        "meta": {"title": header.get("title"), "series": header.get("series"), "words": words,
                 "duration_s": dur, "wpm": round(words / (dur / 60.0), 1) if dur else None},
        "opening": " ".join(cw[:60]), "closing": " ".join(cw[-60:]), "toks": toks,
    }


def summarize(items):
    """items: analyses. Pooled stats."""
    n = sum(i["n"] for i in items)
    counts = Counter()
    for i in items:
        counts.update(i["counts"])
    out = {"videos": len(items), "words": n}
    dur = sum(i["meta"]["duration_s"] or 0 for i in items)
    out["duration_s"] = dur
    out["wpm"] = round(n / (dur / 60.0), 1) if dur else None
    lens = [x for i in items if i["sent"] for x in i["sent"]["lens"]]
    qs = sum(i["sent"]["q"] for i in items if i["sent"])
    if lens:
        out.update(sentence_count=len(lens), mean_sentence_len=round(statistics.mean(lens), 2),
                   median_sentence_len=statistics.median(lens), question_share=round(qs / len(lens), 3),
                   short_sentence_share=round(sum(x <= 5 for x in lens) / len(lens), 3))
    else:
        out.update(sentence_count=None, mean_sentence_len=None, median_sentence_len=None,
                   question_share=None, short_sentence_share=None)
    out["rates_per_1000"] = {k: round(v / n * 1000, 2) if n else 0 for k, v in counts.items()}
    return out


def ngrams(docs):
    df, cnt = Counter(), Counter()
    for toks in docs:
        seen = set()
        for k in range(2, 6):
            for i in range(len(toks) - k + 1):
                g = toks[i:i + k]
                if all(w in STOP for w in g):
                    continue
                s = " ".join(g)
                cnt[s] += 1
                seen.add(s)
        df.update(seen)
    rows = [(g, df[g], cnt[g]) for g in df if df[g] >= 2]
    rows.sort(key=lambda r: (-r[1], -r[2], r[0]))
    return [{"ngram": g, "df": d, "count": c} for g, d, c in rows[:150]]


def fnum(x, f="{}"):
    return "-" if x is None else f.format(x)


def to_md(m):
    L = ["# Corpus metrics", "", "| series | videos | words | wpm | mean sent | question share | you/1k | I/1k | we/1k | science/1k | history/1k | humor/1k | years/1k |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, s in list(m["series"].items()) + [("ALL", m["corpus"])]:
        r = s["rates_per_1000"]
        L.append(f"| {name} | {s['videos']} | {s['words']} | {fnum(s['wpm'])} | {fnum(s['mean_sentence_len'])} | "
                 f"{fnum(s['question_share'])} | {r.get('second_person', 0)} | {r.get('first_person_singular', 0)} | "
                 f"{r.get('first_person_plural', 0)} | {r.get('lex_science', 0)} | {r.get('lex_history', 0)} | "
                 f"{r.get('lex_humor_markers', 0)} | {r.get('year_mentions', 0)} |")
    L += ["", "## Recurring n-grams (df, count)", ""]
    L += [f"- {g['ngram']} ({g['df']}, {g['count']})" for g in m["ngrams"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md")
    ap.add_argument("--lexicons", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "lexicons.json"))
    a = ap.parse_args(argv)
    with open(a.lexicons, encoding="utf-8") as f:
        lex_re = {k: compile_lexicon(v) for k, v in json.load(f).items()}
    vids, by_series, all_items = {}, {}, []
    for _, header, paras in C.iter_corpus(a.corpus):
        r = analyze(header, paras, lex_re)
        all_items.append(r)
        by_series.setdefault(header.get("series") or "unknown", []).append(r)
        s = summarize([r])
        vids[header["id"]] = {**r["meta"], **{k: v for k, v in s.items() if k not in ("videos", "words", "duration_s", "wpm")},
                              "first_science_term": r["first_science"], "timeline_per_1000": r["timeline"],
                              "opening_60": r["opening"], "closing_60": r["closing"]}
    m = {"videos": vids, "series": {k: summarize(v) for k, v in sorted(by_series.items())},
         "corpus": summarize(all_items), "ngrams": ngrams([i["toks"] for i in all_items]),
         "lexicon_categories": list(lex_re)}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(to_md(m))
    print(f"videos: {len(vids)}; series: {len(by_series)}; ngrams: {len(m['ngrams'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
