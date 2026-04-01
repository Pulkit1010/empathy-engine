"""
Emotion Detection Module
Uses VADER for sentiment + keyword-based nuanced emotion classification.
Falls back gracefully if vaderSentiment is not installed.
"""

import re

# Emotion keyword lexicons
EMOTION_LEXICONS = {
    "joy": [
        "happy", "excited", "wonderful", "fantastic", "amazing", "great", "love",
        "celebrate", "thrilled", "delighted", "ecstatic", "elated", "overjoyed",
        "brilliant", "excellent", "awesome", "best", "promotion", "won", "success"
    ],
    "frustrated": [
        "angry", "annoyed", "frustrated", "furious", "rage", "hate", "terrible",
        "awful", "horrible", "worst", "unacceptable", "ridiculous", "absurd",
        "broken", "failed", "useless", "pathetic", "disgusted", "outraged"
    ],
    "sad": [
        "sad", "depressed", "unhappy", "miserable", "heartbroken", "devastated",
        "lonely", "grief", "loss", "miss", "crying", "tears", "unfortunate",
        "disappointed", "regret", "sorry", "failure", "hopeless"
    ],
    "surprised": [
        "wow", "incredible", "unbelievable", "shocking", "unexpected", "sudden",
        "surprise", "astonishing", "remarkable", "extraordinary", "can't believe",
        "never expected", "stunned", "speechless"
    ],
    "anxious": [
        "worried", "nervous", "anxious", "scared", "afraid", "fear", "uncertain",
        "stressed", "overwhelmed", "panic", "concern", "dread", "uneasy",
        "tense", "apprehensive", "terrified"
    ],
    "calm": [
        "okay", "fine", "alright", "neutral", "normal", "regular", "standard",
        "average", "moderate", "typical", "usual", "ordinary"
    ],
    "inquisitive": [
        "curious", "wonder", "question", "how", "why", "what if", "interested",
        "fascinating", "intriguing", "explore", "discover", "learn", "understand",
        "ponder", "considering", "thinking about"
    ]
}

# Maps emotion to display label and emoji
EMOTION_META = {
    "joy":         {"label": "Joyful",      "emoji": "😄", "color": "#FFD700"},
    "frustrated":  {"label": "Frustrated",  "emoji": "😤", "color": "#FF4444"},
    "sad":         {"label": "Sad",         "emoji": "😢", "color": "#6699CC"},
    "surprised":   {"label": "Surprised",   "emoji": "😲", "color": "#FF8C00"},
    "anxious":     {"label": "Anxious",     "emoji": "😰", "color": "#AA66CC"},
    "calm":        {"label": "Calm",        "emoji": "😌", "color": "#66BB6A"},
    "inquisitive": {"label": "Inquisitive", "emoji": "🤔", "color": "#26C6DA"},
    "neutral":     {"label": "Neutral",     "emoji": "😐", "color": "#AAAAAA"},
}


def _score_with_lexicon(text: str) -> dict:
    """Score text against each emotion's keyword lexicon."""
    text_lower = text.lower()
    scores = {}
    for emotion, keywords in EMOTION_LEXICONS.items():
        score = 0
        for kw in keywords:
            # count occurrences; multi-word phrases get higher weight
            count = len(re.findall(re.escape(kw), text_lower))
            weight = 1.5 if " " in kw else 1.0
            score += count * weight
        scores[emotion] = score
    return scores


def _vader_compound(text: str):
    """Try to get VADER compound score; return None if not available."""
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        sia = SentimentIntensityAnalyzer()
        return sia.polarity_scores(text)["compound"]
    except ImportError:
        return None


def _compute_intensity(confidence: float, text: str) -> str:
    """
    Map confidence + punctuation cues to intensity level.
    Returns: 'low' | 'medium' | 'high'
    """
    exclamations = text.count("!")
    caps_ratio = sum(1 for c in text if c.isupper()) / max(len(text), 1)

    boosted = confidence + (exclamations * 0.05) + (caps_ratio * 0.2)
    if boosted > 0.75:
        return "high"
    elif boosted > 0.45:
        return "medium"
    else:
        return "low"


def detect_emotion(text: str) -> dict:
    """
    Main entry point.
    Returns a dict with:
      label, emoji, color, confidence (0-1), intensity ('low'/'medium'/'high'),
      raw_scores
    """
    lexicon_scores = _score_with_lexicon(text)
    total = sum(lexicon_scores.values())

    # Get best lexicon match
    best_emotion = max(lexicon_scores, key=lexicon_scores.get)
    best_score = lexicon_scores[best_emotion]

    # Try to enhance with VADER
    compound = _vader_compound(text)
    if compound is not None:
        # Override with VADER sentiment direction if lexicon is ambiguous
        if total == 0:
            if compound >= 0.05:
                best_emotion = "joy"
                best_score = compound
            elif compound <= -0.05:
                best_emotion = "frustrated"
                best_score = abs(compound)
            else:
                best_emotion = "neutral"
                best_score = 0.5

        confidence = min((best_score / (total + 1e-6)) * (1 + abs(compound)), 1.0)
    else:
        if total == 0:
            best_emotion = "neutral"
            confidence = 0.5
        else:
            confidence = min(best_score / (total + 1e-6), 1.0)

    # Normalise confidence to 0-1
    confidence = max(0.0, min(1.0, confidence))

    meta = EMOTION_META.get(best_emotion, EMOTION_META["neutral"])
    intensity = _compute_intensity(confidence, text)

    return {
        "emotion": best_emotion,
        "label": meta["label"],
        "emoji": meta["emoji"],
        "color": meta["color"],
        "confidence": confidence,
        "intensity": intensity,
        "raw_scores": lexicon_scores,
    }


# Quick CLI testing
if __name__ == "__main__":
    samples = [
        "I just got promoted! This is the best day of my life!",
        "This is absolutely terrible. Nothing ever works.",
        "I wonder how this whole system actually works...",
        "The package will arrive tomorrow.",
        "I can't believe they did that, it's shocking!",
        "I'm so worried about the presentation tomorrow.",
    ]
    for s in samples:
        r = detect_emotion(s)
        print(f"\nText   : {s}")
        print(f"Emotion: {r['label']} {r['emoji']}  |  Confidence: {r['confidence']:.2f}  |  Intensity: {r['intensity']}")
