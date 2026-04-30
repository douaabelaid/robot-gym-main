"""
COACHING_ENGINE.PY
Smart rule-based coach — contextual, angle-aware, varied.
Sounds like AI, zero hallucination, instant response.
"""

import time
import random
import threading
from typing import Dict, List, Optional

# ── Contextual feedback: uses actual angle values ─────────────────────────────
# Each entry is a lambda(angles) -> string
CONTEXTUAL_FEEDBACK = {
    "knees_inward": [
        lambda a: f"Knees caving in! Push them out over your toes.",
        lambda a: f"Drive your knees outward — activate your glutes!",
        lambda a: f"Spread the floor with your feet, knees wide!",
        lambda a: f"Knee alignment off — push them out now!",
    ],
    "depth_insufficient": [
        lambda a: f"Only {a.get('avg_knee',0):.0f} degrees — go deeper, hit parallel!",
        lambda a: f"Squat lower! You need under 110 degrees at the knee.",
        lambda a: f"More depth! Hips below knees for a full rep.",
        lambda a: f"Knee angle is {a.get('avg_knee',0):.0f}° — push down further!",
    ],
    "asymmetry": [
        lambda a: f"Left and right are uneven — stay balanced!",
        lambda a: f"Weight not centered — distribute evenly on both feet.",
        lambda a: f"One side stronger, compensate and stay symmetric!",
        lambda a: f"Asymmetry detected — focus on even engagement.",
    ],
    "back_bent": [
        lambda a: f"Back rounding! Chest up, brace your core.",
        lambda a: f"Spine neutral — do not round your lower back!",
        lambda a: f"Torso leaning too far — keep your chest proud.",
        lambda a: f"Tighten your core and straighten that back!",
    ],
    "hips_too_high": [
        lambda a: f"Hips too high — drop them for a straight plank line.",
        lambda a: f"Lower your hips! Your body should be a straight line.",
    ],
    "hips_too_low": [
        lambda a: f"Hips sagging — squeeze your glutes and lift them up!",
        lambda a: f"Raise your hips! Keep a straight line shoulder to heel.",
    ],
}

# ── Progress-aware encouragement ──────────────────────────────────────────────
ENCOURAGEMENT = {
    "early": [   # < 5 min
        "Good start! Keep that energy up!",
        "Nice form! Stay focused and breathe.",
        "You are warming up well — keep moving!",
        "Great beginning — build that momentum!",
    ],
    "mid": [     # 5-20 min
        "Halfway there — stay strong!",
        "Excellent effort! Keep pushing!",
        "You are doing amazing — do not stop now!",
        "Strong reps! Maintain that pace!",
        "Looking good — keep that form tight!",
    ],
    "late": [    # > 20 min
        "Almost done — give it everything!",
        "Final push — leave nothing behind!",
        "You are a machine! Finish strong!",
        "Last stretch — maximum effort now!",
    ],
}

# ── Rep milestone messages ────────────────────────────────────────────────────
REP_MILESTONES = {
    5:  "5 reps! Solid start!",
    10: "10 reps! Great work!",
    15: "15 reps! You are on fire!",
    20: "20 reps! Incredible effort!",
    25: "25 reps! Beast mode activated!",
    30: "30 reps! Absolute champion!",
    40: "40 reps! Unstoppable!",
    50: "50 reps! Legendary performance!",
}

# ── Rep-count aware comments (fires every N reps) ─────────────────────────────
REP_COMMENTS = [
    (3,  "Keep that rhythm going!"),
    (7,  "Solid reps — stay consistent!"),
    (12, "Great endurance — keep it up!"),
    (18, "You are building real strength!"),
]

ERROR_COOLDOWN     = 25   # seconds between same error feedback
ENCOURAGE_INTERVAL = 40   # seconds between encouragements


class CoachingEngine:

    def __init__(self, tts_engine, config: dict = None,
                 feedback_callback=None):
        self.tts    = tts_engine
        self.config = config or {}
        # Optional callback(msg_type: str, message: str) — used by web dashboard
        # to populate the feedback log displayed on the Analysis page.
        self._feedback_cb = feedback_callback

        self._error_cooldown         = self.config.get("error_cooldown_sec",         ERROR_COOLDOWN)
        self._encouragement_interval = self.config.get("encouragement_interval_sec", ENCOURAGE_INTERVAL)

        self._last_error_time:   Dict[str, float] = {}
        self._last_encouragement = time.time()
        self._last_rep_milestone = 0
        self._last_rep_comment   = 0
        self._total_feedbacks    = 0
        self._session_start      = time.time()
        self._pending            = False
        self._debug_counter      = 0
        self._phrase_idx:        Dict[str, int] = {}

        # No external AI — pure contextual logic
        self._ai_ready   = False
        self._ai_loading = False
        self._ai_pipe    = None

        print("🧠 CoachingEngine ready | Contextual rule-based (angle-aware)")
        print(f"   Error cooldown    : {self._error_cooldown}s")
        print(f"   Encouragement     : {self._encouragement_interval}s")

    def _elapsed_min(self) -> float:
        return (time.time() - self._session_start) / 60

    def _session_stage(self) -> str:
        e = self._elapsed_min()
        if e < 5:   return "early"
        elif e < 20: return "mid"
        else:        return "late"

    def _get_error_phrase(self, error: str, angles: Dict) -> str:
        options = CONTEXTUAL_FEEDBACK.get(
            error,
            [lambda a: f"Watch your {error.replace('_', ' ')}!"]
        )
        idx    = self._phrase_idx.get(error, 0)
        phrase = options[idx % len(options)](angles)
        self._phrase_idx[error] = idx + 1
        return phrase

    def _get_encouragement(self) -> str:
        stage = self._session_stage()
        pool  = ENCOURAGEMENT.get(stage, ENCOURAGEMENT["mid"])
        return random.choice(pool)

    def _can_speak_error(self, error: str) -> bool:
        return (time.time() - self._last_error_time.get(error, 0)) >= self._error_cooldown

    def _is_busy(self) -> bool:
        return self._pending or self.tts.is_speaking()

    def _speak(self, message: str):
        def _worker():
            self._pending = True
            print(f"🔊 Coach: {message}")
            self.tts.speak(message)
            self._total_feedbacks += 1
            if self._feedback_cb:
                try:
                    self._feedback_cb('coach', message)
                except Exception:
                    pass
            self._pending = False
        threading.Thread(target=_worker, daemon=True).start()

    def process(self, exercise: str, errors: List[str],
                angles: Dict, rep_count: int):
        now = time.time()

        self._debug_counter += 1
        if self._debug_counter % 90 == 0:
            print(f"[COACH] errors={errors} busy={self._is_busy()} "
                  f"reps={rep_count} stage={self._session_stage()}")

        # ── Priority 1: errors ────────────────────────────────────────────────
        if errors and not self._is_busy():
            for error in errors:
                if self._can_speak_error(error):
                    self._last_error_time[error] = now
                    phrase = self._get_error_phrase(error, angles)
                    self._speak(phrase)
                    return

        # ── Priority 2: encouragement timer ───────────────────────────────────
        if not errors and not self._is_busy():
            if (now - self._last_encouragement) >= self._encouragement_interval:
                self._last_encouragement = now
                self._speak(self._get_encouragement())

    def announce_rep(self, rep_count: int, exercise: str):
        # Milestone announcements
        if rep_count in REP_MILESTONES and rep_count != self._last_rep_milestone:
            if not self.tts.is_speaking():
                self._last_rep_milestone = rep_count
                self._speak(REP_MILESTONES[rep_count])
                return
        # Periodic rep comments
        for interval, msg in REP_COMMENTS:
            if rep_count > 0 and rep_count % interval == 0 and rep_count != self._last_rep_comment:
                if not self.tts.is_speaking():
                    self._last_rep_comment = rep_count
                    self._speak(msg)
                    return

    def speak_immediate(self, text: str):
        print(f"🔊 Immediate: {text}")
        self.tts.speak(text, priority=True)
        if self._feedback_cb:
            try:
                self._feedback_cb('coach', text)
            except Exception:
                pass

    def announce_session_end(self):
        mins = round(self._elapsed_min(), 1)
        msg  = f"Session complete! {mins} minutes of great work!"
        self.tts.speak(msg, priority=True)

    def get_stats(self) -> Dict:
        return {
            "total_feedbacks": self._total_feedbacks,
            "session_minutes": round(self._elapsed_min(), 1),
            "local_ai_used":   False,
            "ollama_used":     False,
        }

    def close(self):
        stats = self.get_stats()
        print(f"   Feedbacks given  : {stats['total_feedbacks']}")
        print(f"   Session duration : {stats['session_minutes']} min")
        print(f"   AI used          : False (contextual rule-based)")
