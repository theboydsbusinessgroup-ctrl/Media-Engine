import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_corpus as B  # noqa: E402
import common as C  # noqa: E402
import corpus_metrics as M  # noqa: E402
import make_batches as MB  # noqa: E402
import originality_check as O  # noqa: E402
import verify_quotes as V  # noqa: E402


def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a)


def j3(path, events):
    evs = [{"tStartMs": int(s * 1000), "dDurationMs": int(d * 1000), "segs": [{"utf8": t}]} for s, d, t in events]
    evs.insert(0, {"tStartMs": 0, "dDurationMs": 10})  # no segs
    evs.append({"tStartMs": 1, "segs": [{"utf8": "\n"}]})
    with open(path, "w") as f:
        json.dump({"events": evs}, f)


PUNCT = [(0, 2, "Hello you. Today we make"), (2.5, 2, "an acid [Music] sauce?"), (10, 2, "Seriously, in 1850 it\nwas 350 degrees."),
         (12, 2, "Thanks.")]
FLAT = [(0, 3, "so today we are going to make a sauce that is really good and you will love it " * 6)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.raw, self.lists, self.corpus = [os.path.join(t, x) for x in ("raw", "lists", "corpus")]
        os.makedirs(self.raw)
        os.makedirs(os.path.join(self.lists, "playlists"))
        j3(os.path.join(self.raw, "aaaaaaaaaaa.en-orig.json3"), PUNCT)
        j3(os.path.join(self.raw, "aaaaaaaaaaa.en.json3"), [(0, 1, "WRONG")])
        j3(os.path.join(self.raw, "bbbbbbbbbbb.en.json3"), FLAT)
        j3(os.path.join(self.raw, "ccccccccccc.fr.json3"), [(0, 1, "bonjour")])
        with open(os.path.join(self.raw, "aaaaaaaaaaa.info.json"), "w") as f:
            json.dump({"title": "Alton Test: Eggs", "upload_date": "20240101", "duration": 20,
                       "view_count": 5, "like_count": 2, "description": "d" * 600}, f)
        w = lambda n, s: open(os.path.join(self.lists, n), "w").write(s)
        w("list_videos.txt", "aaaaaaaaaaa|Alton Test: Eggs|20|5\nbbbbbbbbbbb|Other | pipe|60|9\nddddddddddd|No Caps|30|1\n")
        w("list_shorts.txt", "ccccccccccc|Short|10|2\n")
        w("list_playlists.txt", "PL1|First List\nPL2|Second List\n")
        w("playlists/PL1.txt", "bbbbbbbbbbb|x\n")
        w("playlists/PL2.txt", "bbbbbbbbbbb|x\nddddddddddd|y\n")

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, rules=None):
        args = ["--raw", self.raw, "--lists", self.lists, "--out", self.corpus]
        if rules:
            p = os.path.join(self.tmp.name, "rules.json")
            json.dump(rules, open(p, "w"))
            args += ["--series-rules", p]
        quiet(B.main, args)
        return json.load(open(os.path.join(self.corpus, "manifest.json")))


class TestBuild(Base):
    def test_caption_preference(self):
        self.assertTrue(C.find_caption([self.raw], "aaaaaaaaaaa").endswith("en-orig.json3"))
        self.assertTrue(C.find_caption([self.raw], "bbbbbbbbbbb").endswith(".en.json3"))
        self.assertTrue(C.find_caption([self.raw], "ccccccccccc").endswith("fr.json3"))
        self.assertIsNone(C.find_caption([self.raw], "ddddddddddd"))

    def test_paragraphs_and_timestamps(self):
        rows = {r["id"]: r for r in self.build()}
        text = open(rows["aaaaaaaaaaa"]["path"]).read()
        self.assertNotIn("WRONG", text)
        self.assertIn("[0:00] Hello you. Today we make an acid [Music] sauce?", text)
        self.assertIn("[0:10] Seriously, in 1850 it was 350 degrees. Thanks.", text)
        self.assertIn("series: ", text)
        self.assertEqual(rows["aaaaaaaaaaa"]["words"], 17)
        # long paragraph splits past 70 words
        evs = [(i, 0.5, "word " * 10) for i in range(10)]
        paras = B.paragraphs([(s, s + d, t.strip()) for s, d, t in evs])
        self.assertGreater(len(paras), 1)
        self.assertEqual(C.fmt_ts(3725), "1:02:05")

    def test_series_rules_and_playlists(self):
        rows = {r["id"]: r for r in self.build()}
        self.assertEqual(rows["bbbbbbbbbbb"]["series"], "First List")
        self.assertEqual(rows["aaaaaaaaaaa"]["series"], "videos")
        rows = {r["id"]: r for r in self.build({"rules": [{"series": "Eggs", "title_regex": "Eggs"}],
                                                "playlist_priority": ["PL2"]})}
        self.assertEqual(rows["aaaaaaaaaaa"]["series"], "Eggs")
        self.assertEqual(rows["bbbbbbbbbbb"]["series"], "Second List")

    def test_manifest_includes_uncaptioned(self):
        rows = {r["id"]: r for r in self.build()}
        self.assertEqual(len(rows), 4)
        self.assertFalse(rows["ddddddddddd"]["has_transcript"])
        self.assertEqual(rows["ddddddddddd"]["path"], "")
        self.assertEqual(len(rows["aaaaaaaaaaa"]["description"]), 500)
        self.assertTrue(os.path.exists(os.path.join(self.corpus, "manifest.csv")))

    def test_new_layout(self):
        t = os.path.join(self.tmp.name, "new")
        os.makedirs(os.path.join(t, "lists"))
        open(os.path.join(t, "lists", "videos.txt"), "w").write("aaaaaaaaaaa|T|20|5\n")
        json.dump({"P": {"title": "PT", "video_ids": ["aaaaaaaaaaa"]}}, open(os.path.join(t, "lists", "playlists.json"), "w"))
        v, p = C.load_lists(t)
        self.assertEqual(list(v), ["aaaaaaaaaaa"])
        self.assertEqual(p["P"]["title"], "PT")


class TestMetrics(Base):
    def test_punctuated_vs_unpunctuated(self):
        self.build()
        out = os.path.join(self.tmp.name, "m.json")
        quiet(M.main, ["--corpus", self.corpus, "--out", out, "--md", out + ".md"])
        m = json.load(open(out))
        a, b = m["videos"]["aaaaaaaaaaa"], m["videos"]["bbbbbbbbbbb"]
        self.assertIsNotNone(a["mean_sentence_len"])
        self.assertGreater(a["question_share"], 0)
        self.assertIsNone(b["mean_sentence_len"])
        self.assertIsNone(b["question_share"])
        self.assertGreater(a["rates_per_1000"]["second_person"], 0)
        self.assertGreater(a["rates_per_1000"]["year_mentions"], 0)
        self.assertGreater(a["rates_per_1000"]["numbers_units"], 0)
        self.assertEqual(a["first_science_term"]["timestamp"], "0:00")
        self.assertEqual(len(a["timeline_per_1000"]["science"]), 10)
        self.assertTrue(os.path.getsize(out + ".md") > 0)


class TestQuotesOriginality(Base):
    def setUp(self):
        super().setUp()
        self.build()

    def verify(self, quotes):
        p = os.path.join(self.tmp.name, "q.json")
        json.dump(quotes, open(p, "w"))
        rp = os.path.join(self.tmp.name, "r.json")
        code = quiet(V.main, ["--corpus", self.corpus, "--quotes", p, "--report", rp])
        return code, json.load(open(rp))

    def test_quotes(self):
        code, r = self.verify([{"video_id": "aaaaaaaaaaa", "quote": "“Today, we make an acid sauce”"},
                               {"quote": "seriously in 1850 it was 350 degrees"}])
        self.assertEqual([x["status"] for x in r], ["exact", "exact"])
        self.assertEqual(code, 0)
        code, r = self.verify([{"video_id": "aaaaaaaaaaa", "quote": "hello you today we make an acid tasty sauce"}])
        self.assertEqual(r[0]["status"], "near")
        code, r = self.verify([{"quote": "completely unrelated nonsense about lasers"}])
        self.assertEqual(r[0]["status"], "missing")
        self.assertEqual(code, 1)

    def test_markdown_quotes(self):
        p = os.path.join(self.tmp.name, "q.md")
        open(p, "w").write('# x\n> "Hello you" — aaaaaaaaaaa @ 0:00\n> "an acid sauce" - aaaaaaaaaaa\n> "zzz qqq"\n')
        qs = V.load_quotes(p)
        self.assertEqual([q["video_id"] for q in qs], ["aaaaaaaaaaa", "aaaaaaaaaaa", None])
        self.assertEqual(qs[0]["timestamp"], "0:00")

    def test_originality(self):
        d = os.path.join(self.tmp.name, "draft.txt")
        open(d, "w").write("My own intro. Today we make an acid sauce, and then something new entirely here.")
        b = os.path.join(self.tmp.name, "banned.txt")
        open(b, "w").write("# c\nGood Eats\nsomething NEW\n")
        base = ["--corpus", self.corpus, "--draft", d]
        self.assertEqual(quiet(O.main, base + ["--n", "5"]), 1)
        self.assertEqual(quiet(O.main, base + ["--n", "5", "--max-shared", "1"]), 0)
        self.assertEqual(quiet(O.main, base + ["--n", "5", "--max-shared", "1", "--banned", b]), 1)
        docs = {"x": C.norm_tokens("one two three four five six seven")}
        runs = O.shared_runs(C.norm_tokens("zero one two three four five six eight"), docs, 6)
        self.assertEqual(runs[0]["text"], "one two three four five six")
        self.assertEqual(runs[0]["sources"], ["x"])


class TestFixes(Base):
    def test_load_lists_errors_without_lists(self):
        with self.assertRaises(ValueError):
            C.load_lists(os.path.join(self.tmp.name, "nope"))
        args = ["--raw", self.raw, "--lists", os.path.join(self.tmp.name, "nope"), "--out", self.corpus]
        self.assertEqual(quiet(B.main, args), 2)

    def test_empty_json3_does_not_abort(self):
        open(os.path.join(self.raw, "ddddddddddd.en.json3"), "w").close()
        rows = {r["id"]: r for r in self.build()}
        self.assertFalse(rows["ddddddddddd"]["has_transcript"])
        self.assertTrue(rows["aaaaaaaaaaa"]["has_transcript"])

    def test_rebuild_removes_stale_series_file(self):
        self.build()
        self.build([{"series": "Renamed", "title_regex": "Eggs"}])
        self.assertEqual(len(list(C.iter_corpus(self.corpus))), 3)

    def test_prefers_manual_en_when_long_enough(self):
        raw = os.path.join(self.tmp.name, "raw2")
        os.makedirs(raw)
        j3(os.path.join(raw, "eeeeeeeeeee.en-orig.json3"), [(0, 1, "one two three four")])
        j3(os.path.join(raw, "eeeeeeeeeee.en.json3"), [(0, 1, "One two three four.")])
        self.assertTrue(C.find_caption([raw], "eeeeeeeeeee").endswith("en-orig.json3"))
        json.dump({"subtitles": {"en": [{}]}}, open(os.path.join(raw, "eeeeeeeeeee.info.json"), "w"))
        self.assertTrue(C.find_caption([raw], "eeeeeeeeeee").endswith(".en.json3"))
        j3(os.path.join(raw, "eeeeeeeeeee.en.json3"), [(0, 1, "One.")])
        self.assertTrue(C.find_caption([raw], "eeeeeeeeeee").endswith("en-orig.json3"))

    def test_units_with_symbols(self):
        self.assertEqual(len(M.NUM_UNIT_RE.findall("bake at 350\u00b0 for 75% of it")), 2)

    def test_markdown_unparsed_and_empty(self):
        p = os.path.join(self.tmp.name, "q.md")
        open(p, "w").write('> "Hello you" - aaaaaaaaaaa @ 0:00 (note)\n> "an acid sauce", aaaaaaaaaaa\n')
        qs, bad = V.load_quotes_ex(p)
        self.assertEqual((len(qs), len(bad)), (0, 2))
        self.assertEqual(quiet(V.main, ["--corpus", self.corpus, "--quotes", p]), 1)
        open(p, "w").write("nothing here\n")
        self.assertEqual(quiet(V.main, ["--corpus", self.corpus, "--quotes", p]), 2)

    def test_stutter_window_and_timestamp(self):
        toks = C.norm_tokens("add the pan it is very very very very hot now")
        r, i, e = V.best_window(C.norm_tokens("add the pan it is very hot now"), toks)
        self.assertGreaterEqual(r, 0.85)
        self.build()
        p = os.path.join(self.tmp.name, "q.json")
        json.dump([{"video_id": "aaaaaaaaaaa", "quote": "thanks"}], open(p, "w"))
        rp = os.path.join(self.tmp.name, "r.json")
        quiet(V.main, ["--corpus", self.corpus, "--quotes", p, "--report", rp])
        self.assertEqual(json.load(open(rp))[0]["found_timestamp"], "0:10")
        mp = os.path.join(self.tmp.name, "q.md")
        open(mp, "w").write('> "thanks" - aaaaaaaaaaa @ 12:34\n')
        quiet(V.main, ["--corpus", self.corpus, "--quotes", mp, "--report", rp])
        self.assertTrue(json.load(open(rp))[0]["timestamp_mismatch"])

    def test_originality_empty_corpus_and_wrapped_banned(self):
        self.build()
        d = os.path.join(self.tmp.name, "draft.txt")
        open(d, "w").write("it is going to be a\ngood eats day")
        empty = os.path.join(self.tmp.name, "empty")
        os.makedirs(empty)
        self.assertEqual(quiet(O.main, ["--corpus", empty, "--draft", d]), 2)
        b = os.path.join(self.tmp.name, "b.txt")
        open(b, "w").write("good eats\n")
        self.assertEqual(quiet(O.main, ["--corpus", self.corpus, "--draft", d, "--banned", b]), 1)
        docs = {"x": C.norm_tokens("it is going to be a")}
        self.assertEqual(O.shared_runs(C.norm_tokens("it is going to be a"), docs, 6), [])

    def test_fetch_failure_keeps_lists(self):
        import fetch_channel as F
        out = os.path.join(self.tmp.name, "out")
        os.makedirs(os.path.join(out, "lists"))
        keep = os.path.join(out, "lists", "videos.txt")
        open(keep, "w").write("aaaaaaaaaaa|T|1|1\n")
        F.list_flat = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        code = None
        with contextlib.redirect_stderr(io.StringIO()):
            code = quiet(F.main, ["--channel", "@x", "--out", out, "--tabs", "videos", "--passes", "0"])
        self.assertEqual(code, 1)
        self.assertEqual(open(keep).read(), "aaaaaaaaaaa|T|1|1\n")


class MakeBatchesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "b.json")

    def corpus(self, rows, as_object=False):
        vids = []
        for i, (sid, ser, words, tr) in enumerate(rows):
            vids.append({"id": sid, "series": ser, "upload_date": "2026%04d" % (i + 1), "words": words,
                         "has_transcript": tr, "path": os.path.join(self.tmp, ser, sid + ".txt"), "title": sid})
        with open(os.path.join(self.tmp, "manifest.json"), "w") as f:
            json.dump({"videos": vids} if as_object else vids, f)

    def run_main(self, *extra):
        with contextlib.redirect_stderr(io.StringIO()):
            code = quiet(MB.main, ["--corpus", self.tmp, "--out", self.out] + list(extra))
        data = json.load(open(self.out)) if code == 0 else None
        return code, data

    def test_word_limit(self):
        self.corpus([("a", "s", 600, True), ("b", "s", 600, True), ("c", "s", 300, True)])
        code, d = self.run_main("--max-words", "1000", "--prefix", "p")
        self.assertEqual(code, 0)
        self.assertEqual([b["paths"] for b in d], [["s/a.txt"], ["s/b.txt", "s/c.txt"]])
        self.assertEqual(d[0]["b"], "p-01")
        self.assertEqual(d[0]["mode"], "episode")

    def test_video_limit_and_object_manifest(self):
        self.corpus([(c, "s", 10, True) for c in "abcde"], as_object=True)
        code, d = self.run_main("--max-videos", "2", "--mode", "short")
        self.assertEqual([len(b["paths"]) for b in d], [2, 2, 1])
        self.assertEqual(d[0]["mode"], "short")

    def test_oversize_single_video(self):
        self.corpus([("a", "s", 100, True), ("big", "s", 5000, True), ("c", "s", 100, True)])
        code, d = self.run_main("--max-words", "1000")
        self.assertEqual([b["paths"] for b in d], [["s/a.txt"], ["s/big.txt"], ["s/c.txt"]])

    def test_series_and_exclude(self):
        self.corpus([("a", "x", 10, True), ("b", "y", 10, True), ("c", "z", 10, True), ("d", "x", 10, False)])
        code, d = self.run_main("--series", "x,y")
        self.assertEqual(sorted(p for b in d for p in b["paths"]), ["x/a.txt", "y/b.txt"])
        code, d = self.run_main("--exclude-series", "x")
        self.assertEqual(sorted(p for b in d for p in b["paths"]), ["y/b.txt", "z/c.txt"])

    def test_skip_finished_sheets(self):
        self.corpus([("a", "s", 10, True), ("b", "s", 10, True), ("c", "s", 10, True)])
        beats = os.path.join(self.tmp, "beats")
        os.makedirs(beats)
        open(os.path.join(beats, "a.md"), "w").write("# a\nCOUNTS: science=1\n")
        open(os.path.join(beats, "b.md"), "w").write("# b\nunfinished\n")
        code, d = self.run_main("--beats", beats)
        self.assertEqual(d[0]["paths"], ["s/b.txt", "s/c.txt"])

    def test_empty_result_and_missing_manifest(self):
        self.corpus([("a", "s", 10, False)])
        code, d = self.run_main()
        self.assertEqual(code, 1)
        os.remove(os.path.join(self.tmp, "manifest.json"))
        code, d = self.run_main()
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
