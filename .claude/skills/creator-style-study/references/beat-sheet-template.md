# Beat sheet template

One file per video, named `<video_id>.md`. Section names, order and field separators are fixed because `scripts/slice_beats.py` parses them. Keep every section name even when a section is empty (write `none`).

```
# <title> (<id>)
SERIES: <series> | DATE: <upload_date> | LENGTH: <m:ss> | WORDS: <n> | WPM: <n>
PREMISE: one sentence saying what this video promises the viewer.
OPENING [0:00-m:ss]: type=<cold-fact | question | confession/anecdote | mock-serious declaration | in-medias-res cooking | complaint/grievance | historical scene | direct greeting | skit/character | other:...> | what happens in the first 20-40 seconds | why it holds attention
THESIS: the claim or mission stated, and when [m:ss]

BEATS:
- [m:ss-m:ss] TYPE | what happens | craft note

SCIENCE:
- [m:ss] concept | mechanism of explanation | the everyday image used, if any | the payoff ("so we do X")

HISTORY:
- [m:ss] claim | delivery | length in seconds | how it connects back to the subject

TANGENTS:
- [m:ss-m:ss] trigger | content | return move | payload

HUMOR AND PERSONA:
- [m:ss] device | the moment

TEACHING MOVES:
- [m:ss] move | the moment

BUSINESS:
- [m:ss] sponsor read | merchandise | tour | book | subscribe ask | how it is woven in and how long it runs

CLOSE [m:ss]: how the video ends

QUOTES:
> "exact words from the transcript" — <id> @ m:ss

COUNTS: science=<n> history=<n> tangents=<n> jokes~<n> direct-questions-to-viewer=<n> minutes-before-first-cooking-action=<m:ss>
```

## Vocabularies

- **Beat TYPE**: HOOK, THESIS, SCIENCE, HISTORY, ETYMOLOGY, TECHNIQUE, HARDWARE, INGREDIENT, TANGENT, BIT, ANECDOTE, OPINION, CALLBACK, CREW, SPONSOR, PLUG, RECIPE-STEP, TASTE/PAYOFF, RECAP, SIGN-OFF. Cover the whole video with no gap longer than 90 seconds (5 minutes for livestreams).
- **Science mechanism**: analogy, anthropomorphism, physical model or prop, on-camera demo or test, number or threshold, plain definition, myth-bust, side-by-side comparison.
- **History delivery**: one-line aside, told story, mock lecture, skeptical debunk.
- **Tangent payload**: teaches, builds character, pure play.
- **Humor device**: self-deprecation, mock-formal diction, pop-culture reference, wordplay or pun, grumpy opinion, absurd precision, understatement, crew banter, mistake kept in, running gag.
- **Teaching move**: why-before-how, weight not volume, hardware rationale, failure mode named in advance, rule of thumb, permission to deviate, sensory cue, safety note, recap.

For a creator outside food, keep the section names and swap the vocabularies that do not fit (for example RECIPE-STEP becomes STEP, and `minutes-before-first-cooking-action` becomes the time before the first real action). Record the swap in the study's README so the counts stay comparable.

## Rules for the reader

- Read the whole transcript. No skimming, sampling or relying on search hits.
- Timestamps come from the transcript, never from estimates.
- Quotes: up to 8 per video, 25 words or fewer, copied character for character. They are machine-checked with `scripts/verify_quotes.py`; a wrong quote invalidates the sheet.
- Captions carry no visuals. Describe a visual only when the words make it certain, and mark it `(inferred)`.
- Livestreams add one last section, `UNSCRIPTED VS SCRIPTED:`, with 3 to 6 bullets on what stays the same as scripted work and what changes.
- Clips under 90 seconds get a brief sheet: a few beats, the sections that apply, `none` for the rest.
- Finish one video before starting the next, so an interruption loses at most one. Skip any video whose sheet already has a `COUNTS:` line.
