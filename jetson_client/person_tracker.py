"""
person_tracker.py - Enhanced Person Tracking for Jetson Client  
Standalone implementation with proper servo integration
"""

import time
import numpy as np
from typing import List, Dict, Optional, Tuple


class PersonTracker:
    """
    Enhanced person tracking for fitness coaching.
    Handles person detection, locking, and position tracking for servo control.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.last_match_time = None
        self.tracking_lost_threshold = self.config.get('lost_threshold', 3.0)
        
        # Tracking state
        self._last_frame = None
        self._last_keypoints = []
        self._center_position = {'x': 0.5, 'y': 0.5}  # Normalized coordinates
        
        print("PersonTracker initialized (Enhanced with servo integration)")

    def update(self, keypoints: list, frame) -> bool:
        """
        Update tracking with current frame and keypoints.
        Returns True if person is tracked and locked.
        """
        self._last_frame = frame
        self._last_keypoints = keypoints

        # Auto-lock if person detected but not locked
        if not self.is_locked and keypoints and len(keypoints) > 0:
            print("🎯 Person detected - auto-locking for tracking...")
            self.lock_person(frame)
            return True

        if not self.is_locked:
            return False

        # Update center position if person is visible
        if keypoints and len(keypoints) > 0:
            self._update_center_position(keypoints)
            self.last_match_time = time.time()
            return True

        # Check if tracking is lost
        if self.last_match_time and (time.time() - self.last_match_time) > self.tracking_lost_threshold:
            print("⚠️ Tracking lost - unlocking")
            self.unlock()
            return False

        return self.is_locked

    def _update_center_position(self, keypoints: list):
        """Update the center position based on keypoints."""
        if not keypoints or len(keypoints) < 17:
            return
        
        try:
            # Use shoulder keypoints for center calculation (COCO format)
            left_shoulder = keypoints[5]   # Left shoulder
            right_shoulder = keypoints[6]  # Right shoulder
            
            # Handle different keypoint formats
            if isinstance(left_shoulder, dict) and 'x' in left_shoulder:
                left_vis = left_shoulder.get('visibility', 1.0)
                right_vis = right_shoulder.get('visibility', 1.0)
                
                if left_vis > 0.5 and right_vis > 0.5:
                    center_x = (left_shoulder['x'] + right_shoulder['x']) / 2.0
                    center_y = (left_shoulder['y'] + right_shoulder['y']) / 2.0
                    
                    # Normalize to frame coordinates if needed
                    if center_x > 1.0:  # Pixel coordinates
                        # Assume 320x240 frame size from config
                        frame_width = 320
                        frame_height = 240
                        center_x /= frame_width
                        center_y /= frame_height
                    
                    self._center_position = {'x': center_x, 'y': center_y}
                    
        except (IndexError, KeyError, TypeError) as e:
            # Silently handle format errors
            pass

    def get_target_position(self) -> Optional[Dict]:
        """Get the current target position for servo tracking."""
        if not self.is_locked:
            return None
        
        return self._center_position.copy()

    def lock_person(self, frame=None, bbox=None) -> bool:
        """
        Lock onto the current person for tracking.
        """
        try:
            import time
            
            self.is_locked = True
            self.locked_user_id = f"user_{int(time.time())}"
            self.lock_start_time = time.time()
            self.last_match_time = time.time()
            
            if frame is not None:
                self._last_frame = frame
            
            print(f"🔒 Person locked for tracking: {self.locked_user_id}")
            return True
            
        except Exception as e:
            print(f"⚠️ Lock person failed: {e}")
            return False

    def unlock(self):
        """Unlock the current person and reset tracking."""
        if self.is_locked:
            print(f"🔓 Person unlocked: {self.locked_user_id}")
        
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.last_match_time = None
        self._center_position = {'x': 0.5, 'y': 0.5}

    def get_status(self) -> Dict:
        """Get current tracking status."""
        return {
            'is_locked': self.is_locked,
            'user_id': self.locked_user_id,
            'lock_duration': time.time() - self.lock_start_time if self.lock_start_time else 0,
            'center_position': self._center_position.copy(),
            'has_keypoints': len(self._last_keypoints) > 0 if self._last_keypoints else False
        }

    # Alias methods for compatibility
    def update_target(self, keypoints: list):
        """Alias for update() method for backward compatibility."""
        return self.update(keypoints, self._last_frame)
        
    @property 
    def locked_id(self):
        """Alias for locked_user_id."""
        return self.locked_user_id
