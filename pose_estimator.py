"""
POSE_ESTIMATOR.PY - YOLOv8 Pose Estimation
Optimised for Jetson Nano 4GB: device=0 (GPU), imgsz=224
Date: 2026
"""

import cv2
import numpy as np
import os
from typing import List, Dict, Tuple, Optional


class PoseEstimator:
    """
    YOLOv8-pose for human pose estimation.
    Uses CUDA GPU (device=0) on Jetson Nano.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.model  = None
        self._initialize_model()

    def _initialize_model(self):
        try:
            from ultralytics import YOLO
            model_path = self.config.get('model_path', 'yolov8n-pose.pt')
            
            # Expand user path (~/models/...)
            model_path = os.path.expanduser(model_path)            
            # Try alternative locations if model not found in current directory
            if not os.path.exists(model_path):
                alternative_paths = [
                    os.path.expanduser('~/models/yolov8n-pose.pt'),
                    os.path.expanduser('~/yolov8n-pose.pt'),
                    '/tmp/yolov8n-pose.pt',
                    'yolov8n-pose.pt'
                ]
                for alt_path in alternative_paths:
                    if os.path.exists(alt_path):
                        model_path = alt_path
                        break
            
            print(f"🔄 Loading YOLOv8-pose from: {model_path}")
            
            if not os.path.exists(model_path):
                print(f"❌ Model file not found: {model_path}")
                print(f"Please download manually:")
                print(f"  mkdir -p ~/models")
                print(f"  cd ~/models") 
                print(f"  wget https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n-pose.pt")
                raise FileNotFoundError(f"Model file not found: {model_path}")
            
            self.model = YOLO(model_path)
            print(f"âœ… YOLOv8-pose loaded: {model_path}")
        except Exception as e:
            print(f"âŒ Error loading model: {e}")
            raise

    # â”€â”€ Detection â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def detect_people(self, frame: np.ndarray) -> List[Dict]:
        """
        Detect all people (bounding boxes only, fast).
        Returns list of {'bbox': (x1,y1,x2,y2), 'confidence': float}
        """
        try:
            imgsz = self.config.get('imgsz', 256)
            conf  = self.config.get('conf',  0.4)
            device = self.config.get('device', 0)
            results = self.model(
                frame, verbose=False,
                classes=[0], imgsz=imgsz,
                conf=conf, device=device
            )
            detections = []
            for result in results:
                if result.boxes is None:
                    continue
                for box in result.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    detections.append({
                        'bbox':       (int(x1), int(y1), int(x2), int(y2)),
                        'confidence': float(box.conf[0])
                    })
            return detections
        except Exception as e:
            print(f"âš ï¸  Detection error: {e}")
            return []

    def process(self, frame: np.ndarray,
                person_bbox: Optional[Tuple[int, int, int, int]] = None
                ) -> Optional[Dict]:
        """
        Full pose estimation on frame.
        Returns landmark dict or None.
        """
        try:
            imgsz  = self.config.get('imgsz', 224)
            device = self.config.get('device', 0)
            results = self.model(frame, verbose=False, imgsz=imgsz, device=device)

            for result in results:
                boxes     = result.boxes
                keypoints = result.keypoints
                if boxes is None or keypoints is None:
                    continue

                if person_bbox is not None:
                    box_idx = self._find_matching_detection(boxes, person_bbox)
                    if box_idx is None:
                        continue
                else:
                    if len(boxes) == 0:
                        continue
                    box_idx = 0

                kp   = keypoints[box_idx].xy[0].cpu().numpy()
                conf = keypoints[box_idx].conf[0].cpu().numpy()
                x1, y1, x2, y2 = boxes[box_idx].xyxy[0].cpu().numpy()

                landmarks = [
                    {'x': float(kp[i][0]),
                     'y': float(kp[i][1]),
                     'visibility': float(conf[i])}
                    for i in range(len(kp))
                ]
                return {
                    'landmarks': landmarks,
                    'bbox':       (int(x1), int(y1), int(x2), int(y2)),
                    'num_people': len(boxes)
                }
        except Exception as e:
            print(f"âš ï¸  Pose estimation error: {e}")
        return None

    # â”€â”€ IoU matching â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _find_matching_detection(self, boxes, target) -> Optional[int]:
        best_iou = 0.3
        best_idx = None
        for idx, box in enumerate(boxes):
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            iou = self._iou((int(x1), int(y1), int(x2), int(y2)), target)
            if iou > best_iou:
                best_iou = iou
                best_idx = idx
        return best_idx

    @staticmethod
    def _iou(a, b) -> float:
        xi1 = max(a[0], b[0]); yi1 = max(a[1], b[1])
        xi2 = min(a[2], b[2]); yi2 = min(a[3], b[3])
        if xi2 < xi1 or yi2 < yi1:
            return 0.0
        inter = (xi2 - xi1) * (yi2 - yi1)
        area_a = (a[2]-a[0]) * (a[3]-a[1])
        area_b = (b[2]-b[0]) * (b[3]-b[1])
        union = area_a + area_b - inter
        return inter / union if union > 0 else 0.0

    # â”€â”€ Drawing â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def draw_landmarks(self, frame, pose_result, color=(0, 255, 0)):
        """Draw skeleton on frame (used for video output)."""
        if pose_result is None:
            return frame
        landmarks = pose_result['landmarks']
        connections = [
            (0,1),(0,2),(1,3),(2,4),
            (5,6),(5,7),(7,9),(6,8),(8,10),
            (5,11),(6,12),(11,12),
            (11,13),(13,15),(12,14),(14,16),
        ]
        for s, e in connections:
            if s >= len(landmarks) or e >= len(landmarks):
                continue
            ls, le = landmarks[s], landmarks[e]
            if ls['visibility'] > 0.5 and le['visibility'] > 0.5:
                cv2.line(frame,
                         (int(ls['x']), int(ls['y'])),
                         (int(le['x']), int(le['y'])),
                         color, 2)
        for lm in landmarks:
            if lm['visibility'] > 0.5:
                cv2.circle(frame, (int(lm['x']), int(lm['y'])), 4, color, -1)
                cv2.circle(frame, (int(lm['x']), int(lm['y'])), 5, (255,255,255), 1)
        x1, y1, x2, y2 = pose_result['bbox']
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        return frame

    def close(self):
        print("ðŸ›‘ PoseEstimator closed")


class OptimizedPoseEstimator(PoseEstimator):
    """
    Optimized version of PoseEstimator for enhanced performance.
    Inherits from PoseEstimator and adds additional optimizations.
    """

    def __init__(self, config: dict = None):
        super().__init__(config)
        # Add any additional initialization or optimizations here

    def process(self, frame: np.ndarray, person_bbox: Optional[Tuple[int, int, int, int]] = None) -> Optional[Dict]:
        """
        Optimized full pose estimation on frame.
        Returns landmark dict or None.
        """
        try:
            # Use the base class process method
            result = super().process(frame, person_bbox)
            if result:
                # Add any additional processing or optimizations here
                result['optimized'] = True  # Example of adding extra data
            return result
        except Exception as e:
            print(f"⚠️ Optimized pose estimation error: {e}")
        return None