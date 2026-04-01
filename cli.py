#!/usr/bin/env python3
"""
CLI Entry Point – Empathy Engine
Usage:
    python cli.py "text here"
    python cli.py  (interactive mode)
"""

import sys
import os
import uuid
from emotion_detector import detect_emotion
from tts_engine import synthesize_speech


def run(text: str):
    print("\n" + "═" * 60)
    print("  🎙  EMPATHY ENGINE")
    print("═" * 60)
    print(f"  Input : {text}")

    result = detect_emotion(text)
    print(f"\n  Emotion    : {result['label']} {result['emoji']}")
    print(f"  Confidence : {result['confidence']:.1%}")
    print(f"  Intensity  : {result['intensity'].upper()}")

    out_dir = "output_audio"
    os.makedirs(out_dir, exist_ok=True)
    fname = f"{result['emotion']}_{uuid.uuid4().hex[:6]}.mp3"
    fpath = os.path.join(out_dir, fname)

    params = synthesize_speech(text, result, fpath)

    print(f"\n  Voice Parameters:")
    print(f"    Rate   : {params['rate']}×  ({'+' if params['rate']>=1 else ''}{(params['rate']-1)*100:.0f}%)")
    print(f"    Pitch  : {params['pitch_semitones']:+.1f} semitones")
    print(f"    Volume : {params['volume']}×  ({'+' if params['volume']>=1 else ''}{(params['volume']-1)*100:.0f}%)")
    print(f"\n  ✅  Audio saved → {fpath}")
    print("═" * 60 + "\n")

     # Try to auto-play on Linux/Mac
    if sys.platform == "darwin":
        os.system(f"afplay {fpath} &")
    elif sys.platform.startswith("linux"):
        os.system(f"mpg123 {fpath} 2>/dev/null || ffplay -nodisp -autoexit {fpath} 2>/dev/null &")


def main():
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
        run(text)
    else:
        print("\n🎙  Empathy Engine – Interactive Mode")
        print("   Type text and press Enter. Ctrl+C to quit.\n")
        while True:
            try:
                text = input("  > ").strip()
                if text:
                    run(text)
            except (KeyboardInterrupt, EOFError):
                print("\n  Goodbye!\n")
                break


if __name__ == "__main__":
    main()
