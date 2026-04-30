#!/usr/bin/env python3
"""
Improved Rep Counter - Only counts actual exercise movements
"""

import numpy as np
import time

class SquatCounter:
    """Accurate squat rep counter"""
    
    def __init__(self):
        self.rep_count = 0
        self.state = "ready"  # ready, going_down, going_up
        self.last_knee_angle = None
        self.min_angle_threshold = 100  # Minimum angle for squat bottom
        self.max_angle_threshold = 160  # Standing position angle
        self.movement_threshold = 15    # Minimum angle change to count movement
        self.last_update = time.time()
        
    def calculate_knee_angle(self, keypoints):
        """Calculate knee angle from keypoints"""
        try:
            # COCO keypoint indices: hip=11, knee=13, ankle=15 (left side)
            if len(keypoints) < 16:
                return None
                
            hip = keypoints[11]    # Left hip
            knee = keypoints[13]   # Left knee  
            ankle = keypoints[15]  # Left ankle
            
            # Check if all points are valid
            if (hip[0] <= 0 or hip[1] <= 0 or 
                knee[0] <= 0 or knee[1] <= 0 or 
                ankle[0] <= 0 or ankle[1] <= 0):
                return None
            
            # Calculate vectors
            hip_to_knee = np.array([knee[0] - hip[0], knee[1] - hip[1]])
            knee_to_ankle = np.array([ankle[0] - knee[0], ankle[1] - knee[1]])
            
            # Calculate angle
            cos_angle = np.dot(hip_to_knee, knee_to_ankle) / (
                np.linalg.norm(hip_to_knee) * np.linalg.norm(knee_to_ankle)
            )
            cos_angle = np.clip(cos_angle, -1.0, 1.0)
            angle = np.arccos(cos_angle) * 180 / np.pi
            
            return angle
            
        except Exception as e:
            return None
    
    def update(self, keypoints):
        """Update rep counter with new keypoints"""
        current_time = time.time()
        
        # Rate limiting - only check every 0.1 seconds
        if current_time - self.last_update < 0.1:
            return self.rep_count, self.state
        
        self.last_update = current_time
        
        # Calculate knee angle
        knee_angle = self.calculate_knee_angle(keypoints)
        
        if knee_angle is None:
            return self.rep_count, self.state
        
        # State machine for squat detection
        if self.last_knee_angle is not None:
            angle_change = abs(knee_angle - self.last_knee_angle)
            
            # Only process if there's significant movement
            if angle_change > 5:  # Minimum movement to consider
                
                if self.state == "ready" or self.state == "going_up":
                    # Check if starting to squat (angle decreasing)
                    if knee_angle < self.max_angle_threshold and knee_angle < self.last_knee_angle - self.movement_threshold:
                        self.state = "going_down"
                        
                elif self.state == "going_down":
                    # Check if reached bottom and coming back up
                    if knee_angle < self.min_angle_threshold and knee_angle > self.last_knee_angle + self.movement_threshold:
                        self.state = "going_up"
                        self.rep_count += 1
                        print(f"🏋️ Valid squat completed: {self.rep_count}")
        
        self.last_knee_angle = knee_angle
        return self.rep_count, self.state
    
    def reset(self):
        """Reset counter"""
        self.rep_count = 0
        self.state = "ready"
        self.last_knee_angle = None

# Test the counter
if __name__ == "__main__":
    print("🧪 Testing SquatCounter...")
    counter = SquatCounter()
    print("✅ SquatCounter ready")
