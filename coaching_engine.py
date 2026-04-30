
"""
COACHING_ENGINE.PY - Hybrid AI Coach
- Primary : facebook/opt-125m (real AI generation on Jetson)
- Fallback : Contextual rule-based phrases (instant, zero RAM)
"""

import time
import threading
from typing import Dict, List, Optional

FEEDBACK = {
    "knees_inward": [
        "Push knees out! Keep them over toes.",
        "Drive those knees outward now!",
        "Knees out, activate your glutes!",
        "Spread the floor with your feet!",
        "Knees caving in, push them wide!",
    ],
    "depth_insufficient": [
        "Go deeper! Thighs parallel to floor.",
        "Squat lower, break parallel!",
        "More depth! Get those hips below knees.",
        "Full range of motion, go lower!",
        "Deeper squat, you can do it!",
    ],
    "asymmetry": [
        "Both sides uneven. Focus on balance.",
        "Left and right not equal, fix it!",
        "Keep your weight evenly distributed!",
        "Balance both sides, stay symmetric!",
        "One side weaker, engage both equally!",
    ],
    "back_bent": [
        "Straighten your back! Tighten your core.",
        "Chest up, do not round your back!",
        "Spine neutral, brace your core!",
        "Keep your torso upright!",
        "Back straight, engage your core now!",
    ],
}

ENCOURAGEMENT_EARLY = [
    "Great start! Keep that energy up!",
    "Good form! Stay focused!",
    "Nice work! Keep it going!",
    "You are warming up well!",
]

ENCOURAGEMENT_MID = [
    "Halfway there! Stay strong!",
    "Excellent effort! Keep pushing!",
    "You are doing amazing! Do not stop!",
    "Strong reps! Maintain that pace!",
]

ENCOURAGEMENT_LATE = [
    "Almost done! Give it everything!",
    "Final push, leave nothing behind!",
    "You are a machine! Finish strong!",
    "Last stretch, maximum effort!",
]

REP_MILESTONES = {
    5:  "5 reps done! Solid start!",
    10: "10 reps! Great work!",
    15: "15 reps! You are on fire!",
    20: "20 reps! Incredible effort!",
    25: "25 reps! Beast mode!",
    30: "30 reps! Absolute champion!",
}

ERROR_COOLDOWN_SEC     = 30
ENCOURAGEMENT_INTERVAL = 60
AI_TIMEOUT_SEC         = 4


class CoachingEngine:

    def __init__(self, tts_engine, config: dict = None):
        self.tts    = tts_engine
        self.config = config or {}

        self._error_cooldown         = self.config.get("error_cooldown_sec",         ERROR_COOLDOWN_SEC)
        self._encouragement_interval = self.config.get("encouragement_interval_sec", ENCOURAGEMENT_INTERVAL)

        self._last_error_time:  Dict[str, float] = {}
        self._last_encouragement = time.time()
        self._encouragement_idx  = 0
        self._total_feedbacks    = 0
        self._session_start      = time.time()
        self._pending            = False
        self._debug_counter      = 0
        self._last_rep_milestone = 0
        self._error_phrase_idx:  Dict[str, int] = {}

        self._ai_pipe    = None
        self._ai_ready   = False
        self._ai_loading = True
        threading.Thread(target=self._load_model, daemon=True).start()

        print("🧠 CoachingEngine ready | Hybrid AI (opt-125m + rule-based fallback)")
        print(f"   Error cooldown    : {self._error_cooldown}s")
        print(f"   Encouragement     : {self._encouragement_interval}s")
        print("   Loading AI model in background...")

    def _load_model(self):
        try:
            from transformers import pipeline
            self._ai_pipe = pipeline(
                "text-generation",
                model="facebook/opt-125m",
                device=-1
            )
            self._ai_ready   = True
            self._ai_loading = False
            print("✅ AI model loaded! (facebook/opt-125m)")
        except Exception as e:
            self._ai_ready   = False
            self._ai_loading = False
            print(f"⚠️  AI model failed to load: {e} — using rule-based only")

    def _ask_ai(self, error: str, exercise: str) -> Optional[str]:
        if not self._ai_ready or self._ai_pipe is None:
            return None
        try:
            prompt = f"Fitness coach correction for {error.replace('_', ' ')} during {exercise}:"
            result = self._ai_pipe(
                prompt,
                max_new_tokens=12,
                do_sample=True,
                temperature=0.7,
                pad_token_id=50256
            )
            raw      = result[0]["generated_text"]
            response = raw[len(prompt):].strip()
            for sep in [".", "!", "?", "\n"]:
                if sep in response:
                    response = response.split(sep)[0].strip()
                    break
            words = response.split()
            if len(words) < 2:
                return None
            if len(words) > 10:
                response = " ".join(words[:10])
            return response.capitalize() + "!"
        except Exception as e:
            print(f"⚠️  AI error: {e}")
            return None

    def _elapsed_min(self) -> float:
        return (time.time() - self._session_start) / 60

    def _session_stage(self) -> str:
        e = self._elapsed_min()
        if e < 5:
            return "early"
        elif e < 20:
            return "mid"
        else:
            return "late"

    def _get_error_phrase(self, error: str) -> str:
        phrases = FEEDBACK.get(error, [f"Watch your {error.replace('_', ' ')}!"])
        idx     = self._error_phrase_idx.get(error, 0)
        phrase  = phrases[idx % len(phrases)]
        self._error_phrase_idx[error] = idx + 1
        return phrase

    def _get_encouragement(self) -> str:
        stage = self._session_stage()
        if stage == "early":
            pool = ENCOURAGEMENT_EARLY
        elif stage == "mid":
            pool = ENCOURAGEMENT_MID
        else:
            pool = ENCOURAGEMENT_LATE
        idx = self._encouragement_idx % len(pool)
        self._encouragement_idx += 1
        return pool[idx]

    def _can_speak_error(self, error: str) -> bool:
        now  = time.time()
        last = self._last_error_time.get(error, 0)
        return (now - last) >= self._error_cooldown

    def _is_busy(self) -> bool:
        return self._pending or self.tts.is_speaking()

    def _speak_async(self, error: str, exercise: str, fallback: str):
        def _worker():
            self._pending = True
            message = None
            if self._ai_ready:
                result_holder = [None]
                def _ai_call():
                    result_holder[0] = self._ask_ai(error, exercise)
                ai_thread = threading.Thread(target=_ai_call, daemon=True)
                ai_thread.start()
                ai_thread.join(timeout=AI_TIMEOUT_SEC)
                message = result_holder[0]
                if message:
                    print(f"🤖 AI response: {message}")
                else:
                    print(f"⏱  AI timeout/empty, using rule-based fallback")
            if not message:
                message = fallback
            print(f"🔊 Speaking: {message}")
            self.tts.speak(message)
            self._total_feedbacks += 1
            self._pending = False
        threading.Thread(target=_worker, daemon=True).start()

    def process(self, exercise: str, errors: List[str], angles: Dict, rep_count: int):
        now        = time.time()
        time_since = now - self._last_encouragement

        self._debug_counter += 1
        if self._debug_counter % 90 == 0:
            ai_status = "ready" if self._ai_ready else ("loading" if self._ai_loading else "off")
            print(f"[COACH] errors={errors} | busy={self._is_busy()} | "
                  f"encourage_in={max(0, self._encouragement_interval - time_since):.0f}s | "
                  f"AI={ai_status}")

        if errors and not self._is_busy():
            for error in errors:
                if self._can_speak_error(error):
                    self._last_error_time[error] = now
                    fallback = self._get_error_phrase(error)
                    print(f"⚠️  Error: {error} -> generating feedback...")
                    self._speak_async(error, exercise, fallback)
                    break

        elif not errors and not self._is_busy():
            if time_since >= self._encouragement_interval:
                self._last_encouragement = now
                message = self._get_encouragement()
                print(f"💬 Encouragement triggered")
                def _enc():
                    self._pending = True
                    self.tts.speak(message)
                    self._total_feedbacks += 1
                    self._pending = False
                threading.Thread(target=_enc, daemon=True).start()

    def announce_rep(self, rep_count: int, exercise: str):
        if rep_count in REP_MILESTONES and rep_count != self._last_rep_milestone:
            if not self.tts.is_speaking():
                self._last_rep_milestone = rep_count
                self.tts.speak(REP_MILESTONES[rep_count])

    def speak_immediate(self, text: str):
        self.tts.speak(text, priority=True)

    def announce_session_end(self):
        self.tts.speak("Session complete! Amazing work today!", priority=True)

    def get_stats(self) -> Dict:
        return {
            "total_feedbacks": self._total_feedbacks,
            "session_minutes": round(self._elapsed_min(), 1),
            "ollama_used":     self._ai_ready
        }

    def close(self):
        stats = self.get_stats()
        print(f"   Feedbacks given  : {stats['total_feedbacks']}")
        print(f"   Session duration : {stats['session_minutes']} min")
        print(f"   AI used          : {stats['ollama_used']}")
