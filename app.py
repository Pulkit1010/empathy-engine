from flask import Flask, render_template, request, jsonify, send_file
import os
import uuid
import json
from emotion_detector import detect_emotion
from tts_engine import synthesize_speech

app = Flask(__name__)
AUDIO_DIR = "static/audio"
os.makedirs(AUDIO_DIR, exist_ok=True)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/synthesize", methods=["POST"])
def synthesize():
    data = request.get_json()
    text = data.get("text", "").strip()
    if not text:
        return jsonify({"error": "No text provided"}), 400

    # Step 1: Detect emotion
    emotion_result = detect_emotion(text)

    # Step 2: Synthesize speech with modulated parameters
    filename = f"{uuid.uuid4().hex}.mp3"
    filepath = os.path.join(AUDIO_DIR, filename)
    voice_params = synthesize_speech(text, emotion_result, filepath)

    return jsonify({
        "emotion": emotion_result["label"],
        "confidence": round(emotion_result["confidence"], 3),
        "intensity": emotion_result["intensity"],
        "voice_params": voice_params,
        "audio_url": f"/static/audio/{filename}"
    })

@app.route("/audio/<filename>")
def serve_audio(filename):
    return send_file(os.path.join(AUDIO_DIR, filename), mimetype="audio/mpeg")

if __name__ == "__main__":
    app.run(debug=True, port=5000)
