# 🎙 Empathy Engine

> A service that dynamically modulates vocal characteristics of synthesized speech based on the detected emotion of the source text.

---

## Features

- **7 Emotion Classes**: Joy, Frustrated, Sad, Surprised, Anxious, Calm, Inquisitive
- **Intensity Scaling**: Low / Medium / High — modulation degree scales with confidence + punctuation cues
- **3 Vocal Parameters**: Rate (speed), Pitch (semitones), Volume
- **Web UI**: Paste text → click Synthesize → audio plays inline
- **CLI Mode**: Run from terminal for quick tests
- **Dual TTS Pipeline**: gTTS + ffmpeg (primary) → pyttsx3 (offline fallback)

---

## Architecture

```
Input Text
    │
    ▼
┌─────────────────────┐
│  Emotion Detector   │  ← VADER + Lexicon scoring
│  emotion_detector.py│    → label, confidence, intensity
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Voice Profile Table│  → rate, pitch, volume deltas per emotion
│  tts_engine.py      │  × intensity scale factor
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  gTTS → ffmpeg      │  → atempo + asetrate + volume filter
│  (pyttsx3 fallback) │
└─────────────────────┘
    │
    ▼
  audio.mp3  ← served to browser / saved locally
```

---

## Setup

### 1. Prerequisites

- Python 3.9+
- **ffmpeg** installed and on PATH (for pitch/rate modulation):
  ```bash
  # macOS
  brew install ffmpeg
  # Ubuntu/Debian
  sudo apt install ffmpeg
  # Windows
  winget install ffmpeg
  ```

### 2. Install Python dependencies

```bash
cd empathy-engine
pip install -r requirements.txt
```

### 3. Run the Web App

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in browser.

### 4. CLI Mode

```bash
# Single text argument
python cli.py "I just got promoted! This is the best day of my life!"

# Interactive mode
python cli.py
```

---

## Emotion → Voice Mapping

| Emotion     | Rate    | Pitch      | Volume  | Rationale                          |
|-------------|---------|------------|---------|------------------------------------|
| Joy         | +15–40% | +2 to +5st | +10–25% | Energetic, bright, fast            |
| Frustrated  | −15–+5% | −3 to −1st | 0–+15%  | Clipped, tense, low                |
| Sad         | −30–10% | −5 to −2st | −20–5%  | Slow, heavy, quiet                 |
| Surprised   | +20–45% | +4 to +7st | +15–30% | Fast onset, high pitch burst       |
| Anxious     | +10–30% | 0 to +2st  | 0–+10%  | Rushed, slightly higher            |
| Calm        | −10–0%  | −1 to 0st  | −10–0%  | Even, measured                     |
| Inquisitive | 0–+15%  | +1 to +3st | 0–+10%  | Rising inflection, curious tone    |

Intensity multipliers: **Low** = 0.35×, **Medium** = 0.65×, **High** = 1.0×

---

## Design Choices


Relying solely on VADER only gives a generic Positive/Negative/Neutral compound score, which isn't granular enough for nuanced vocal changes. For instance, both "Anxious" and "Frustrated" yield negative VADER scores, but they require entirely different voice parameters (anxious is fast/high, frustrated is slow/low). By building a custom keyword lexicon layer to run alongside VADER, the engine can accurately identify 7 distinct emotional states while remaining lightweight enough to run without a GPU.

### Why ffmpeg for modulation?

`pyttsx3` natively exposes `rate` and `volume` but has no pitch control. By routing gTTS output through ffmpeg's `atempo` + `asetrate` filter chain, we get precise, independent control of all three parameters.

### Intensity Scaling

Rather than a binary emotion switch, confidence + punctuation cues (exclamation marks, ALL CAPS) produce a continuous intensity score. This means "This is good" and "THIS IS THE BEST NEWS EVER!!!" both register as Joy but with dramatically different modulation magnitudes.

###0vercoming Audio Distortions (The 24kHz vs 44.1kHz Mismatch)

A major technical hurdle during development was preventing severe pitch distortion when manipulating the audio via ffmpeg. The gTTS library generates MP3 files at a 24,000 Hz sample rate. Initially, forcing the asetrate filter to a standard CD-quality 44,100 Hz caused the audio to play back too fast (the "chipmunk effect"). The solution required strictly matching the asetrate and aresample variables to the native 24,000 Hz baseline before applying the pitch factor mathematics, ensuring natural-sounding emotion modulations.