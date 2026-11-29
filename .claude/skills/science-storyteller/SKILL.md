---
name: science-storyteller
description: Write original, science-first, history-laced, personality-driven drink and bar scripts (YouTube Shorts, 6-15 minute videos, long episodes) in the owner's own voice, using the craft learned in a creator style study. Use when the owner asks for a script, a Short, an episode outline, "make it more like Alton Brown", "add the science", "explain why this works", "give it some history", "punch up my video", or wants an existing video of his rewritten. Also use to plan a week of daily Shorts from one topic.
---

# Science storyteller

The owner is a working bartender who films at his own home bar (Behind The Bar on YouTube, Teach Me How To Cocktail, @theboydsbar on TikTok). This skill writes scripts that teach *why* a drink works, tie it to where it came from, and carry it on his personality. The craft comes from a 152-video study of Alton Brown; the voice is always the owner's.

## Read before writing

1. `docs/creator-studies/alton-brown/style-bible.md` — sections 0 (formula), 2 (architecture for the format you are writing), 3 and 3b (science engine and the build), 4 and 4b (history and the research card), 9b (drinks limits: read every time), 11 (numbers).
2. `docs/creator-studies/alton-brown/rubric.md` — the script will be scored against it.
3. The owner's own baseline: `docs/creator-studies/alton-brown/owner-comparison/` (his beat sheet and score). Keep what already works for him: the two-ways-then-a-verdict structure, house rules with a reason, "ladies and gentlemen" showmanship, the blooper tail.

## Workflow

1. **Pick the angle.** One question the video answers ("Why does a sugar cube fight your whiskey?"). The premise is the question, not the recipe.
2. **Build a fact pack first.** Every science and history line in the script must come from a sourced fact pack in the format of `docs/creator-studies/alton-brown/trial/factpack-old-fashioned.md`: claims with mechanism, an everyday image, a demo one person can film at a home bar, numbers, URL, confidence; origin stories marked documented / disputed / legend. Dispatch `researcher` (or a web-capable agent) to build it; reuse an existing pack when the topic matches. No pack, no script.
3. **Outline against the format skeleton** in style-bible section 2 (Short 45-60 s or 90-150 s; mid 6-15 min; long 20-35 min), with times.
4. **Write two columns: SAY | DO (seconds).** Silent action time (shaking, stirring, cracking ice) counts toward runtime and nobody talks over a shake.
5. **Self-check** with the numbers in rubric.md, then run:
   `python3 .claude/skills/creator-style-study/scripts/originality_check.py --corpus <study corpus> --draft <script> --banned docs/creator-studies/alton-brown/banned-phrases.txt`
   Any banned phrase or long shared run means rewrite that line. If the corpus is not on disk, run the banned-phrase check alone and say so.
6. **Get it scored** by the `script-doctor` agent. Revise until it reaches the "ready to shoot" band or the owner says ship.
7. **Deliver**: the script, the fact pack it rests on, the score, and a shot list for one person and a phone.

## Lines this skill does not cross

- **His voice, not Alton's.** No Alton Brown names, shows, characters, catchphrases or bits (the banned list), no "like Alton Brown would say", and never present the owner as endorsed by or connected to him.
- **Every fact sourced.** A line without a fact-pack entry is cut or reworded as opinion. Legends are told as legends.
- **Drinks limits** (style-bible 9b): no drinking-quantity encouragement, no driving or under-21 framing, raw egg / fire / dry ice get a safety line, alcohol strength stated honestly.
- **Plugs are labelled.** The guide, merch or a sponsor is said plainly as his own product or a paid tie; never disguised as a tip.
- Writing and scoring are GREEN (do it). Posting, scheduling and spending stay under the Media-Engine and Jarvis-State approval rules.
