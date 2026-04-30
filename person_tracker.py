"""
PERSON_TRACKER.PY - 30-min Person Locking System
Uses Color Histogram (HSV) + Spatial IoU tracking
NO face_recognition / NO dlib â€” compatible Jetson Nano ARM
Date: 2025
"""

import cv2
import numpy as np
import time
from typing import Optional, Tuple, List, Dict


class PersonTracker:
    """
    Tracks a locked person for 30 minutes using:
    1. Color histogram matching (HSV torso region) â€” primary
    2. Spatial IoU tracking â€” fallback
    No external libs required beyond OpenCV + numpy.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}

        self.is_locked        = False
        self.locked_user_id   = None
        self.lock_start_time  = None
        self.lock_duration    = 30 * 60  # 30 minutes

        self.locked_histogram      = None
        self.hist_match_threshold  = 0.70

        self.locked_bbox           = None
        self.bbox_iou_threshold    = 0.35

        self.last_match_time           = None
        self.tracking_lost_threshold   = 5.0

        print("PersonTracker initialized (Color Histogram + Spatial IoU)")

    def _extract_torso_histogram(self, frame: np.ndarray, bbox: Tuple) -> Optional[np.ndarray]:
        try:
            x1, y1, x2, y2 = bbox
            h_box = y2 - y1
            torso_y1 = y1 + int(h_box * 0.25)
            torso_y2 = y1 + int(h_box * 0.75)
            torso_x1 = max(0, x1 + int((x2 - x1) * 0.1))
            torso_x2 = min(frame.shape[1], x2 - int((x2 - x1) * 0.1))

            torso = frame[torso_y1:torso_y2, torso_x1:torso_x2]
            if torso.size == 0:
                return None

            hsv  = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
            return hist

        except Exception as e:
            print(f"Histogram extraction error: {e}")
            return None

    def _match_histogram(self, frame: np.ndarray, bbox: Tuple) -> bool:
        if self.locked_histogram is None:
            return False
        current_hist = self._extract_torso_histogram(frame, bbox)
        if current_hist is None:
            return False
        score = cv2.compareHist(self.locked_histogram, current_hist, cv2.HISTCMP_CORREL)
        return score >= self.hist_match_threshold

    def _calculate_iou(self, bbox1: Tuple, bbox2: Tuple) -> float:
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2

        x1_i = max(x1_1, x1_2); y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2); y2_i = min(y2_1, y2_2)

        if x2_i < x1_i or y2_i < y1_i:
            return 0.0

        inter  = (x2_i - x1_i) * (y2_i - y1_i)
        area1  = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2  = (x2_2 - x1_2) * (y2_2 - y1_2)
        union  = area1 + area2 - inter
        return inter / union if union > 0 else 0.0

    def _match_spatial(self, bbox: Tuple) -> bool:
        if self.locked_bbox is None:
            return False
        iou = self._calculate_iou(self.locked_bbox, bbox)
        if iou > self.bbox_iou_threshold:
            self.locked_bbox = bbox
            return True
        return False

    def lock_person(self, frame: np.ndarray, bbox: Tuple) -> bool:
        if self.is_locked:
            print("Already locked to a user")
            return False

        hist = self._extract_torso_histogram(frame, bbox)
        if hist is None:
            print("Histogram extraction failed â€” spatial-only tracking")

        self.is_locked        = True
        self.locked_user_id   = f"user_{int(time.time())}"
        self.lock_start_time  = time.time()
        self.locked_histogram = hist
        self.locked_bbox      = bbox
        self.last_match_time  = time.time()

        print(f"Person locked: {self.locked_user_id}")
        print(f"   Session duration: {self.lock_duration // 60} minutes")
        return True

    def unlock(self):
        self.is_locked        = False
        self.locked_user_id   = None
        self.lock_start_time  = None
        self.locked_histogram = None
        self.locked_bbox      = None
        self.last_match_time  = None
        print("Person unlocked")

    def find_locked_person(self, frame: np.ndarray, detections: List[Dict]) -> Optional[Dict]:
        if not self.is_locked:
            return None

        if time.time() - self.lock_start_time > self.lock_duration:
            print("Session ended (30 min)")
            self.unlock()
            return None

        best_match   = None
        best_iou     = 0.0

        for detection in detections:
            bbox = detection['bbox']

            hist_match    = self._match_histogram(frame, bbox)
            spatial_match = self._match_spatial(bbox)

            if hist_match:
                iou = self._calculate_iou(self.locked_bbox, bbox) if self.locked_bbox else 0.5
                if iou > best_iou:
                    best_iou   = iou
                    best_match = detection

            elif spatial_match and best_match is None:
                best_match = detection

        if best_match:
            self.locked_bbox     = best_match['bbox']
            self.last_match_time = time.time()
        else:
            if self.last_match_time and (time.time() - self.last_match_time) > self.tracking_lost_threshold:
                print("Tracking lost for >5s â€” unlocking")
                self.unlock()
                return None

        return best_match

    def get_status(self) -> Dict:
        if not self.is_locked:
            return {'locked': False, 'time_remaining': 0, 'user_id': None}

        elapsed   = time.time() - self.lock_start_time
        remaining = max(0, self.lock_duration - elapsed)

        return {
            'locked':         True,
            'time_remaining': remaining,
            'user_id':        self.locked_user_id
        }