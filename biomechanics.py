"""
BIOMECHANICS.PY - Reliable rep counting
- Relaxed thresholds (works for all body types)
- Angle-based (height/distance independent)
- Debug mode: prints angles every 30 frames
"""

import numpy as np
from enum import Enum
from typing import List, Dict, Tuple
from collections import deque
import time

class ExerciseType(Enum):
    SQUAT  = "squat"
    PUSHUP = "pushup"
    PLANK  = "plank"
    LUNGE  = "lunge"

class MovementPhase(Enum):
    IDLE       = "idle"
    DESCENDING = "descending"
    BOTTOM     = "bottom"
    ASCENDING  = "ascending"
    TOP        = "top"
    HOLD       = "hold"

# COCO 17 keypoint IDs
NOSE=0; LEFT_EYE=1; RIGHT_EYE=2; LEFT_EAR=3; RIGHT_EAR=4
LEFT_SHOULDER=5;  RIGHT_SHOULDER=6
LEFT_ELBOW=7;     RIGHT_ELBOW=8
LEFT_WRIST=9;     RIGHT_WRIST=10
LEFT_HIP=11;      RIGHT_HIP=12
LEFT_KNEE=13;     RIGHT_KNEE=14
LEFT_ANKLE=15;    RIGHT_ANKLE=16

VIS_THRESHOLD = 0.3   # lowered so partial occlusion still works


class BiomechanicsAnalyzer:
    """
    Reliable rep counter using joint angles.
    Height/distance independent — pure geometry.
    Prints live angles every 30 frames for debugging.
    """

    def __init__(self, config: dict = None):
        self.config           = config or {}
        self.current_exercise = ExerciseType.SQUAT
        self.current_phase    = MovementPhase.IDLE
        self.previous_phase   = MovementPhase.IDLE
        self.rep_count        = 0
        self._session_start   = time.time()
        self._frame_n         = 0

        # Larger smoothing window = more stable angles
        self._hist = {k: deque(maxlen=7) for k in [
            'left_knee','right_knee','left_hip','right_hip',
            'left_elbow','right_elbow','back_angle','front_knee',
        ]}

        # Rep state: must go UP then DOWN to count
        self._was_at_top    = False
        self._was_at_bottom = False

        print("BiomechanicsAnalyzer initialized (COCO 17 keypoints)")
        print("  Squat  TOP  : knee > 155 deg")
        print("  Squat  BOTTOM: knee < 110 deg")
        print("  Pushup TOP  : elbow > 145 deg")
        print("  Pushup BOTTOM: elbow < 90 deg")

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _angle(self, a, b, c) -> float:
        """Angle at point b formed by a-b-c. Returns 0-180 degrees."""
        v1 = np.array([a[0]-b[0], a[1]-b[1]], dtype=float)
        v2 = np.array([c[0]-b[0], c[1]-b[1]], dtype=float)
        n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if n1 < 1e-6 or n2 < 1e-6:
            return 0.0
        cos = np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0)
        return float(np.degrees(np.arccos(cos)))

    def _smooth(self, val: float, key: str) -> float:
        self._hist[key].append(val)
        return float(np.mean(self._hist[key]))

    def _pt(self, lm: List[Dict], idx: int) -> Tuple[float, float]:
        if idx >= len(lm):
            return (0.0, 0.0)
        return (lm[idx]['x'], lm[idx]['y'])

    def _vis(self, lm: List[Dict], *ids: int) -> bool:
        return all(
            i < len(lm) and lm[i].get('visibility', 1.0) >= VIS_THRESHOLD
            for i in ids
        )

    # ── SQUAT ─────────────────────────────────────────────────────────────────

    def analyze_squat(self, lm: List[Dict]) -> Dict:
        l_hip = self._pt(lm, LEFT_HIP);    r_hip = self._pt(lm, RIGHT_HIP)
        l_kn  = self._pt(lm, LEFT_KNEE);   r_kn  = self._pt(lm, RIGHT_KNEE)
        l_an  = self._pt(lm, LEFT_ANKLE);  r_an  = self._pt(lm, RIGHT_ANKLE)
        l_sh  = self._pt(lm, LEFT_SHOULDER); r_sh = self._pt(lm, RIGHT_SHOULDER)

        lka = self._smooth(self._angle(l_hip, l_kn, l_an),  'left_knee')
        rka = self._smooth(self._angle(r_hip, r_kn, r_an),  'right_knee')
        lha = self._smooth(self._angle(l_sh,  l_hip, l_kn), 'left_hip')
        rha = self._smooth(self._angle(r_sh,  r_hip, r_kn), 'right_hip')

        avg_knee = (lka + rka) / 2
        avg_hip  = (lha + rha) / 2

        # ── Relaxed thresholds ────────────────────────────────────────────────
        # TOP   : standing straight  → knee angle > 155
        # BOTTOM: deep enough squat  → knee angle < 110
        TOP_THRESHOLD    = 155
        BOTTOM_THRESHOLD = 110

        if avg_knee >= TOP_THRESHOLD:
            phase = MovementPhase.TOP
        elif avg_knee <= BOTTOM_THRESHOLD:
            phase = MovementPhase.BOTTOM
        elif self.current_phase in (MovementPhase.TOP, MovementPhase.IDLE):
            phase = MovementPhase.DESCENDING
        else:
            phase = MovementPhase.ASCENDING

        # ── Rep counting: TOP → BOTTOM → TOP = 1 rep ─────────────────────────
        if phase == MovementPhase.TOP:
            self._was_at_top = True
        if phase == MovementPhase.BOTTOM and self._was_at_top:
            self._was_at_bottom = True
        if (phase == MovementPhase.TOP
                and self._was_at_top
                and self._was_at_bottom):
            self.rep_count += 1
            self._was_at_bottom = False
            print(f"✅ Squat rep {self.rep_count}! (knee={avg_knee:.0f}°)")

        self.previous_phase = self.current_phase
        self.current_phase  = phase

        # ── Debug print every 30 frames ───────────────────────────────────────
        self._frame_n += 1
        if self._frame_n % 30 == 0:
            print(f"[SQUAT] knee={avg_knee:.0f}° hip={avg_hip:.0f}° "
                  f"phase={phase.value} reps={self.rep_count} "
                  f"top={self._was_at_top} bot={self._was_at_bottom}")

        # ── Error detection ───────────────────────────────────────────────────
        errors = []
        if phase == MovementPhase.BOTTOM and avg_knee > 125:
            errors.append("depth_insufficient")
        if abs(lka - rka) > 15:
            errors.append("asymmetry")
        if self._vis(lm, LEFT_KNEE, RIGHT_KNEE, LEFT_ANKLE, RIGHT_ANKLE):
            kw = abs(self._pt(lm, LEFT_KNEE)[0]  - self._pt(lm, RIGHT_KNEE)[0])
            aw = abs(self._pt(lm, LEFT_ANKLE)[0] - self._pt(lm, RIGHT_ANKLE)[0])
            if aw > 1 and kw < aw * 0.75:
                errors.append("knees_inward")

        return {
            'phase':     phase,
            'errors':    errors,
            'rep_count': self.rep_count,
            'angles':    {'avg_knee': avg_knee, 'left_hip': lha,
                          'right_hip': rha, 'avg_hip': avg_hip},
        }

    # ── PUSHUP ��───────────────────────────────────────────────────────────────

    def analyze_pushup(self, lm: List[Dict]) -> Dict:
        l_sh  = self._pt(lm, LEFT_SHOULDER);  r_sh  = self._pt(lm, RIGHT_SHOULDER)
        l_el  = self._pt(lm, LEFT_ELBOW);     r_el  = self._pt(lm, RIGHT_ELBOW)
        l_wr  = self._pt(lm, LEFT_WRIST);     r_wr  = self._pt(lm, RIGHT_WRIST)
        l_hip = self._pt(lm, LEFT_HIP);       r_hip = self._pt(lm, RIGHT_HIP)
        l_an  = self._pt(lm, LEFT_ANKLE);     r_an  = self._pt(lm, RIGHT_ANKLE)

        lea = self._smooth(self._angle(l_sh, l_el, l_wr), 'left_elbow')
        rea = self._smooth(self._angle(r_sh, r_el, r_wr), 'right_elbow')
        avg_elbow = (lea + rea) / 2

        mid_sh  = ((l_sh[0]+r_sh[0])/2,  (l_sh[1]+r_sh[1])/2)
        mid_hip = ((l_hip[0]+r_hip[0])/2, (l_hip[1]+r_hip[1])/2)
        mid_an  = ((l_an[0]+r_an[0])/2,   (l_an[1]+r_an[1])/2)
        back_a  = self._smooth(self._angle(mid_sh, mid_hip, mid_an), 'back_angle')

        # Relaxed thresholds
        TOP_THRESHOLD    = 145
        BOTTOM_THRESHOLD = 90

        if avg_elbow >= TOP_THRESHOLD:
            phase = MovementPhase.TOP
        elif avg_elbow <= BOTTOM_THRESHOLD:
            phase = MovementPhase.BOTTOM
        elif self.current_phase in (MovementPhase.TOP, MovementPhase.IDLE):
            phase = MovementPhase.DESCENDING
        else:
            phase = MovementPhase.ASCENDING

        if phase == MovementPhase.TOP:
            self._was_at_top = True
        if phase == MovementPhase.BOTTOM and self._was_at_top:
            self._was_at_bottom = True
        if (phase == MovementPhase.TOP
                and self._was_at_top
                and self._was_at_bottom):
            self.rep_count += 1
            self._was_at_bottom = False
            print(f"✅ Push-up rep {self.rep_count}! (elbow={avg_elbow:.0f}°)")

        self.previous_phase = self.current_phase
        self.current_phase  = phase

        self._frame_n += 1
        if self._frame_n % 30 == 0:
            print(f"[PUSHUP] elbow={avg_elbow:.0f}° back={back_a:.0f}° "
                  f"phase={phase.value} reps={self.rep_count}")

        errors = []
        if abs(lea - rea) > 18:
            errors.append("asymmetry")
        if back_a < 150:
            errors.append("back_bent")

        return {
            'phase':     phase,
            'errors':    errors,
            'rep_count': self.rep_count,
            'angles':    {'avg_elbow': avg_elbow, 'left_elbow': lea,
                          'right_elbow': rea, 'back': back_a},
        }

    # ── PLANK ─────────────────────────────────────────────────────────────────

    def analyze_plank(self, lm: List[Dict]) -> Dict:
        l_sh  = self._pt(lm, LEFT_SHOULDER);  r_sh  = self._pt(lm, RIGHT_SHOULDER)
        l_hip = self._pt(lm, LEFT_HIP);       r_hip = self._pt(lm, RIGHT_HIP)
        l_an  = self._pt(lm, LEFT_ANKLE);     r_an  = self._pt(lm, RIGHT_ANKLE)

        mid_sh  = ((l_sh[0]+r_sh[0])/2,  (l_sh[1]+r_sh[1])/2)
        mid_hip = ((l_hip[0]+r_hip[0])/2, (l_hip[1]+r_hip[1])/2)
        mid_an  = ((l_an[0]+r_an[0])/2,   (l_an[1]+r_an[1])/2)
        back_a  = self._smooth(self._angle(mid_sh, mid_hip, mid_an), 'back_angle')

        errors = []
        if back_a > 195:
            errors.append("hips_too_high")
        elif back_a < 155:
            errors.append("hips_too_low")

        self._frame_n += 1
        if self._frame_n % 30 == 0:
            print(f"[PLANK] back={back_a:.0f}° errors={errors}")

        self.current_phase = MovementPhase.HOLD
        return {
            'phase':     MovementPhase.HOLD,
            'errors':    errors,
            'rep_count': 0,
            'angles':    {'back': back_a},
        }

    # ── LUNGE ─────────────────────────────────────────────────────────────────

    def analyze_lunge(self, lm: List[Dict]) -> Dict:
        l_hip = self._pt(lm, LEFT_HIP);   r_hip = self._pt(lm, RIGHT_HIP)
        l_kn  = self._pt(lm, LEFT_KNEE);  r_kn  = self._pt(lm, RIGHT_KNEE)
        l_an  = self._pt(lm, LEFT_ANKLE); r_an  = self._pt(lm, RIGHT_ANKLE)

        lka = self._angle(l_hip, l_kn, l_an)
        rka = self._angle(r_hip, r_kn, r_an)

        # Front leg = lower knee in frame (larger y value)
        if l_kn[1] >= r_kn[1]:
            front_ka = self._smooth(lka, 'front_knee')
        else:
            front_ka = self._smooth(rka, 'front_knee')

        TOP_THRESHOLD    = 155
        BOTTOM_THRESHOLD = 105

        if front_ka >= TOP_THRESHOLD:
            phase = MovementPhase.TOP
        elif front_ka <= BOTTOM_THRESHOLD:
            phase = MovementPhase.BOTTOM
        elif self.current_phase in (MovementPhase.TOP, MovementPhase.IDLE):
            phase = MovementPhase.DESCENDING
        else:
            phase = MovementPhase.ASCENDING

        if phase == MovementPhase.TOP:
            self._was_at_top = True
        if phase == MovementPhase.BOTTOM and self._was_at_top:
            self._was_at_bottom = True
        if (phase == MovementPhase.TOP
                and self._was_at_top
                and self._was_at_bottom):
            self.rep_count += 1
            self._was_at_bottom = False
            print(f"✅ Lunge rep {self.rep_count}! (knee={front_ka:.0f}°)")

        self.previous_phase = self.current_phase
        self.current_phase  = phase

        self._frame_n += 1
        if self._frame_n % 30 == 0:
            print(f"[LUNGE] front_knee={front_ka:.0f}° "
                  f"phase={phase.value} reps={self.rep_count}")

        return {
            'phase':     phase,
            'errors':    [],
            'rep_count': self.rep_count,
            'angles':    {'front_knee': front_ka, 'left_knee': lka, 'right_knee': rka},
        }

    # ── Dispatch ──────────────────────────────────────────────────────────────

    def analyze(self, landmarks: List[Dict]) -> Dict:
        if   self.current_exercise == ExerciseType.SQUAT:  return self.analyze_squat(landmarks)
        elif self.current_exercise == ExerciseType.PUSHUP: return self.analyze_pushup(landmarks)
        elif self.current_exercise == ExerciseType.PLANK:  return self.analyze_plank(landmarks)
        elif self.current_exercise == ExerciseType.LUNGE:  return self.analyze_lunge(landmarks)
        return {'phase': MovementPhase.IDLE, 'errors': [], 'rep_count': 0, 'angles': {}}

    def set_exercise(self, exercise: ExerciseType):
        if self.current_exercise != exercise:
            self.current_exercise = exercise
            self.reset()

    def reset(self):
        self.rep_count      = 0
        self.current_phase  = MovementPhase.IDLE
        self.previous_phase = MovementPhase.IDLE
        self._was_at_top    = False
        self._was_at_bottom = False
        self._frame_n       = 0
        for q in self._hist.values():
            q.clear()
        print(f"Counter reset ({self.current_exercise.value})")


def check_full_body(landmarks: List[Dict], threshold: float = 0.3) -> bool:
    """
    Returns True if enough keypoints are visible to analyze pose.
    Requires hips, knees and ankles (for squat/lunge)
    or shoulders, elbows, wrists (for pushup).
    """
    if not landmarks or len(landmarks) < 17:
        return False

    def vis(idx):
        return (idx < len(landmarks) and
                landmarks[idx].get('visibility', 0.0) >= threshold)

    # Need at least hips + knees visible
    lower_body = (vis(LEFT_HIP) and vis(RIGHT_HIP) and
                  vis(LEFT_KNEE) and vis(RIGHT_KNEE))

    # Or upper body for pushups
    upper_body = (vis(LEFT_SHOULDER) and vis(RIGHT_SHOULDER) and
                  vis(LEFT_ELBOW)    and vis(RIGHT_ELBOW))

    return lower_body or upper_body
