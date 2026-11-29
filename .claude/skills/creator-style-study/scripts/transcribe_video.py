#!/usr/bin/env python3
"""Turn a local video file into a corpus transcript plus contact sheets of frames.

Use this when a video has no captions to fetch (the owner's own uploads often
have none) or when the file comes from Drive instead of YouTube. The transcript
is written in the same format build_corpus.py produces, so beat sheets, the
quote verifier and the slicer work on it unchanged.

usage:
  transcribe_video.py --video clip.mov --id my-old-fashioned --title "Old Fashioned" \
      --out <corpus_dir> [--series owner] [--url URL] [--upload-date YYYYMMDD]
      [--model small.en] [--frames-every 4] [--sheet-cols 5] [--sheet-rows 4]

Writes:
  <corpus_dir>/<series>/<id>.txt              header + [m:ss] paragraphs
  <corpus_dir>/<series>/<id>.frames-NN.jpg    contact sheets, one frame every N seconds,
                                              read left to right, top to bottom
  <corpus_dir>/<series>/<id>.meta.json        duration, words, wpm, speech share, frame interval

Needs ffmpeg/ffprobe on the path and the faster-whisper package
(pip install faster-whisper; the model downloads from Hugging Face on first use).
Speech recognition makes mistakes: names, brands and measures are the usual
casualties, so check any quote against the audio before publishing it.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def stamp(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return "%d:%02d:%02d" % (hours, minutes, secs) if hours else "%d:%02d" % (minutes, secs)


def probe_duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path]).stdout
    return float(json.loads(out)["format"]["duration"])


def paragraphs(segments, gap=2.0, max_words=70):
    blocks, current, start, last_end = [], [], None, None
    for seg in segments:
        text = seg["text"].strip()
        if not text:
            continue
        new_block = current and (
            (last_end is not None and seg["start"] - last_end > gap)
            or sum(len(t.split()) for t in current) >= max_words
        )
        if new_block:
            blocks.append((start, " ".join(current)))
            current, start = [], None
        if start is None:
            start = seg["start"]
        current.append(text)
        last_end = seg["end"]
    if current:
        blocks.append((start, " ".join(current)))
    return blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--video", required=True)
    parser.add_argument("--id", required=True, help="slug used as the file name and video id")
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", required=True, help="corpus directory")
    parser.add_argument("--series", default="owner")
    parser.add_argument("--url", default="")
    parser.add_argument("--upload-date", default="")
    parser.add_argument("--model", default="small.en")
    parser.add_argument("--frames-every", type=float, default=4.0)
    parser.add_argument("--sheet-cols", type=int, default=5)
    parser.add_argument("--sheet-rows", type=int, default=4)
    parser.add_argument("--no-frames", action="store_true")
    args = parser.parse_args()

    if not os.path.isfile(args.video):
        print("video not found: %s" % args.video, file=sys.stderr)
        return 1
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("faster-whisper is not installed: pip install faster-whisper", file=sys.stderr)
        return 1

    target = os.path.join(args.out, args.series)
    os.makedirs(target, exist_ok=True)
    duration = probe_duration(args.video)

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "audio.wav")
        run(["ffmpeg", "-y", "-v", "error", "-i", args.video, "-vn", "-ac", "1", "-ar", "16000", wav])
        # Decode the wav ourselves: some faster-whisper / PyAV version pairs fail on file paths.
        import wave

        import numpy

        with wave.open(wav, "rb") as handle:
            raw = handle.readframes(handle.getnframes())
        audio = numpy.frombuffer(raw, dtype=numpy.int16).astype(numpy.float32) / 32768.0
        model = WhisperModel(args.model, device="cpu", compute_type="int8")
        found, _info = model.transcribe(audio, vad_filter=True, beam_size=5)
        segments = [{"start": s.start, "end": s.end, "text": s.text} for s in found]

    blocks = paragraphs(segments)
    words = sum(len(text.split()) for _, text in blocks)
    spoken = sum(max(0.0, s["end"] - s["start"]) for s in segments)
    wpm = round(words / (duration / 60.0), 1) if duration else 0.0
    header = [
        "title: %s" % args.title, "id: %s" % args.id, "url: %s" % args.url,
        "upload_date: %s" % args.upload_date, "duration_s: %d" % round(duration),
        "views: ", "likes: ", "series: %s" % args.series, "tab: local",
        "words: %d" % words, "wpm: %s" % wpm, "---",
    ]
    body = ["[%s] %s" % (stamp(start), text) for start, text in blocks]
    transcript = os.path.join(target, args.id + ".txt")
    with open(transcript, "w", encoding="utf-8") as out:
        out.write("\n".join(header) + "\n" + "\n\n".join(body) + "\n")

    sheets = []
    if not args.no_frames:
        per_sheet = args.sheet_cols * args.sheet_rows
        pattern = os.path.join(target, args.id + ".frames-%02d.jpg")
        run([
            "ffmpeg", "-y", "-v", "error", "-i", args.video,
            "-vf", "fps=1/%s,scale=320:-2,tile=%dx%d" % (args.frames_every, args.sheet_cols, args.sheet_rows),
            "-q:v", "4", pattern,
        ])
        sheets = sorted(f for f in os.listdir(target) if f.startswith(args.id + ".frames-"))
        _ = per_sheet

    meta = {
        "id": args.id, "title": args.title, "duration_s": round(duration, 1), "words": words, "wpm": wpm,
        "speech_seconds": round(spoken, 1), "speech_share": round(spoken / duration, 2) if duration else 0,
        "frames_every_s": args.frames_every, "sheet_grid": "%dx%d" % (args.sheet_cols, args.sheet_rows),
        "sheets": sheets, "model": args.model,
    }
    with open(os.path.join(target, args.id + ".meta.json"), "w", encoding="utf-8") as out:
        json.dump(meta, out, indent=1)
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
