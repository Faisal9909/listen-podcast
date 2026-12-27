"""Voice one prepared chapter: voice_chapter.py books/<dir>/NN.json incoming/<prefix>-NN

The online voice sometimes closes a stream early without an error, which silently drops the end of
a passage. Every passage is therefore checked against the voice's own sentence marks, retried when
incomplete, and the chapter fails instead of being saved with words missing.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import build

CHUNK = 700  # short passages rarely get cut off
ATTEMPTS = 12
TIMEOUT = 90
PARALLEL = 4
PAUSE_SECONDS = 5  # a line holding only "..." gives the listener time to think
BYTES_PER_SECOND = 6000  # the voice sends 48 kbps


def letters(text):
    return len(re.findall(r"[^\W_]", text))


def problem(text, audio, marks):
    """Why this recording is incomplete, or None."""
    if not audio or not marks:
        return "no audio"
    spoken = letters(" ".join(m["text"] for m in marks))
    if spoken < 0.97 * letters(text):
        return f"text covered {spoken}/{letters(text)}"
    end = max(m["offset"] + m["duration"] for m in marks) / 1e7
    if len(audio) / BYTES_PER_SECOND < end - 0.5:
        return f"audio {len(audio) / BYTES_PER_SECOND:.1f}s of {end:.1f}s"
    return None


async def record(text, voice, rate):
    import edge_tts

    audio, marks = bytearray(), []
    async for event in edge_tts.Communicate(
        text, voice, rate=rate, boundary="SentenceBoundary", proxy=os.environ.get("HTTPS_PROXY")
    ).stream():
        if event["type"] == "audio":
            audio.extend(event["data"])
        else:
            marks.append(event)
    return bytes(audio), marks


async def voice_all(chunks, voice, rate):
    gate = asyncio.Semaphore(PARALLEL)

    async def one(i, text):
        async with gate:
            for attempt in range(1, ATTEMPTS + 1):
                try:
                    audio, marks = await asyncio.wait_for(record(text, voice, rate), TIMEOUT)
                    why = problem(text, audio, marks)
                except Exception as exc:  # noqa: BLE001 - edge-tts raises several types
                    why = type(exc).__name__
                if why is None:
                    return audio
                print(f"  passage {i}/{len(chunks)} attempt {attempt}: {why}", flush=True)
                await asyncio.sleep(min(3 * attempt, 20))
        raise RuntimeError(f"passage {i} still incomplete after {ATTEMPTS} attempts")

    return await asyncio.gather(*(one(i, c) for i, c in enumerate(chunks, 1)))


def silence(seconds):
    return subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(seconds),
         "-b:a", "48k", "-write_xing", "0", "-f", "mp3", "-"], capture_output=True, check=True).stdout


def main(src, base):
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    voice = build.VOICE_AR if build.is_arabic(data["text"]) else build.VOICE_EN
    parts = [build.split_chunks(build.clean_for_speech(p), CHUNK) for p in re.split(r"\n\.\.\.\n", data["text"])]
    recorded = iter(asyncio.run(voice_all([c for p in parts for c in p], voice, data.get("rate") or build.RATE)))
    mp3 = Path(base + ".mp3")
    mp3.parent.mkdir(exist_ok=True)
    mp3.write_bytes(silence(PAUSE_SECONDS).join(b"".join(next(recorded) for _ in p) for p in parts))
    build.shrink(mp3)
    Path(base + ".json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(base, round(mp3.stat().st_size / 1e6, 1), "MB", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
