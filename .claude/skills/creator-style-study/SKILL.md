---
name: creator-style-study
description: Study a YouTube creator's channel end to end and turn it into a usable style guide - crawl the channel, pull every transcript, close-read each video into a timestamped beat sheet, measure the style, synthesize an evidence-backed style bible with a scoring rubric, and machine-verify every quote and number. Use when the owner says "crawl this creator's page", "learn his style", "study this channel", "break down how X makes videos", "what makes this creator work", pastes a youtube.com/@handle link and asks for research, or wants one of his own videos compared against a creator already studied. Also use to refresh or extend an existing study.
---

# Creator style study

The owner makes content for a living and learns from creators who are good at it. This skill turns a channel into evidence: what the creator does, how often, where in the video, and how someone else can do the same job in their own voice. The output is technique, never a kit for copying lines or impersonating a person.

Finished studies live in `docs/creator-studies/<creator-slug>/`. The first one is `alton-brown/`; read its `README.md` to see what a finished study looks like. The writing skill that uses a study is `science-storyteller`.

## Pipeline

All scripts are in `scripts/` (Python standard library; `yt-dlp` on the path). Keep the working corpus in the scratchpad, not in the repo.

1. **List and fetch.** `fetch_channel.py --channel @handle --out <work>` lists videos, Shorts, streams and playlists, then pulls captions and metadata. Livestreams are long and low-density: sample 8 to 10 with `--ids-file` and say that you sampled.
2. **Build the corpus.** Write a series rules file (see `series_rules.example.json`) so each video lands in a named series, then `build_corpus.py --raw <work>/raw --lists <work>/lists --out <work>/corpus --series-rules rules.json` and `corpus_metrics.py --corpus <work>/corpus --out <work>/metrics.json --md <work>/metrics.md`.
3. **Close-read into beat sheets.** One sheet per video, in the fixed template (`references/beat-sheet-template.md`). Pack transcripts into batches of about 20,000 words with `make_batches.py`, then run `workflows/close-read.js` through the Workflow tool, or dispatch `beat-sheet-reader` agents directly. Sheets go to `<work>/beats/`. The run is resumable: finished sheets are skipped.
4. **Slice and verify.** `slice_beats.py --beats <work>/beats --out <work>/slices` gives one file per section plus `index.tsv`, `beat_types.tsv`, `summary.md` and `quotes.json`. Then `verify_quotes.py --corpus <work>/corpus --quotes <work>/slices/quotes.json`. Fix or delete anything not exact.
5. **Web research (optional, expensive).** What transcripts cannot show: the creator's stated method, how the work is produced, the business around it, reception. Three or four agents, one angle each, every finding with a URL and a confidence level. Skip it for a quick study.
6. **Lens analysis, synthesis, verification.** Run `workflows/style-synthesis.js`: five lens playbooks (explanation engine, history and tangents, persona and voice, structure and pacing, formats and packaging), then a style bible with numbered claims, a rubric and a banned-phrase list, then a quote audit, a skeptic who recounts every number, a skeptic who reads episodes the guide cites least, a completeness critic, and a revision that applies their verdicts.
7. **File it.** Copy beat sheets, lens playbooks, style bible, rubric, banned phrases, web notes, manifest and metrics into `docs/creator-studies/<slug>/`. Write a `README.md` with coverage (how many videos, which were sampled or had no captions), method, and the headline findings. Commit and push.

## Comparing the owner's own video

Run steps 1 to 4 on that one video (`--ids-file` with its id, or a transcript the owner supplies), have `script-doctor` score it against the study's `rubric.md`, and put its counts next to the creator's numbers for the same format from `slices/summary.md`: pace, time to the first real action, science and history beats, tangents, questions to the viewer. Finish with the three changes that would move the score most and a rewrite of one section in the owner's voice.

## Lines this skill does not cross

- **No raw transcripts in the repo.** Commit analysis only: beat sheets, counts, and quotes of 25 words or fewer.
- **Technique, not imitation.** Every study lists what not to copy (signature phrases, bits, names). Scripts written from a study are checked with `originality_check.py --banned <study>/banned-phrases.txt`.
- **Counted, not guessed.** A frequency in a study is a count from the beat sheets. A claim nobody could verify is labelled inference.
- **No bulk paid scraping by default.** The free route below covers captions. Paid lookups are a fallback and get reported with their cost.

## Things that go wrong

- **YouTube blocks cloud IPs** on normal clients ("Sign in to confirm you're not a bot"). The embedded player client still serves captions; `fetch_channel.py` uses it. If that stops working, the fallback is Composio `SCRAPECREATORS_GET_YOUTUBE_VIDEO_TRANSCRIPT` (1 credit per live lookup; pass `cache_max_age` so cache hits are free).
- **Some videos have no captions** (music videos, silent promos). List them in the README; do not chase them.
- **Usage limits.** Close reading is the bulk of the tokens. Run readers on Sonnet and keep the main-session model for the lens analysts, synthesis and critics. A 400,000-word corpus cost about 3 million Sonnet tokens to read.
- **Concurrency.** One workflow runs at most (CPUs - 2) agents at a time, which is 2 on a 4-CPU container. Two workflows side by side reach the pilot limit of 4 from Jarvis-State `OPERATING_PROTOCOLS.md`. Do not go above 4.
- **Containers restart.** Commit beat sheets and notes as each stage finishes.
- **Video ids can start with a hyphen.** Use `ls -- *.json3` or Python, not bare globs, when checking files by hand.
