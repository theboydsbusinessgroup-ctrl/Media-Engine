# Creator study: Alton Brown (YouTube @altonbrown)

Built 2026-11-29 with the `creator-style-study` skill. Purpose: learn his transferable craft (science and chemistry first, history and origins woven in, a quirky persona and earned tangents) so the owner can write original drinks content in his own voice. Nothing here is for copying lines or impersonating him; see `banned-phrases.txt` and style-bible section 12.

## Start here

- `style-bible.md`: the guide (about 10,500 words). Section 0 is the one-page formula; section 11 holds the numbers per format; section 9b covers drinks limits.
- `rubric.md`: score a script 0 to 36 across 9 dimensions, plus hard fails.
- `owner-comparison/`: the owner's Old Fashioned video, with a beat sheet and a rubric score.
- `trial/`: sourced fact packs (Old Fashioned; whiskey sour egg-white foam) used to test the writing skill.

## Coverage

- **Channel listing:** 157 videos, 7 Shorts, 103 livestreams, 14 playlists.
- **Transcripts:** 152 of 164 videos and Shorts, plus 10 sampled livestreams. That is 162 transcripts, about 409,000 words. The 12 videos without captions are mostly music videos and short promos. YouTube auto-captions carry no visuals, so props and graphics are undercounted.
- **Beat sheets:** 152 videos, read in full. That covers all 46 "Alton Brown Cooks Food" episodes (the primary evidence), short clips, Shorts, Good Eats clips, Pantry Raid, and 8 livestreams. 987 of 989 quotes match the transcripts exactly; the 2 misses are bare "[Music]" tags.
- **Web research:** his stated method, Good Eats format anatomy, the YouTube era and its business model, and scene-level reads of 4 classic Good Eats scripts. Every finding has a URL and a confidence level.

## Method

1. Transcripts came through yt-dlp with the embedded-player client.
2. Each video was close-read into a fixed-template beat sheet (`corpus/beat-index.tsv`, `corpus/beat-summary.md`).
3. Five lens playbooks were written from the beat sheets (`lenses/`).
4. The playbooks were synthesized into the style bible.
5. The bible was checked:
   - a machine audit of every quote;
   - a skeptic who recounted all 46 claims (32 supported, 10 overstated, 4 unverifiable);
   - a skeptic who read episodes the bible barely cited;
   - a completeness critic.
6. A revision applied the verdicts: 12 claims corrected, 2 removed, 6 gaps closed. Raw transcripts are not committed.

## Known limits

- No retention data, so nothing here proves which placements hold viewers.
- His Shorts run 1:30 to 2:54. Guidance for a 45 to 60 second Short is extrapolated.
- Each beat sheet was coded by one reader, so expect roughly ±12 points on the larger shares.
- His own science and history were not fact-checked for this study.
- Open questions are listed at the end of each lens file.
