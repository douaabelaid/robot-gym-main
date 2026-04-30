"""
SESSION_TRACKER.PY - Progress Tracking + AI Summary
Saves every session to JSON, generates smart post-session summary,
tracks progress over time and compares sessions.
"""

import json
import os
import time
from datetime import datetime
from typing import List, Dict


SESSIONS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sessions.json')


# ── Session Storage ────────────────────────────────────────────────────────────

def load_sessions() -> List[Dict]:
    try:
        if os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return []


def save_session(session: Dict):
    sessions = load_sessions()
    sessions.append(session)
    # Keep last 30 sessions
    if len(sessions) > 30:
        sessions = sessions[-30:]
    try:
        with open(SESSIONS_FILE, 'w') as f:
            json.dump(sessions, f, indent=2)
        print(f"💾 Session saved ({len(sessions)} total)")
    except Exception as e:
        print(f"⚠️  Could not save session: {e}")


# ── AI Summary Generator ───────────────────────────────────────────────────────

def generate_summary(session: Dict) -> str:
    """
    Generate a smart post-session summary from collected stats.
    Rule-based but sounds like AI coaching intelligence.
    """
    exercise    = session.get('exercise', 'squat')
    rep_count   = session.get('rep_count', 0)
    duration    = session.get('duration_secs', 0)
    errors      = session.get('error_counts', {})
    avg_angles  = session.get('avg_angles', {})
    prev        = session.get('prev_session', None)

    lines = []
    lines.append(f"=== SESSION SUMMARY ===")
    lines.append(f"Exercise : {exercise.upper()}")
    lines.append(f"Reps     : {rep_count}")
    lines.append(f"Duration : {duration // 60}m {duration % 60}s")
    lines.append("")

    # ── Performance rating ─────────────────────────────────────────────────────
    if rep_count == 0:
        lines.append("⚠️  No reps detected this session.")
        lines.append("   Make sure your full body is visible to the camera.")
        return "\n".join(lines)

    mins = max(duration / 60, 1)
    rate = rep_count / mins
    if rate >= 15:
        lines.append("🔥 Excellent pace! High intensity session.")
    elif rate >= 10:
        lines.append("✅ Good pace. Solid workout.")
    elif rate >= 5:
        lines.append("👍 Moderate pace. Focus on consistency.")
    else:
        lines.append("🐢 Slow pace. Try to increase tempo.")

    # ── Form analysis ──────────────────────────────────────────────────────────
    lines.append("")
    lines.append("📐 Form Analysis:")

    if exercise == 'squat':
        avg_knee = avg_angles.get('avg_knee', 0)
        if avg_knee > 0:
            if avg_knee < 100:
                lines.append(f"  ✅ Great squat depth! Avg knee angle: {avg_knee:.0f}°")
            elif avg_knee < 120:
                lines.append(f"  👍 Decent depth. Avg knee angle: {avg_knee:.0f}°")
            else:
                lines.append(f"  ⚠️  Shallow squats. Avg knee: {avg_knee:.0f}° — aim for <110°")

        avg_hip = avg_angles.get('avg_hip', 0)
        if avg_hip > 0:
            if avg_hip < 80:
                lines.append(f"  ✅ Good hip hinge. Avg hip angle: {avg_hip:.0f}°")
            else:
                lines.append(f"  ⚠️  Insufficient hip hinge: {avg_hip:.0f}° — lean forward slightly")

    elif exercise == 'pushup':
        avg_elbow = avg_angles.get('avg_elbow', 0)
        if avg_elbow > 0:
            if avg_elbow < 90:
                lines.append(f"  ✅ Full range of motion! Avg elbow: {avg_elbow:.0f}°")
            else:
                lines.append(f"  ⚠️  Partial range. Avg elbow: {avg_elbow:.0f}° — go deeper")

    # ── Error breakdown ────────────────────────────────────────────────────────
    total_errors = sum(errors.values())
    if total_errors > 0:
        lines.append("")
        lines.append("⚠️  Form Errors Detected:")
        error_labels = {
            'knees_inward':        'Knees caving inward',
            'depth_insufficient':  'Insufficient squat depth',
            'asymmetry':           'Left/right asymmetry',
            'back_bent':           'Back not straight',
            'forward_lean':        'Excessive forward lean',
        }
        for err, count in sorted(errors.items(), key=lambda x: -x[1]):
            label = error_labels.get(err, err.replace('_', ' ').title())
            pct   = int(count / rep_count * 100) if rep_count > 0 else 0
            icon  = "🔴" if pct > 50 else "🟡" if pct > 25 else "🟢"
            lines.append(f"  {icon} {label}: {count}x ({pct}% of reps)")

        # Top correction tip
        top_error = max(errors, key=errors.get)
        tips = {
            'knees_inward':       'Tip: Push knees outward over your toes. Widen stance slightly.',
            'depth_insufficient': 'Tip: Sit back and down further. Aim to break parallel.',
            'asymmetry':          'Tip: Focus on equal weight distribution left and right.',
            'back_bent':          'Tip: Keep chest up and core tight throughout the movement.',
            'forward_lean':       'Tip: Keep torso more upright. Raise your chest.',
        }
        tip = tips.get(top_error, '')
        if tip:
            lines.append("")
            lines.append(f"💡 {tip}")
    else:
        lines.append("")
        lines.append("✅ Perfect form throughout! No errors detected.")

    # ── Progress comparison ────────────────────────────────────────────────────
    if prev:
        lines.append("")
        lines.append("📈 Progress vs Last Session:")
        prev_reps = prev.get('rep_count', 0)
        diff      = rep_count - prev_reps
        if diff > 0:
            lines.append(f"  🆙 +{diff} more reps than last session ({prev_reps} → {rep_count})")
        elif diff < 0:
            lines.append(f"  📉 {abs(diff)} fewer reps than last session ({prev_reps} → {rep_count})")
        else:
            lines.append(f"  ➡️  Same rep count as last session ({rep_count})")

        # Angle improvement
        if exercise == 'squat':
            prev_knee = prev.get('avg_angles', {}).get('avg_knee', 0)
            curr_knee = avg_angles.get('avg_knee', 0)
            if prev_knee > 0 and curr_knee > 0:
                knee_diff = prev_knee - curr_knee
                if knee_diff > 3:
                    lines.append(f"  ✅ Squat depth improved by {knee_diff:.0f}° since last session!")
                elif knee_diff < -3:
                    lines.append(f"  ⚠️  Squat depth decreased by {abs(knee_diff):.0f}° — focus on depth")

        # Error improvement
        prev_errors = sum(prev.get('error_counts', {}).values())
        if total_errors < prev_errors and prev_errors > 0:
            lines.append(f"  ✅ Form improved! Fewer errors ({prev_errors} → {total_errors})")
        elif total_errors > prev_errors and prev_errors > 0:
            lines.append(f"  ⚠️  More form errors than last session ({prev_errors} → {total_errors})")

    # ── Final motivation ───────────────────────────────────────────────────────
    lines.append("")
    if rep_count >= 20:
        lines.append("🏆 Outstanding session! Keep it up!")
    elif rep_count >= 10:
        lines.append("💪 Great work! You're building strength.")
    else:
        lines.append("🎯 Good start! Aim for more reps next session.")

    return "\n".join(lines)


# ── Next-session goal generator ───────────────────────────────────────────────

def _generate_next_goals(session: Dict) -> List[str]:
    """
    Generate actionable goals for the next session.
    Called internally by SessionTracker.finish()
    """
    goals = []
    rep_count = session.get('rep_count', 0)
    errors = session.get('error_counts', {})
    angles = session.get('avg_angles', {})
    prev = session.get('prev_session', None)
    ex = session.get('exercise', 'squat')
    
    # Rep goal
    if prev:
        prev_reps = prev.get('rep_count', 0)
        if rep_count >= prev_reps:
            goals.append(f"Aim for {rep_count + 3} reps next session")
        else:
            goals.append(f"Get back to {prev_reps} reps")
    else:
        if rep_count > 0:
            goals.append(f"Beat your {rep_count} reps next time")
        else:
            goals.append("Complete at least 5 reps — focus on setup")
    
    # Form goal from top error
    total_errors = sum(errors.values())
    if total_errors > 0:
        top_error = max(errors, key=errors.get)
        error_labels = {
            'knees_inward': 'Keep knees out',
            'depth_insufficient': 'Go deeper',
            'asymmetry': 'Stay balanced',
            'back_bent': 'Keep chest up',
            'hips_too_high': 'Lower hips',
            'hips_too_low': 'Lift hips'
        }
        goal = error_labels.get(top_error, 'Improve form')
        goals.append(goal)
    else:
        goals.append("Maintain perfect form")
    
    # Angle-specific advice
    if ex == 'squat':
        knee = angles.get('avg_knee', 0)
        if knee > 120:
            goals.append(f"Focus on depth — aim for knee angle under 110°")
    elif ex == 'pushup':
        elbow = angles.get('avg_elbow', 0)
        if elbow > 100:
            goals.append(f"Lower chest further — aim for elbow angle under 90°")
    
    return goals[:4]


# ── SessionTracker class ───────────────────────────────────────────────────────

class SessionTracker:
    """
    Collects per-frame stats during a session.
    Call finish() at end to get summary + save to disk.
    """

    def __init__(self, exercise: str = 'squat'):
        self.exercise     = exercise
        self.start_time   = time.time()
        self.rep_count    = 0
        self.error_counts: Dict = {}
        self.angle_samples: List[Dict] = []
        self.frames       = 0
        self.user_id      = ''

    def update(self, rep_count: int, errors: List[str], angles: Dict):
        self.rep_count = rep_count
        self.frames   += 1

        for err in errors:
            self.error_counts[err] = self.error_counts.get(err, 0) + 1

        if angles:
            self.angle_samples.append(angles.copy())
            if len(self.angle_samples) > 500:
                self.angle_samples = self.angle_samples[-500:]

    def finish(self, feedback_log: list = None) -> Dict:
        """
        End session, generate summary, save to file.
        feedback_log: list of {'timestamp', 'type', 'message'} dicts
                      from AppState.feedback_log (optional).
        """
        duration = int(time.time() - self.start_time)

        # Average angles over session
        avg_angles = {}
        if self.angle_samples:
            keys = self.angle_samples[0].keys()
            for k in keys:
                vals = [s[k] for s in self.angle_samples
                        if k in s and isinstance(s[k], (int, float))]
                if vals:
                    avg_angles[k] = round(sum(vals) / len(vals), 1)

        # Find previous session for same exercise
        prev = None
        sessions = load_sessions()
        for s in reversed(sessions):
            if s.get('exercise') == self.exercise:
                prev = s
                break

        session = {
            'user_id':       self.user_id,
            'date':          datetime.now().strftime('%Y-%m-%d %H:%M'),
            'exercise':      self.exercise,
            'rep_count':     self.rep_count,
            'duration_secs': duration,
            'error_counts':  self.error_counts,
            'avg_angles':    avg_angles,
            'feedback_log':  feedback_log or [],
            'prev_session':  prev,
        }

        summary = generate_summary(session)
        session['summary'] = summary
        session['next_goals'] = _generate_next_goals(session)

        # Save (without embedding prev recursively)
        to_save = session.copy()
        to_save.pop('prev_session', None)
        save_session(to_save)

        return session


# ── API function for web dashboard ─────────────────────────────────────────────

def generate_next_session_tips(session: dict) -> list:
    """
    Generate smart recommendations for next session based on performance.
    Rule-based tips that sound like AI coaching intelligence.
    
    This function is called by the web dashboard's /api/analysis endpoint.
    
    Args:
        session: Session data dict with error_counts, avg_angles, prev_session, etc.
    
    Returns:
        List of tip strings (max 5)
    """
    tips = []
    exercise = session.get('exercise', 'squat')
    rep_count = session.get('rep_count', 0)
    errors = session.get('error_counts', {})
    avg_angles = session.get('avg_angles', {})
    prev = session.get('prev_session', None)
    
    if rep_count == 0:
        return ["Complete a workout session to get personalized tips!"]
    
    total_errors = sum(errors.values())
    
    # ── Error-based tips ────────────────────────────────────────────────────────
    if total_errors > 0:
        top_error = max(errors, key=errors.get)
        error_pct = int(errors[top_error] / rep_count * 100) if rep_count > 0 else 0
        
        if top_error == 'knees_inward' and error_pct > 30:
            tips.append("🎯 Focus: Add glute activation exercises to your warmup (clamshells, lateral band walks)")
            tips.append("💡 Cue: Think 'spread the floor' with your feet during each rep")
        
        elif top_error == 'depth_insufficient' and error_pct > 30:
            tips.append("🎯 Focus: Work on ankle and hip mobility before next session")
            tips.append("💡 Cue: Aim to drop hips below knee level - 'sit back and down'")
        
        elif top_error == 'asymmetry' and error_pct > 25:
            tips.append("🎯 Focus: Add single-leg exercises (split squats, single-leg RDLs)")
            tips.append("💡 Cue: Film yourself from the front to check left/right balance")
        
        elif top_error == 'back_bent' and error_pct > 25:
            tips.append("🎯 Focus: Strengthen your core - add planks and dead bugs")
            tips.append("💡 Cue: 'Chest proud, ribs down' throughout the movement")
        
        elif top_error == 'hips_too_high' and error_pct > 30:
            tips.append("🎯 Focus: Lower your hips to create a straight line from shoulders to heels")
            tips.append("💡 Cue: Engage your core and squeeze your glutes")
        
        elif top_error == 'hips_too_low' and error_pct > 30:
            tips.append("🎯 Focus: Lift your hips up - imagine a string pulling your belly button to the ceiling")
            tips.append("💡 Cue: Keep a neutral spine throughout the plank hold")
    
    # ── Volume progression tips ─────────────────────────────────────────────────
    if prev:
        prev_reps = prev.get('rep_count', 0)
        diff = rep_count - prev_reps
        
        if diff > 5:
            tips.append("🔥 Excellent progress! You increased reps significantly")
            tips.append("📈 Next goal: Maintain this level for 2 more sessions, then add 2-3 reps")
        elif diff > 0:
            tips.append("✅ Steady progress - keep this momentum going!")
            tips.append("📈 Next goal: Add 1-2 more reps next session")
        elif diff < -3:
            tips.append("💤 Volume dropped - you might need more recovery")
            tips.append("🛌 Tip: Prioritize sleep and nutrition before next session")
        else:
            tips.append("➡️ Reps stable - consider adding intensity (pause reps, tempo)")
    
    # ── Form improvement recognition ────────────────────────────────────────────
    if total_errors == 0:
        tips.append("🏆 Perfect form this session! Keep up the excellent technique awareness")
    elif prev:
        prev_errors = sum(prev.get('error_counts', {}).values())
        if prev_errors > 0 and total_errors < prev_errors:
            tips.append("📊 Form improving! Fewer errors than last session")
    
    # ── Exercise-specific tips ──────────────────────────────────────────────────
    if exercise == 'squat':
        avg_knee = avg_angles.get('avg_knee', 0)
        if avg_knee > 0 and avg_knee < 100:
            tips.append("💪 Great squat depth! This is building real strength")
        elif avg_knee > 120:
            tips.append("⬇️ Challenge: Try to squat 10° deeper next session")
    
    elif exercise == 'pushup':
        avg_elbow = avg_angles.get('avg_elbow', 0)
        if avg_elbow > 0 and avg_elbow < 95:
            tips.append("💪 Full range of motion! Excellent chest-to-floor pushups")
        elif avg_elbow > 110:
            tips.append("⬇️ Challenge: Lower your chest closer to the ground")
    
    # ── Recovery/intensity balance ──────────────────────────────────────────────
    if rep_count > 30:
        tips.append("🎯 High volume session! Make sure to take rest days between workouts")
    elif rep_count < 10:
        tips.append("💪 Short session - if this felt easy, try adding 5 more reps next time")
    
    # ── Default encouragement ───────────────────────────────────────────────────
    if not tips:
        tips.append("💪 Keep training consistently - every session builds strength!")
        tips.append("📈 Next session: Aim for 2-3 more reps or better form")
    
    return tips[:5]