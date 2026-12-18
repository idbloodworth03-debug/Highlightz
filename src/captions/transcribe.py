"""
Auto-captions — Whisper on the droplet.

THE CONSTRAINT THAT SHAPES EVERYTHING HERE: this runs on the same 1 vCPU that
is already running a streamlink+ffmpeg audio meter for every monitored channel.
Clip detection is the product; captioning is a convenience. If the two ever
compete, detection has to win, because a missed highlight is a broken promise
and a slow caption is only a slow caption.

So:
  * ONE transcription at a time, process-wide (`_slot`). Not per user — per
    process. Two concurrent runs on one core makes both slow AND starves the
    meters.
  * `cpu_threads=1`. Left to itself CTranslate2 grabs every core it can see,
    which on a single-core box means it grabs the only one.
  * The model is loaded LAZILY and only once. Loading costs seconds and a few
    hundred MB of a 2 GB box; a user who never asks for captions should never
    pay for it.
  * A hard timeout, so a pathological file cannot pin the core indefinitely.

The Whisper call itself is isolated in `_run_whisper` so everything around it
— queueing, storage, the API, the concurrency limit — is testable without the
model. The model could not be downloaded in the dev container (the egress
proxy blocks the weights host), so **that one function is unverified here and
must be confirmed on prod**; `python -m src.captions.transcribe --selftest`
does exactly that.
"""

import asyncio
import functools
import json
import subprocess
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path

import structlog

from config.settings import settings
from src import language as _language

log = structlog.get_logger(__name__)

# Process-wide: only one clip is ever transcribed at a time. See module docs.
_slot = asyncio.Semaphore(1)
_model = None           # settings.captions_model: English accounts
_ml_model = None        # settings.captions_model_multilingual: every other language
_model_lock = asyncio.Lock()


@dataclass
class Segment:
    start: float
    end: float
    text: str
    # Per-word timings, [start, end, word], when Whisper produced them. The
    # editor uses these to light up the word being spoken — the thing that
    # separates a burned-in caption from a subtitle. Empty when the cue was
    # kept whole because the segment had no word timings.
    words: list = field(default_factory=list)


# Cue shaping. Whisper returns SENTENCE-level segments — a 30s clip of someone
# talking without pausing can come back as a single segment covering the whole
# clip, which renders as one caption that never changes. That is technically a
# correct transcript and useless as captions. So the words get regrouped into
# short cues that turn over as the person speaks (the style every short-form
# platform uses). These bounds are what "punchy" means here; raising them makes
# captions read more like subtitles.
_MAX_CUE_WORDS = 4
_MAX_CUE_S = 1.6
_MAX_GAP_S = 0.5        # a pause this long ends a cue rather than spanning it
_SENTENCE_END = ".?!"


def _cues_from_words(segments) -> list[Segment]:
    """Regroup word-level timings into short caption cues.

    Falls back to the whole segment when a segment has no word timings — better
    a long-but-true caption than invented timings.
    """
    cues: list[Segment] = []
    cur: list[tuple[float, float, str]] = []

    def flush():
        if not cur:
            return
        cues.append(Segment(round(cur[0][0], 2), round(cur[-1][1], 2),
                            " ".join(w for _, _, w in cur),
                            [[round(a, 2), round(b, 2), w] for a, b, w in cur]))
        cur.clear()

    for seg in segments:
        words = getattr(seg, "words", None) or []
        if not words:
            flush()
            txt = (getattr(seg, "text", "") or "").strip()
            if txt:
                cues.append(Segment(round(seg.start, 2), round(seg.end, 2), txt))
            continue
        for w in words:
            txt = (getattr(w, "word", "") or "").strip()
            if not txt:
                continue
            if cur and (w.start - cur[-1][1] > _MAX_GAP_S
                        or len(cur) >= _MAX_CUE_WORDS
                        or w.end - cur[0][0] > _MAX_CUE_S):
                flush()
            cur.append((w.start, w.end, txt))
            if txt[-1] in _SENTENCE_END:
                flush()
        flush()     # never let a cue straddle two segments
    flush()
    return cues


def captions_path(video_path: Path) -> Path:
    """Captions live beside the video they describe, so deleting the upload's
    directory takes them with it and nothing is orphaned."""
    return video_path.with_suffix(video_path.suffix + ".captions.json")


def extract_audio(video: Path, out_wav: Path, timeout: float = 60.0) -> None:
    """Video -> 16 kHz mono WAV, which is exactly what Whisper wants.

    Downmixing here rather than letting Whisper do it keeps the expensive
    process fed with the smallest possible input.
    """
    cmd = [settings.ffmpeg_path, "-nostdin", "-y", "-i", str(video),
           "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(out_wav)]
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if proc.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size == 0:
        raise RuntimeError(
            "Could not read audio from that clip"
            + (f" ({proc.stderr.decode(errors='replace')[-160:]})" if proc.stderr else ""))


def model_for(language: str) -> str:
    """Which model captions `language`. English keeps the English-only model
    the defaults were tuned on; any other language needs the multilingual
    one, because an .en model given Spanish writes English."""
    return (settings.captions_model if _language.normalize(language) == "en"
            else settings.captions_model_multilingual)


def _load_model(name: str | None = None):
    """Import and construct a model. Kept separate so tests can replace it
    without faster-whisper being installed at all."""
    from faster_whisper import WhisperModel
    return WhisperModel(
        name or settings.captions_model,
        device="cpu",
        compute_type="int8",        # 4x smaller and faster than float32 on CPU
        cpu_threads=1,              # never take the only core
        download_root=str(Path(settings.local_storage_path) / "models"),
    )


def _run_whisper(wav: Path, vad: bool | None = None, *, model=None,
                 beam: int | None = None,
                 prompt: str | None = None,
                 language: str | None = None) -> tuple[list[Segment], str]:
    """The only part that touches Whisper. Synchronous and CPU-bound — callers
    run it in an executor.

    `vad` overrides the setting; used by the A/B in
    src/maintenance/caption_vad_test.py so the choice can be made against a
    real clip instead of by argument.

    `language` other than English (the account's, src/language.py) uses the
    multilingual model with that language FORCED rather than detected, and
    no default prompt: the prompt is an English sentence, and it pulls a
    transcript toward English.

    UNVERIFIED IN DEV: the weights host is unreachable from the dev container,
    so this path has never actually executed there. Confirm on prod with
    `python -m src.captions.transcribe --selftest` (add `--language es` for
    the multilingual model) before trusting it.
    """
    global _model, _ml_model
    other = _language.normalize(language) != "en"
    # `model` is for the comparison tool, which needs several sizes in one
    # process. The service path passes nothing and keeps one cached model per
    # kind: the English one, and the multilingual one only once it is needed.
    if model is None:
        if other:
            if _ml_model is None:
                _ml_model = _load_model(settings.captions_model_multilingual)
            model = _ml_model
        else:
            if _model is None:
                _model = _load_model()
            model = _model
    if prompt is None:
        prompt = "" if other else settings.captions_initial_prompt
    forced = {"language": _language.normalize(language)} if other else {}
    segs, info = model.transcribe(
        str(wav),
        # Greedy (1) by default — cheaper, and less accurate. See
        # config/settings.py; src/maintenance/caption_model_test.py measures
        # what raising it actually buys on a real clip.
        beam_size=max(1, int(beam or settings.captions_beam_size)),
        initial_prompt=prompt or None,
        # See config/settings.py: VAD discards audio before transcription, so a
        # false negative silently deletes speech. Default off.
        vad_filter=settings.captions_vad if vad is None else vad,
        condition_on_previous_text=False,   # stops one bad guess cascading
        word_timestamps=True,        # REQUIRED: segment timings alone give one
                                     # caption for the whole clip (see _cues_from_words)
        **forced,
    )
    out = _cues_from_words(segs)
    return out, getattr(info, "language", "") or ""


async def transcribe(video: Path, on_progress=None, language: str = "en") -> dict:
    """Caption one clip, in `language` (the account's). Returns the payload
    that gets stored and served.

    Serialised process-wide: a second caller waits rather than competing for
    the core with the first one AND with live clip detection.
    """
    if not video.exists():
        raise RuntimeError("That clip is no longer on disk.")
    language = _language.normalize(language)
    wav = video.with_suffix(".caption.wav")
    # English makes exactly the call it always has; another language names
    # itself, which picks the multilingual model and forces the language.
    run = (functools.partial(_run_whisper, wav) if language == "en"
           else functools.partial(_run_whisper, wav, language=language))

    async with _slot:
        started = time.time()
        try:
            if on_progress:
                await on_progress(10, "extracting audio")
            await asyncio.get_running_loop().run_in_executor(
                None, extract_audio, video, wav)

            if on_progress:
                await on_progress(30, "transcribing")
            segs, lang = await asyncio.wait_for(
                asyncio.get_running_loop().run_in_executor(None, run),
                timeout=settings.captions_timeout_s,
            )
        except asyncio.TimeoutError:
            raise RuntimeError(
                f"Captioning took longer than {settings.captions_timeout_s}s and was "
                "stopped so it couldn't slow down clip detection.")
        finally:
            wav.unlink(missing_ok=True)

        payload = {
            "segments": [asdict(s) for s in segs],
            "language": lang or language,
            "model": model_for(language),
            "created_at": time.time(),
            "took_s": round(time.time() - started, 1),
        }
        log.info("captions_done", video=video.name, segments=len(segs),
                 took_s=payload["took_s"], language=lang)
        return payload


def save(video: Path, payload: dict) -> None:
    p = captions_path(video)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(p)          # atomic: never serve a half-written caption file


# ── Fixing the words (the editor's "Fix words", owner 2026-12-18) ───────────
# Whisper mishears names and slang. The person fixes a line's text; its
# timing stays, and when the line had word timings the new words share its
# span evenly, so the spoken-word highlight still moves through the line.
# Only the text is taken from the browser: the number of lines and every
# timing are the server's own.

MAX_CUE_CHARS = 200


def retime(cue: dict, text: str) -> dict:
    """`cue` with `text` in place of its words. Unchanged text keeps the real
    word timings; changed text spreads its words over the cue's span."""
    text = " ".join(str(text or "").split())[:MAX_CUE_CHARS]
    if text == cue.get("text", ""):
        return dict(cue)
    out = {**cue, "text": text}
    if cue.get("words"):
        ws = text.split(" ") if text else []
        a, b = float(cue["start"]), float(cue["end"])
        step = (b - a) / len(ws) if ws else 0.0
        out["words"] = [[round(a + i * step, 3), round(a + (i + 1) * step, 3), w]
                        for i, w in enumerate(ws)]
    return out


def apply_text_edits(payload: dict, texts: list) -> dict:
    """The caption file with each line's text replaced by `texts`, in order.
    Raises ValueError when the lines do not match the file's."""
    segs = payload.get("segments") or []
    if not isinstance(texts, list) or len(texts) != len(segs):
        raise ValueError("The captions changed. Reopen the clip and try again.")
    if not all(isinstance(t, str) for t in texts):
        raise ValueError("Each line must be text.")
    return {**payload, "segments": [retime(c, t) for c, t in zip(segs, texts)], "edited": True}


def load(video: Path) -> dict | None:
    p = captions_path(video)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def load_for(video: Path, language: str) -> dict | None:
    """The cached captions, only if they are in `language`. Captions made
    before an account switched language are made again in the new one,
    instead of every later edit reusing the English (luclips, 2026-10-21).
    A file from before the language was recorded was made by base.en."""
    payload = load(video)
    if payload and (payload.get("language") or "en") == _language.normalize(language):
        return payload
    return None


def _selftest(language: str = "en") -> int:
    """Prove on PROD that the model loads and transcribes — the one thing the
    dev container cannot check. `--language es` (any non-English) loads the
    multilingual model, which also downloads it ahead of the first account
    that needs it."""
    import wave, math, struct, tempfile
    language = _language.normalize(language)
    print(f"model={model_for(language)} language={language} timeout={settings.captions_timeout_s}s")
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "tone.wav"
        with wave.open(str(wav), "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
            w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 12.0)))
                                   for i in range(16000 * 2)))
        t0 = time.time()
        try:
            segs, lang = _run_whisper(wav, language=language)
        except Exception as exc:
            print(f"FAILED: {type(exc).__name__}: {exc}")
            print("If this is a download error, the droplet cannot reach the "
                  "weights host; pre-fetch the model or check egress.")
            return 1
    print(f"OK — model loaded and ran in {time.time() - t0:.1f}s "
          f"({len(segs)} segments from a 2s test tone, lang={lang!r})")
    print("A tone has no speech, so 0 segments here is the correct result.")
    return 0


if __name__ == "__main__":
    import sys
    lang = sys.argv[sys.argv.index("--language") + 1] if "--language" in sys.argv[:-1] else "en"
    raise SystemExit(_selftest(lang) if "--selftest" in sys.argv else
                     print("usage: python -m src.captions.transcribe --selftest [--language es]") or 2)
