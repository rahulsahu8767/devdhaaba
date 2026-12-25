"""Hindi teacher voice with edge-tts (free). Each say-line becomes its own clip so slides can
change exactly when the line starts. Lines are made 3 at a time, with retries and a backup voice."""
import asyncio
import logging
import random
import subprocess
from pathlib import Path

import numpy as np

log = logging.getLogger("voice")
SR = 24000
VOICE = "en-US-BrianMultilingualNeural"  # most human-sounding male voice that reads all of Hindi + English
RATE = "+18%"
POLISH = "highpass=f=70,equalizer=f=150:t=q:w=1.2:g=2,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120"


def _decode(path: Path, filt: str = "") -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-i", str(path)] + (["-af", filt] if filt else []) + \
          ["-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


async def _one(text: str, out: Path, sem: asyncio.Semaphore, rate: str) -> np.ndarray:
    import edge_tts
    async with sem:
        if out.exists() and out.stat().st_size > 2000:  # re-run: reuse the clip
            try:
                return _decode(out, POLISH)
            except Exception:  # noqa: BLE001
                pass
        for attempt in range(8):  # always the same voice: one teacher for the whole course
            try:
                await edge_tts.Communicate(text, VOICE, rate=rate).save(str(out))
                a = _decode(out, POLISH)
                if len(a) > SR * 0.2:
                    loud = np.nonzero(np.abs(a) > 0.01)[0]
                    return a[max(0, loud[0] - 400): loud[-1] + 1200] if len(loud) else a
            except Exception as exc:  # noqa: BLE001 - edge-tts is flaky from cloud IPs
                log.warning("tts retry %d: %s", attempt + 1, type(exc).__name__)
            await asyncio.sleep(3 * (attempt + 1))
    log.warning("line skipped (no audio): %s", text[:60])
    return np.zeros(int(SR * 0.5), dtype=np.float32)


async def _all(lines: list[str], work: Path, rate: str) -> list[np.ndarray]:
    sem = asyncio.Semaphore(3)
    import hashlib
    key = lambda t: hashlib.sha1(f"{VOICE}|{rate}|{t}".encode()).hexdigest()[:16]  # cache by text, not position
    return await asyncio.gather(*[_one(t, work / f"{key(t)}.mp3", sem, rate) for t in lines])


def speak(scenes: list[dict], work: Path, rate: str = RATE, seed: int = 0) -> tuple[np.ndarray, list[list[float]]]:
    """Returns (audio, timings) where timings[scene] = start time of each say-line (+ scene end)."""
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    lines = [ln["hi"] for s in scenes for ln in s["say"]]
    clips = asyncio.run(_all(lines, work, rate))
    pieces, timings, t, k = [np.zeros(int(SR * 0.6), dtype=np.float32)], [], 0.6, 0
    for s in scenes:
        starts = []
        for _ in s["say"]:
            starts.append(t)
            gap = rng.uniform(0.12, 0.24)
            pieces += [clips[k], np.zeros(int(SR * gap), dtype=np.float32)]
            t += len(clips[k]) / SR + gap
            k += 1
        tail = 0.45 if s.get("type") == "code" else 0.25  # a breath to look at code
        pieces.append(np.zeros(int(SR * tail), dtype=np.float32))
        t += tail
        timings.append(starts + [t])
    audio = np.concatenate(pieces)
    return audio / max(1e-6, np.abs(audio).max()) * 0.9, timings


def write_wav(path: Path, audio: np.ndarray) -> None:
    import wave
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
