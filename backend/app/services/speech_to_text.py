"""
Self-hosted speech-to-text via faster-whisper -- the open Whisper model
weights running locally (MIT-licensed, no per-request API cost, no
commercial-use restriction), matching the project's TTS-side plan to run
voice models on the client's own GPU at production. Defaults to CPU/int8
(see config.py) so it also runs on a weak dev machine for testing; set
WHISPER_DEVICE=cuda there once deployed onto real GPU hardware.

Lebanese Arabic code-switched with English (e.g. "شو بتقدمو courses؟")
proved to be a hard, reproducible ceiling for this model at every size,
confirmed via direct side-by-side testing (small/medium/large-v3 all
failed the same way; large-v3 wasn't even measurably better). A
community fine-tune built specifically for Arabic-English code-switching
solves it -- but it's GPL-3.0, unlike everything else here, so its
weights are never loaded in this process or shipped with this repo.
Instead it runs as ITS OWN isolated service (see arabic-stt-service/,
outside this repo entirely) that this module calls over the network --
the accepted safer pattern for using a GPL component without a client's
own product inheriting copyleft obligations. See
ARABIC_STT_SERVICE_URL's own docstring in config.py.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

import httpx
from faster_whisper import WhisperModel

from app.config import settings

# Every real student here speaks Arabic or English -- there is no other
# legitimate language for this app to ever receive. Real bug found via
# manual testing: a short/unclear recording came back as fluent-sounding
# Polish ("Tak, mam ukipnę kęca żarantką.") -- a well-documented Whisper
# failure mode on weak-signal audio (see _run's no-VAD fallback docstring
# for the closely related "You"-from-silence hallucination this project
# already hit once).
_PLAUSIBLE_LANGUAGES = {"ar", "en"}

# The SAME underlying hallucination doesn't always land on an implausible
# language, though -- reproduced directly with ~0.4s of quiet noise:
# Whisper confidently returned "Thank you." tagged as English (a perfectly
# plausible language, so _PLAUSIBLE_LANGUAGES alone lets it straight
# through). What it does NOT hide is its own confidence: that exact
# segment came back with no_speech_prob=0.930 (it "knows" this probably
# isn't speech) against 0.001 for genuine real speech in the same test --
# a huge, clean separation. Whisper still emits text either way (this
# field is informational, not a generation gate), so nothing downstream
# gets that signal unless a caller actually checks it. 0.6 sits well below
# the hallucination reading and well above real speech's.
_NO_SPEECH_PROB_THRESHOLD = 0.6


@lru_cache(maxsize=1)
def _model() -> WhisperModel:
    # Loaded once per process, on first real request -- not at import time --
    # so the (large, one-time) model download/load never delays app startup
    # or happens in a process that never actually receives a voice message.
    return WhisperModel(
        settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def _run(audio_path: str, vad_filter: bool) -> tuple[str, str, float]:
    # task="transcribe" pinned explicitly -- see the external service's own
    # identical fix (arabic-stt-service/app.py) for the real bug this
    # closes: without it pinned, a Whisper model can silently TRANSLATE
    # instead of transcribing (confirmed there: Arabic speech came back as
    # fluent English). That's a plausible real explanation for a since-
    # unconfirmed local-model incident that looked like hallucination
    # (Arabic audio, Polish-looking output) -- translation drift into the
    # wrong language reads identically to hallucination from the output
    # alone, and this local model was never explicitly pinned before now.
    segments, info = _model().transcribe(audio_path, vad_filter=vad_filter, task="transcribe")
    segments = list(segments)  # a generator otherwise -- consumed once for text, once for confidence
    text = " ".join(segment.text.strip() for segment in segments).strip()
    no_speech_prob = max((s.no_speech_prob for s in segments), default=0.0)
    return text, info.language, no_speech_prob


def _try_external_service(audio_path: str) -> Optional[tuple[str, str]]:
    """
    None whenever the service isn't configured, unreachable, or errors --
    every caller treats that as "fall back to the local model", never as
    a hard failure. Real infra (this service down/unreachable) should
    degrade voice quality on hard Arabic phrases, not break voice input
    entirely.
    """
    if not settings.arabic_stt_service_url:
        return None
    try:
        with open(audio_path, "rb") as f:
            response = httpx.post(
                f"{settings.arabic_stt_service_url}/transcribe",
                files={"file": (Path(audio_path).name, f, "application/octet-stream")},
                # Already known from the local pass (that's why this is being
                # called at all) -- pinning it here skips a second, less
                # certain language guess inside the external model too.
                params={"language": "ar"},
                timeout=60.0,
            )
        response.raise_for_status()
        data = response.json()
        return data["text"], data["language"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        print(f"[speech_to_text] external service call failed: {exc!r}")
        return None


def transcribe(audio_path: str) -> tuple[str, str]:
    """Returns (text, language_code) -- language_code is Whisper's own
    detected ISO 639-1 code (e.g. "en", "ar"), not something guessed
    separately. vad_filter strips silence/non-speech so a short recording
    with dead air at the start/end doesn't get hallucinated text.

    Real bug found via manual (live, real-mic) testing: a genuine short
    voice message came back completely empty -- VAD wrongly classified it
    as non-speech and threw the whole thing away, no fallback, so a real
    recording produced nothing at all. Reproduced the same failure
    against an automated re-run of an identical clip that had transcribed
    correctly moments before -- confirms it's VAD being too aggressive on
    a short/quiet clip, not a fluke specific to one recording. Retrying
    without VAD only on that empty-result path costs nothing on the
    common case (VAD's silence-trimming still runs first, every time) and
    guarantees real speech is never silently discarded just because VAD
    misjudged it.

    The local model always runs first, even when the external service is
    configured -- it's the cheap, fast path (small/MIT, seconds not tens
    of seconds), and it's already known to be fine for English and for
    everyday Arabic (see module docstring: the failure mode is
    specifically Lebanese Arabic code-switched with English). Escalating
    to the external service only when THIS result comes back detected as
    Arabic means the extra latency is paid only on the turns that
    actually need it, not on every voice message regardless of language.
    """
    text, language, no_speech_prob = _run(audio_path, vad_filter=True)
    if not text:
        text, language, no_speech_prob = _run(audio_path, vad_filter=False)
    print(f"[speech_to_text] local pass: language={language!r} no_speech_prob={no_speech_prob:.3f} text={text!r}")

    if text and (language not in _PLAUSIBLE_LANGUAGES or no_speech_prob > _NO_SPEECH_PROB_THRESHOLD):
        print(f"[speech_to_text] rejecting likely hallucination (language={language!r}, no_speech_prob={no_speech_prob:.3f})")
        return "", language

    if language == "ar":
        external = _try_external_service(audio_path)
        if external and external[0]:
            print(f"[speech_to_text] escalated -> external: {external[0]!r}")
            return external
        print("[speech_to_text] escalation skipped/failed, using local result")

    return text, language
