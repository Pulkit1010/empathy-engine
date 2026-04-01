"""
TTS Engine – Vocal Parameter Modulation
Supports: gTTS (primary, free), pyttsx3 (offline fallback)

Emotion → Voice Parameter Mapping:
┌─────────────┬────────────┬────────────┬─────────────────────────────────┐
│ Emotion     │ Speed      │ Pitch mod  │ Notes                           │
├─────────────┼────────────┼────────────┼─────────────────────────────────┤
│ joy         │ 1.15–1.40  │ +high      │ Fast, bright, energetic         │
│ frustrated  │ 0.85–1.05  │ -medium    │ Clipped, tense                  │
│ sad         │ 0.70–0.90  │ -high      │ Slow, low, heavy                │
│ surprised   │ 1.20–1.45  │ +very high │ Fast onset, high peak           │
│ anxious     │ 1.10–1.30  │ +low       │ Slightly rushed, unstable       │
│ calm        │ 0.90–1.00  │ neutral    │ Even, measured                  │
│ inquisitive │ 1.00–1.15  │ +medium    │ Rising inflection               │
│ neutral     │ 1.00       │ neutral    │ Default                         │
└─────────────┴────────────┴────────────┴─────────────────────────────────┘

Intensity multiplier: low=0.4, medium=0.7, high=1.0
"""

import os
import subprocess
import tempfile

# ---------------------------------------------------------------------------
# Base voice profile table
# format: (rate_delta_min, rate_delta_max, pitch_semitones_min, pitch_semitones_max)
# rate_delta is added to 1.0 baseline; intensity scales these deltas
# ---------------------------------------------------------------------------
VOICE_PROFILES = {
    "joy":         {"rate_delta": (0.15, 0.40), "pitch_st": (2, 5),   "volume_delta": (0.1,  0.25)},
    "frustrated":  {"rate_delta": (-0.15, 0.05),"pitch_st": (-3, -1), "volume_delta": (0.0,  0.15)},
    "sad":         {"rate_delta": (-0.30, -0.10),"pitch_st": (-5, -2), "volume_delta": (-0.2,-0.05)},
    "surprised":   {"rate_delta": (0.20, 0.45), "pitch_st": (4, 7),   "volume_delta": (0.15, 0.30)},
    "anxious":     {"rate_delta": (0.10, 0.30), "pitch_st": (0, 2),   "volume_delta": (0.0,  0.10)},
    "calm":        {"rate_delta": (-0.10, 0.0), "pitch_st": (-1, 0),  "volume_delta": (-0.1, 0.0)},
    "inquisitive": {"rate_delta": (0.0,  0.15), "pitch_st": (1, 3),   "volume_delta": (0.0,  0.10)},
    "neutral":     {"rate_delta": (0.0,  0.0),  "pitch_st": (0, 0),   "volume_delta": (0.0,  0.0)},
}

INTENSITY_SCALE = {"low": 0.35, "medium": 0.65, "high": 1.0}


def _interpolate(min_val, max_val, scale):
    return min_val + (max_val - min_val) * scale


def _compute_voice_params(emotion_result: dict) -> dict:
    """Compute final voice parameters based on emotion + intensity."""
    emotion = emotion_result.get("emotion", "neutral")
    intensity = emotion_result.get("intensity", "medium")
    profile = VOICE_PROFILES.get(emotion, VOICE_PROFILES["neutral"])
    scale = INTENSITY_SCALE.get(intensity, 0.65)

    rate_delta = _interpolate(*profile["rate_delta"], scale)
    pitch_st   = _interpolate(*profile["pitch_st"],   scale)
    vol_delta  = _interpolate(*profile["volume_delta"], scale)

    final_rate   = round(1.0 + rate_delta, 3)   # e.g. 1.28 = 28% faster
    final_volume = round(1.0 + vol_delta,  3)    # e.g. 1.20 = 20% louder
    final_pitch  = round(pitch_st, 2)            # semitones shift

    return {
        "rate":   final_rate,
        "pitch_semitones": final_pitch,
        "volume": final_volume,
    }


# ---------------------------------------------------------------------------
# gTTS + ffmpeg pipeline (primary)
# ---------------------------------------------------------------------------

def _synth_gtts(text: str, params: dict, output_path: str) -> bool:
    """
    1. Generate base mp3 via gTTS
    2. Apply tempo/pitch via ffmpeg (atempo + asetrate)
    Returns True on success.
    """
    try:
        from gtts import gTTS
    except ImportError:
        return False

    # Write base audio to temp file
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        tts = gTTS(text=text, lang="en", slow=False)
        tts.save(tmp_path)
    except Exception as e:
        print(f"[gTTS] Error: {e}")
        os.unlink(tmp_path)
        return False

    # Build ffmpeg filter chain
    rate   = params["rate"]
    pitch  = params["pitch_semitones"]
    volume = params["volume"]

    # atempo must be 0.5–2.0; chain multiple filters for extreme values
    def build_atempo(r):
        filters = []
        while r > 2.0:
            filters.append("atempo=2.0")
            r /= 2.0
        while r < 0.5:
            filters.append("atempo=0.5")
            r /= 0.5
        filters.append(f"atempo={r:.4f}")
        return ",".join(filters)

    atempo_chain = build_atempo(rate)

    # Pitch shift via asetrate: multiply sample rate by 2^(semitones/12)
    import math
    pitch_factor = 2 ** (pitch / 12.0)
    # asetrate changes pitch + tempo; compensate tempo with atempo
    pitch_filter = (
        f"asetrate=24000*{pitch_factor:.6f},"
        f"aresample=24000,"
        f"atempo={1/pitch_factor:.6f}"
        if pitch != 0 else ""
    )

    volume_filter = f"volume={volume:.3f}"

    # Combine filters
    all_filters = [f for f in [atempo_chain, pitch_filter, volume_filter] if f]
    af_string = ",".join(all_filters)

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-i", tmp_path,
        "-af", af_string,
        "-codec:a", "libmp3lame",
        output_path
    ]

    try:
        result = subprocess.run(
            ffmpeg_cmd, capture_output=True, text=True, timeout=30
        )
        success = result.returncode == 0
        if not success:
            print(f"[ffmpeg] Error: {result.stderr[-300:]}")
        return success
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        print(f"[ffmpeg] Not available or timed out: {e}")
        # If ffmpeg unavailable, just copy base audio
        import shutil
        shutil.copy(tmp_path, output_path)
        return True
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------------------------------------------------------------------------
# pyttsx3 offline fallback
# ---------------------------------------------------------------------------

def _synth_pyttsx3(text: str, params: dict, output_path: str) -> bool:
    try:
        import pyttsx3
    except ImportError:
        return False

    try:
        engine = pyttsx3.init()
        # pyttsx3 rate: default ~160 wpm
        wpm = int(160 * params["rate"])
        engine.setProperty("rate", wpm)
        engine.setProperty("volume", min(params["volume"], 1.0))
        # Save to wav first, then rename
        wav_path = output_path.replace(".mp3", ".wav")
        engine.save_to_file(text, wav_path)
        engine.runAndWait()
        if os.path.exists(wav_path):
            os.rename(wav_path, output_path)
        return os.path.exists(output_path)
    except Exception as e:
        print(f"[pyttsx3] Error: {e}")
        return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def synthesize_speech(text: str, emotion_result: dict, output_path: str) -> dict:
    """
    Main synthesis function.
    Returns the voice_params dict that was used.
    """
    params = _compute_voice_params(emotion_result)

    print(f"[TTS] Emotion={emotion_result['label']} | Intensity={emotion_result['intensity']}")
    print(f"[TTS] Voice params: rate={params['rate']}, pitch={params['pitch_semitones']}st, vol={params['volume']}")

    # Try gTTS first, then pyttsx3
    if not _synth_gtts(text, params, output_path):
        print("[TTS] gTTS failed, trying pyttsx3 fallback...")
        if not _synth_pyttsx3(text, params, output_path):
            # Last resort: write a silence placeholder so the API doesn't crash
            _write_silence(output_path)
            print("[TTS] All engines failed. Wrote silence placeholder.")

    return params


def _write_silence(path: str):
    """Write a minimal silent MP3 so the endpoint can still return a file."""
    # 1-second silence using ffmpeg if available
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
             "-t", "1", "-q:a", "9", "-acodec", "libmp3lame", path],
            capture_output=True, timeout=10
        )
    except Exception:
        # Write empty bytes as last resort
        with open(path, "wb") as f:
            f.write(b"")


# ---------------------------------------------------------------------------
# CLI test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from emotion_detector import detect_emotion
    test_cases = [
        ("I just got promoted! This is the best day of my life!", "test_joy.mp3"),
        ("This is broken again. I can't take this anymore.", "test_frustrated.mp3"),
        ("The meeting is scheduled for 3pm.", "test_neutral.mp3"),
    ]
    for text, fname in test_cases:
        er = detect_emotion(text)
        print(f"\nSynthesizing: {text[:60]}...")
        p = synthesize_speech(text, er, fname)
        print(f"Saved → {fname}  |  params={p}")
