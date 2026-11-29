export const meta = {
  name: 'creator-style-close-read',
  description: 'Close-read transcript batches on Sonnet and write a timestamped beat sheet per video (resumable: existing sheets are skipped)',
  whenToUse: 'After build_corpus.py has produced a transcript corpus; pass batches of transcript paths as args',
  phases: [
    { title: 'Close read', detail: 'one Sonnet reader per batch of transcripts, beat sheet per video', model: 'sonnet' },
  ],
}

/*
 * args: { root, creator, focus, example_sheet, batches: [{ b, mode, paths }] }
 *   root          directory that contains corpus/ and work/beats/ (sheets are written to work/beats/<id>.md)
 *   creator       the creator's name
 *   focus         one or two sentences on what the team wants to learn from this creator (optional)
 *   example_sheet path to a finished example beat sheet (optional)
 *   batches       from make_batches.py: b = batch name, mode = episode | short | live,
 *                 paths = transcript paths, relative to root/corpus or absolute
 */
const S = args.root
const CREATOR = args.creator
const FOCUS = args.focus || 'how the creator structures videos, explains ideas, builds a recognisable persona and holds attention'
const EXAMPLE = args.example_sheet
const batches = args.batches

const READ_SCHEMA = {
  type: 'object',
  properties: {
    batch_id: { type: 'string' },
    videos_written: { type: 'array', items: { type: 'string' } },
    videos_skipped_existing: { type: 'array', items: { type: 'string' } },
    patterns: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          pattern: { type: 'string' },
          how_often: { type: 'string' },
          evidence_ids: { type: 'array', items: { type: 'string' } },
        },
        required: ['pattern', 'how_often', 'evidence_ids'],
      },
    },
    anti_patterns: { type: 'array', items: { type: 'string' } },
    surprises: { type: 'array', items: { type: 'string' } },
  },
  required: ['batch_id', 'videos_written', 'patterns'],
}

const TEMPLATE = `# <title> (<id>)
SERIES: <series> | DATE: <upload_date> | LENGTH: <m:ss> | WORDS: <n> | WPM: <n>
PREMISE: one sentence saying what this video promises the viewer.
OPENING [0:00-m:ss]: type=<cold-fact | question | confession/anecdote | mock-serious declaration | in-medias-res cooking | complaint/grievance | historical scene | direct greeting | skit/character | other:...> | what he actually does in the first 20-40 seconds | why it holds attention
THESIS: the claim or mission he states, and when [m:ss]

BEATS:
- [m:ss-m:ss] TYPE | what happens | craft note
  (TYPE is one of: HOOK, THESIS, SCIENCE, HISTORY, ETYMOLOGY, TECHNIQUE, HARDWARE, INGREDIENT, TANGENT, BIT, ANECDOTE, OPINION, CALLBACK, CREW, SPONSOR, PLUG, RECIPE-STEP, TASTE/PAYOFF, RECAP, SIGN-OFF. Cover the whole video with no gaps longer than 90 seconds.)

SCIENCE:
- [m:ss] concept | mechanism of explanation (analogy | anthropomorphism | physical model or prop | on-camera demo or test | number or threshold | plain definition | myth-bust | side-by-side comparison) | the exact everyday image he reaches for, if any | the cook's payoff ("so we do X")

HISTORY:
- [m:ss] claim (origin, etymology, date, person, place) | delivery (one-line aside | told story | mock lecture | skeptical debunk) | length in seconds | how it connects back to what is being cooked

TANGENTS:
- [m:ss-m:ss] trigger (what set it off) | content | return move (exact words or gesture that brings him back) | payload (teaches | builds character | pure play)

HUMOR AND PERSONA:
- [m:ss] device (self-deprecation | mock-formal diction | pop-culture reference | wordplay or pun | grumpy opinion | absurd precision | understatement | crew banter | mistake kept in | running gag) | the moment

TEACHING MOVES:
- [m:ss] move (why-before-how | weight not volume | hardware rationale | failure mode named in advance | rule of thumb | permission to deviate | sensory cue | safety note | recap) | the moment

BUSINESS:
- [m:ss] sponsor read | merchandise | tour | book | subscribe ask | how it is woven in and how long it runs (write "none" if none)

CLOSE [m:ss]: how the video ends (taste reaction, recap, moral, sign-off line, tease of next episode)

QUOTES:
> "exact words from the transcript" — <id> @ m:ss
  (Up to 8 per video, each 25 words or fewer, copied character for character from the transcript text. Choose lines that best show HOW he explains science, tells history, turns a tangent, or sounds like himself.)

COUNTS: science=<n> history=<n> tangents=<n> jokes~<n> direct-questions-to-viewer=<n> minutes-before-first-cooking-action=<m:ss>`

const prompt = (b) => {
  const list = b.paths.map((p) => (p.startsWith('/') ? p : `${S}/corpus/${p}`))
  const live = b.mode === 'live'
  const modeNote = live
    ? `- THESE ARE LONG UNSCRIPTED LIVESTREAMS (often with co-hosts, guests or a live chat). They matter for a different reason than the scripted episodes: they show the persona with no script, how the creator improvises, how science and history surface when unplanned, and how the creator handles mistakes and the audience. For these, BEATS may use blocks of up to 5 minutes instead of 90 seconds, and the SCIENCE, HISTORY, TANGENTS and HUMOR AND PERSONA sections matter most. Add one extra section at the very end named "UNSCRIPTED VS SCRIPTED:" with 3 to 6 bullets on what stays the same as scripted work and what changes.`
    : b.mode === 'short'
      ? `- Many videos in this batch are short clips, promos, trailers or Shorts (under 5 minutes, some under 60 seconds). Short does not mean unimportant: note precisely how the style compresses, what survives when there is no time, and what the first 3 seconds do. For a clip under 90 seconds the sheet can be brief (a few beats, the sections that apply, "none" for the rest), but keep every section name.`
      : `- These are full episodes of the creator's main current YouTube series, the richest material in the corpus. Be thorough.`
  return `GOAL: Close-read ${list.length} transcripts from ${CREATOR}'s YouTube channel and write one timestamped beat sheet per video.

CONTEXT:
- A content team is studying ${CREATOR} to learn transferable craft. What they want to learn: ${FOCUS} The beat sheets feed specialist analysts and then a style guide used to write ORIGINAL scripts in other people's voices. Nothing here is for copying ${CREATOR}'s words.
- The transcripts are YouTube auto-captions. There are no speaker labels (">>" marks a change of speaker), no description of visuals, and occasional mis-heard words. [music] and similar tags are in the text. Each paragraph starts with its timestamp. Describe a visual only when the words make it certain, and mark it (inferred).
- Each file begins with a header (title, id, upload_date, duration_s, views, series, words, wpm), then "---", then the transcript.
${modeNote}
${EXAMPLE ? `- A finished example of the expected depth and format is at ${EXAMPLE}. Read it first.\n` : ''}- Files in this batch (${b.b}):
${list.join('\n')}

SCOPE: For each file, first check whether ${S}/work/beats/<id>.md already exists and contains a line starting with "COUNTS:". If it does, skip that video (it was finished in an earlier run) and list it under videos_skipped_existing. Otherwise read the transcript in full, first line to last (no skimming, no sampling, no relying on search hits), then write its beat sheet to ${S}/work/beats/<id>.md following the template below exactly: same section names, same order, same field separators, because the files are machine-parsed. Write nowhere else. Finish one video completely before starting the next, so an interruption loses at most one.

<<<TEMPLATE
${TEMPLATE}
TEMPLATE>>>

RETURN: batch_id "${b.b}"; videos_written (ids); videos_skipped_existing (ids); patterns: up to 8 craft patterns that hold across these videos, each with how_often as a count ("5 of 7 videos") and the ids that show it; anti_patterns: up to 5 things common in videos in this niche that the creator conspicuously does not do; surprises: up to 5 things that contradict the popular picture of the creator's style. Keep the return short; the beat sheets are the real output.

LIMIT: Timestamps must come from the transcript, never estimated. Quotes must be exact and 25 words or fewer; they are machine-verified against the transcript and a wrong quote invalidates the sheet.`
}

log(`${batches.length} batches, ${batches.reduce((n, b) => n + b.paths.length, 0)} videos`)
const thunks = batches.map((b) => () => agent(prompt(b), { label: 'read:' + b.b, phase: 'Close read', schema: READ_SCHEMA, model: 'sonnet' }))
const results = await parallel(thunks)
const ok = results.filter(Boolean)
const names = batches.map((b) => b.b)
const failed = names.filter((n, i) => !results[i])
if (failed.length) log('WARNING: no result from: ' + failed.join(', '))
return { done: ok.length, total: thunks.length, failed, results: ok }
