"""
SERVO_CONTROLLER.PY - Pan/Tilt Camera Tracking
Uses PCA9685 I²C PWM driver to control Tower Pro SG-5010 servo
For Jetson Nano + OAK-D Lite camera head tracking
"""

import time
import threading

try:
    from adafruit_pca9685 import PCA9685
    import board
    import busio
    _PCA9685_AVAILABLE = True
except ImportError:
    _PCA9685_AVAILABLE = False
    print("⚠️  PCA9685 library not available - servo disabled")


class ServoController:
    """
    Controls pan/tilt servo for camera tracking using PCA9685.
    
    Hardware:
    - PCA9685 16-channel PWM driver (I²C address 0x40)
    - Tower Pro SG-5010 servo (5V, pulse 600-2400µs, 0.20s/60°)
    - Pan channel: 0 (horizontal rotation)
    """
    
    def __init__(self, config: dict = None, auto_positioning: bool = True):
        self.config = config or {}
        self.enabled = False
        self.pca = None
        self.pan_channel = self.config.get('pan_channel', 0)
        self.auto_positioning = auto_positioning
        
        # SG-5010 specs: pulse 600-2400µs at 50Hz (20ms period)
        # PCA9685 uses 12-bit PWM (0-4095 for full period)
        # At 50Hz: 1ms = 204.8 counts
        # 600µs  = 123 counts (min)
        # 1500µs = 307 counts (center)
        # 2400µs = 492 counts (max)
        self.pulse_min = self.config.get('pulse_min', 123)
        self.pulse_center = self.config.get('pulse_center', 307)
        self.pulse_max = self.config.get('pulse_max', 492)
        
        # Auto-positioning parameters
        self.auto_scan_range = self.config.get('auto_scan_range', 60)  # degrees
        self.scan_speed = self.config.get('scan_speed', 2)  # degrees per second
        self.person_found_callback = None
        
        # Tracking parameters
        self.current_position = self.pulse_center
        self.target_position = self.pulse_center
        self.smoothing = self.config.get('smoothing', 0.15)  # damping factor
        self.deadzone = self.config.get('deadzone', 0.05)    # ignore small movements
        
        # Auto-positioning state
        self.auto_mode = False
        self.scan_thread = None
        self.scanning = False
        self.person_locked = False
        
        self._lock = threading.Lock()
        self._last_update = time.time()
        
        if _PCA9685_AVAILABLE:
            self._init_pca9685()
    
    def _init_pca9685(self):
        """Initialize PCA9685 I²C PWM driver."""
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            self.pca = PCA9685(i2c, address=0x40)
            self.pca.frequency = 50  # 50Hz for servo control
            
            # Set to center position on startup
            self._set_pulse(self.pan_channel, self.pulse_center)
            self.enabled = True
            print(f"✅ Servo controller initialized (SG-5010 on channel {self.pan_channel})")
            print(f"   Pulse range: {self.pulse_min}-{self.pulse_max} (center: {self.pulse_center})")
        except Exception as e:
            print(f"⚠️  Servo init failed: {e}")
            self.enabled = False
    
    def _set_pulse(self, channel: int, pulse: int):
        """Set PWM pulse width on channel (0-4095 range)."""
        if self.pca and self.enabled:
            try:
                pulse = max(self.pulse_min, min(self.pulse_max, pulse))
                self.pca.channels[channel].duty_cycle = pulse << 4  # 12-bit to 16-bit
            except Exception as e:
                print(f"⚠️  Servo set pulse error: {e}")
    
    def track_person(self, keypoints, frame_shape):
        """
        Track person's horizontal position and adjust camera pan.
        
        Args:
            keypoints: List of pose keypoints (various formats supported)
            frame_shape: (height, width, channels) of frame
        """
        if not self.enabled or not keypoints:
            return
        
        # Calculate person's center X from shoulder keypoints
        try:
            # Handle different keypoints formats
            if len(keypoints) < 17:
                return  # Need at least 17 keypoints for COCO format
            
            # COCO 17: LEFT_SHOULDER=5, RIGHT_SHOULDER=6
            left_shoulder = keypoints[5] 
            right_shoulder = keypoints[6]
            
            # Handle different keypoint formats
            if isinstance(left_shoulder, dict):
                # Dictionary format: {'x': 0.5, 'y': 0.3, 'visibility': 0.9}
                if ('x' in left_shoulder and 'x' in right_shoulder):
                    left_vis = left_shoulder.get('visibility', 1.0)
                    right_vis = right_shoulder.get('visibility', 1.0)
                    if left_vis > 0.5 and right_vis > 0.5:
                        person_x = (left_shoulder['x'] + right_shoulder['x']) / 2.0
                    else:
                        return
                else:
                    return
            elif hasattr(left_shoulder, 'x'):
                # Object format: keypoint.x, keypoint.y, keypoint.visibility
                left_vis = getattr(left_shoulder, 'visibility', 1.0)
                right_vis = getattr(right_shoulder, 'visibility', 1.0)
                if left_vis > 0.5 and right_vis > 0.5:
                    person_x = (left_shoulder.x + right_shoulder.x) / 2.0
                else:
                    return
            elif isinstance(left_shoulder, (list, tuple)) and len(left_shoulder) >= 2:
                # List/tuple format: [x, y, visibility] or [x, y]
                left_vis = left_shoulder[2] if len(left_shoulder) > 2 else 1.0
                right_vis = right_shoulder[2] if len(right_shoulder) > 2 else 1.0
                if left_vis > 0.5 and right_vis > 0.5:
                    person_x = (left_shoulder[0] + right_shoulder[0]) / 2.0
                else:
                    return
            else:
                print(f"🔧 Unknown keypoint format: {type(left_shoulder)}")
                return
            
            # Map person's X position to servo angle
            # person_x: 0 (left) → 1 (right)  
            # servo: pulse_max (left) → pulse_min (right) [inverted for camera]
            target = self.pulse_max - (person_x * (self.pulse_max - self.pulse_min))
            
            with self._lock:
                # Apply deadzone to avoid micro-jitter
                diff = abs(target - self.current_position)
                if diff > (self.pulse_max - self.pulse_min) * self.deadzone:
                    # Smooth transition using exponential moving average
                    self.target_position = target
                    self.current_position += (self.target_position - self.current_position) * self.smoothing
                    
                    # Limit update rate to avoid overloading I²C bus
                    now = time.time()
                    if now - self._last_update > 0.05:  # 20Hz max
                        self._set_pulse(self.pan_channel, int(self.current_position))
                        self._last_update = now
                        print(f"🎯 Servo tracking: person_x={person_x:.3f} → pulse={int(self.current_position)}")
        
        except (IndexError, KeyError, TypeError, AttributeError) as e:
            # Silently handle keypoint format errors - just print debug once per second
            now = time.time()
            if not hasattr(self, '_last_error_time') or now - self._last_error_time > 1.0:
                print(f"🔧 Servo keypoint format issue: {type(e).__name__} - {e}")
                if keypoints:
                    print(f"🔍 Debug: keypoints[0] type={type(keypoints[0])}, len={len(keypoints)}")
                    if len(keypoints) > 5:
                        print(f"🔍 Debug: shoulder[5]={keypoints[5]}, shoulder[6]={keypoints[6]}")
                self._last_error_time = now
    
    def center(self):
        """Move servo to center position."""
        if self.enabled:
            with self._lock:
                self.current_position = self.pulse_center
                self.target_position = self.pulse_center
                self._set_pulse(self.pan_channel, self.pulse_center)
            print("🎯 Servo centered")
    
    def start_auto_positioning(self, person_found_callback=None):
        """
        Start automatic person detection and positioning.
        Servo will scan until it detects a person with 17 landmarks.
        """
        if not self.enabled or not self.auto_positioning:
            return
        
        self.person_found_callback = person_found_callback
        self.auto_mode = True
        self.scanning = True
        self.person_locked = False
        
        if self.scan_thread is None or not self.scan_thread.is_alive():
            self.scan_thread = threading.Thread(target=self._auto_scan_loop, daemon=True)
            self.scan_thread.start()
            print("🔍 Auto-positioning started - scanning for person...")
    
    def stop_auto_positioning(self):
        """Stop automatic positioning and center servo."""
        self.auto_mode = False
        self.scanning = False
        if self.scan_thread:
            self.scan_thread = None
        self.center()
        print("🛑 Auto-positioning stopped")
    
    def person_detected(self, keypoints_count: int):
        """
        Notify servo that person has been detected.
        If 17+ landmarks, stop scanning and switch to tracking mode.
        """
        if not self.auto_mode:
            return
            
        if keypoints_count >= 17 and self.scanning:
            self.scanning = False
            self.person_locked = True
            print(f"👤 Person locked with {keypoints_count} landmarks - switching to tracking")
            
            if self.person_found_callback:
                self.person_found_callback()
    
    def _auto_scan_loop(self):
        """Background thread for automatic camera scanning."""
        scan_direction = 1  # 1 = right, -1 = left
        
        while self.auto_mode and self.scanning:
            try:
                # Calculate scan positions
                center_pulse = self.pulse_center
                scan_range = (self.pulse_max - self.pulse_min) * (self.auto_scan_range / 180.0)
                
                if scan_direction == 1:
                    # Scan right
                    target = min(self.pulse_max, center_pulse + scan_range)
                else:
                    # Scan left  
                    target = max(self.pulse_min, center_pulse - scan_range)
                
                # Move to target position smoothly
                self._move_to_position(target, speed=self.scan_speed)
                
                # Reverse direction at limits
                if (scan_direction == 1 and target >= center_pulse + scan_range) or \
                   (scan_direction == -1 and target <= center_pulse - scan_range):
                    scan_direction *= -1
                    time.sleep(0.5)  # Pause at extremes
                
            except Exception as e:
                print(f"⚠️ Auto-scan error: {e}")
                break
        
        print("🔍 Auto-scan loop ended")
    
    def _move_to_position(self, target_pulse: int, speed: float = 2.0):
        """
        Move servo smoothly to target position.
        
        Args:
            target_pulse: Target PWM pulse value
            speed: Movement speed in degrees per second
        """
        if not self.enabled:
            return
        
        # Calculate movement parameters
        current = self.current_position
        distance = abs(target_pulse - current)
        direction = 1 if target_pulse > current else -1
        
        # Convert speed from degrees/sec to pulse/sec
        degrees_per_pulse = 180.0 / (self.pulse_max - self.pulse_min)
        pulses_per_second = speed / degrees_per_pulse
        
        # Move step by step
        steps = max(1, int(distance / (pulses_per_second * 0.05)))  # 50ms intervals
        step_size = distance / steps
        
        for i in range(steps):
            if not (self.auto_mode and self.scanning):
                break
                
            new_position = current + (direction * step_size * (i + 1))
            
            with self._lock:
                self.current_position = new_position
                self._set_pulse(self.pan_channel, int(new_position))
            
            time.sleep(0.05)  # 50ms interval
    
    def close(self):
        """Clean shutdown - stop auto-positioning, center servo and release I²C."""
        self.stop_auto_positioning()
        time.sleep(0.5)
        
        if self.enabled:
            self.center()
            time.sleep(0.5)
            if self.pca:
                try:
                    self.pca.deinit()
                except Exception:
                    pass
            print("✅ Servo controller closed")