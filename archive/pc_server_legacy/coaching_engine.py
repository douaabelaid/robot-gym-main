"""
PC SERVER - coaching_engine.py
Flask + Ollama + Phi3
Receives requests from Jetson, returns corrections.
Run this on your PC: python run_server.py
Date: 2025 (API only - web dashboard runs on Jetson)
"""

import threading
import time
import random

from flask import Flask, request, jsonify
import requests as _requests

app   = Flask(__name__)
# ── Shared session state (thread-safe) ───────────────────────────────────────
state_lock    = threading.Lock()
session_state = {
    'rep_count':     0,
    'exercise':      'squat',
    'phase':         'idle',
    'errors':        [],
    'angles':        {},
    'fps':           0,
    'locked':        False,
    'session_start': time.time(),
}
feedback_log = []   # list of {'timestamp', 'type', 'message'}

def _log_feedback(msg_type: str, message: str):
    with state_lock:
        feedback_log.append({
            'timestamp': time.strftime('%H:%M:%S'),
            'type':      msg_type,
            'message':   message,
        })
        if len(feedback_log) > 100:
            feedback_log.pop(0)

# ── Ollama config ─────────────────────────────────────────────────────────────
OLLAMA_URL     = "http://localhost:11434/api/generate"
OLLAMA_MODEL   = "phi3:mini"
OLLAMA_TIMEOUT = 8

# ── Fallback messages ─────────────────────────────────────────────────────────
FALLBACK_ERRORS = {
    "depth_insufficient": "Go deeper! Thighs parallel to floor.",
    "asymmetry":          "Both sides uneven. Focus on balance.",
    "knees_inward":       "Push knees out! Keep them over toes.",
    "back_bent":          "Straighten your back! Tighten your core.",
}

FALLBACK_ENCOURAGEMENT = [
    "Great work! Keep pushing!",
    "Excellent form! Stay focused!",
    "You are doing amazing!",
    "Strong effort! Maintain that pace!",
    "Perfect! Keep that rhythm going!",
]

# ── Helpers ───────────────────────────────────────────────────────────────────
def ollama_alive() -> bool:
    try:
        r = _requests.get("http://localhost:11434/api/version", timeout=3)
        return r.status_code == 200
    except:
        return False

def _ask_phi3(prompt: str):
    if not ollama_alive():
        return None
    try:
        payload = {
            "model":   OLLAMA_MODEL,
            "prompt":  prompt,
            "stream":  False,
            "options": {"temperature": 0.7, "num_predict": 30}
        }
        r = _requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"⚠️  Phi3 error: {e}")
        return None

def _truncate(text: str, max_words: int = 12) -> str:
    text  = text or ""
    words = text.split()
    if not words:
        return "Keep going!"
    return ' '.join(words[:max_words]).strip()

def _build_error_prompt(exercise, error, angles):
    angle_summary = ", ".join(
        f"{k.replace('_', ' ')}: {v:.0f}°"
        for k, v in angles.items()
        if isinstance(v, (int, float))
    )
    return (
        f"You are a strict but motivating fitness coach. "
        f"Exercise: {exercise}. "
        f"Problem: {error.replace('_', ' ')}. "
        f"Angles: {angle_summary}. "
        f"Give ONE short spoken correction (max 8 words). "
        f"Direct, energetic, action verb first. No intro. No explanation."
    )

def _build_encouragement_prompt():
    return (
        "You are a high-energy fitness coach. "
        "Write ONE short hype sentence (max 6 words). "
        "Examples: 'Let's go, stay strong!' 'Powerful reps, keep moving!' "
        "No intro."
    )

# ── Flask Routes ──────────────────────────────────────────────────────────────
@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'ollama': ollama_alive()})

@app.route('/correct', methods=['POST'])
def correct():
    data      = request.json
    exercise  = data.get('exercise', 'squat')
    error     = data.get('error', '')
    angles    = data.get('angles', {})
    rep_count = data.get('rep_count', 0)

    prompt   = _build_error_prompt(exercise, error, angles)
    response = _ask_phi3(prompt)
    message  = _truncate(response, 12) if response else FALLBACK_ERRORS.get(
        error, f"Watch your {error.replace('_', ' ')}!"
    )

    # Update session state
    with state_lock:
        session_state['exercise']  = exercise
        session_state['errors']    = [error]
        session_state['angles']    = angles
        session_state['rep_count'] = rep_count
    _log_feedback('correction', message)

    print(f"[CORRECT] {error} → {message}")
    return jsonify({'correction': message})

@app.route('/encourage', methods=['POST'])
def encourage():
    data      = request.json or {}
    exercise  = data.get('exercise', 'squat')
    rep_count = data.get('rep_count', 0)

    prompt   = _build_encouragement_prompt()
    response = _ask_phi3(prompt)
    message  = _truncate(response, 8) if response else random.choice(FALLBACK_ENCOURAGEMENT)

    with state_lock:
        session_state['exercise']  = exercise
        session_state['rep_count'] = rep_count
    _log_feedback('encouragement', message)
    
    print(f"[ENCOURAGE] rep={{rep_count}} → {{message}}")
    return jsonify({'encouragement': message})