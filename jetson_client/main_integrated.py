"""
MAIN.PY - ROBOT-GYM V3 - Complete Hardware Integration
Jetson Nano 4GB + OAK-D Lite + USB Kisonli Speaker + Touchscreen + Servo

COMPLETE SYSTEM FLOW:
1. Boot → USB Audio + TouchScreen GUI + Hardware Check
2. Welcome "Hello, let's start" → TouchScreen shows "Scan QR" 
3. User scans QR → Dashboard with lock/unlock
4. Lock → Servo auto-positions until 17 landmarks detected
5. No vision → "Stand in front of camera" 
6. Exercise → TouchScreen shows reps + Audio coaching
7. Unlock → Analysis via dashboard + TouchScreen summary
"""

import cv2
import time
import yaml
import os
import sys
import threading
import numpy as np
import subprocess

# ── Path setup ──────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

# ── Constants ───────────────────────────────────────────────────────────────
JETSON_IP = "10.37.139.83"
STREAM_QUALITY = 60
DASHBOARD_URL = f"http://{JETSON_IP}:8080"

# ── Hardware imports with fallbacks ────────────────────────────────────────
# USB Audio Manager
try:
    from usb_audio_manager import USBAudioManager
    HAS_USB_AUDIO = True
except ImportError:
    HAS_USB_AUDIO = False
    print("⚠️ USB Audio Manager not available")

# TouchScreen GUI
try:
    from touchscreen_gui import TouchScreenGUI
    HAS_TOUCHSCREEN = True
except ImportError:
    HAS_TOUCHSCREEN = False
    print("⚠️ TouchScreen GUI not available")

# Boot Sequence Manager
try:
    from boot_sequence import BootSequenceManager
    HAS_BOOT_MANAGER = True
except ImportError:
    HAS_BOOT_MANAGER = False
    print("⚠️ Boot Sequence Manager not available")

# Web Interface
try:
    from web_interface import WebInterface, AppState
    HAS_WEB = True
except ImportError:
    HAS_WEB = False
    print("⚠️ Web Interface not available")

# Session Tracker  
try:
    from session_tracker import SessionTracker
    HAS_TRACKER = True
except ImportError:
    HAS_TRACKER = False
    print("⚠️ Session Tracker not available")

# Servo Controller
try:
    from servo_controller import ServoController
    HAS_SERVO = True
except ImportError:
    HAS_SERVO = False
    print("⚠️ Servo Controller not available")

# ── Core modules ────────────────────────────────────────────────────────────
from biomechanics import BiomechanicsAnalyzer, ExerciseType
from tts_engine import TTSEngine
from coaching_engine import CoachingEngine
from camera_capture import CameraCapture
from pose_estimator import PoseEstimator
from person_tracker import PersonTracker


class RobotGymSystem:
    """
    Complete Robot-Gym system coordinator.
    
    Manages hardware integration, system flow, and user interactions
    across touchscreen, web dashboard, audio, and camera systems.
    """
    
    def __init__(self):
        # System state
        self.running = False
        self.system_ready = False
        
        # Hardware managers
        self.usb_audio = None
        self.gui = None
        self.camera = None
        self.pose = None
        self.bio = None
        self.tts = None
        self.coach = None
        self.tracker = None
        self.servo = None
        self.web = None
        self.app_state = None
        self.boot_manager = None
        
        # Session state
        self.current_exercise = ExerciseType.SQUAT
        self.session_tracker = None
        self.session_start_time = time.time()
        
        # Performance tracking
        self.fps_start = time.time()
        self.fps_count = 0
        self.current_fps = 0.0
        self.frame_count = 0
        
        # Threading
        self.gui_thread = None
        self.main_thread = None
        
        print("✅ Robot-Gym System initialized")
    
    def load_config(self, path: str) -> dict:
        """Load system configuration."""
        try:
            with open(path, 'r') as f:
                cfg = yaml.safe_load(f) or {}
            print(f"✅ Config loaded: {path}")
            return cfg
        except FileNotFoundError:
            print(f"⚠️ Config not found at {path}, using defaults.")
            return {}
        except Exception as e:
            print(f"⚠️ Config load error: {e}")
            return {}
    
    def initialize_hardware(self, config: dict):
        """Initialize all hardware components."""
        print("\n🔧 Initializing hardware components...")
        
        # 1. USB Audio Manager (first for audio feedback)
        if HAS_USB_AUDIO:
            try:
                audio_config = config.get('audio', {})
                self.usb_audio = USBAudioManager(audio_config)
                print("✅ USB Audio Manager ready")
            except Exception as e:
                print(f"⚠️ USB Audio init failed: {e}")
        
        # 2. Camera System
        try:
            camera_config = config.get('camera', {})
            self.camera = CameraCapture(camera_config)
            print("✅ Camera system ready")
        except Exception as e:
            print(f"❌ Camera init failed: {e}")
            return False
        
        # 3. AI/Pose System
        try:
            pose_config = config.get('pose', {})
            self.pose = PoseEstimator(pose_config)
            self.bio = BiomechanicsAnalyzer(config.get('biomechanics', {}))
            self.tracker = PersonTracker()
            self.bio.set_exercise(ExerciseType.SQUAT)
            print("✅ AI/Pose system ready")
        except Exception as e:
            print(f"❌ AI/Pose init failed: {e}")
            return False
        
        # 4. TTS Engine with USB Audio
        try:
            tts_config = config.get('tts', {})
            self.tts = TTSEngine(tts_config, self.usb_audio)
            self.coach = CoachingEngine(self.tts, config.get('coaching', {}))
            print("✅ TTS/Coaching system ready")
        except Exception as e:
            print(f"⚠️ TTS init failed: {e}")
        
        # 5. Servo Controller
        if HAS_SERVO:
            try:
                servo_config = config.get('servo', {})
                self.servo = ServoController(servo_config, auto_positioning=True)
                print("✅ Servo controller ready")
            except Exception as e:
                print(f"⚠️ Servo init failed: {e}")
        
        # 6. Web Interface
        if HAS_WEB:
            try:
                self.app_state = AppState()
                web_config = config.get('web', {})
                web_config.update({'host': '0.0.0.0', 'port': 8080})
                self.web = WebInterface(self.app_state, web_config)
                print("✅ Web interface ready")
            except Exception as e:
                print(f"⚠️ Web init failed: {e}")
        
        # 7. Session Tracker
        if HAS_TRACKER:
            try:
                self.session_tracker = SessionTracker(exercise='squat')
                print("✅ Session tracker ready")
            except Exception as e:
                print(f"⚠️ Session tracker failed: {e}")
        
        return True
    
    def initialize_gui(self, config: dict):
        """Initialize TouchScreen GUI in separate thread."""
        if not HAS_TOUCHSCREEN:
            print("⚠️ TouchScreen GUI not available - using fallback")
            return True
            
        try:
            gui_config = {
                'width': 480,
                'height': 320,
                'dashboard_url': DASHBOARD_URL
            }
            gui_config.update(config.get('gui', {}))
            
            self.gui = TouchScreenGUI(gui_config)
            
            # Set GUI callbacks
            self.gui.set_callback('lock', self.manual_lock)
            self.gui.set_callback('unlock', self.manual_unlock) 
            self.gui.set_callback('reset', self.manual_reset)
            self.gui.set_callback('quit', self.shutdown)
            
            # Start GUI in separate thread
            self.gui_thread = threading.Thread(target=self.gui.run, daemon=True)
            self.gui_thread.start()
            
            print("✅ TouchScreen GUI started")
            return True
            
        except Exception as e:
            print(f"⚠️ GUI init failed: {e}")
            return False
    
    def start_boot_sequence(self, config: dict):
        """Execute complete boot sequence."""
        if not HAS_BOOT_MANAGER:
            print("⚠️ Boot manager not available - manual boot")
            self.system_ready = True
            return True
            
        try:
            # Create boot manager with callbacks
            self.boot_manager = BootSequenceManager(
                config=config,
                gui_callback=self.update_gui_boot_status,
                audio_callback=self.speak_boot_message
            )
            
            # Set hardware references
            self.boot_manager.set_hardware_managers(
                camera=self.camera,
                audio_manager=self.usb_audio,
                servo=self.servo
            )
            
            # Execute boot sequence
            success = self.boot_manager.start_boot_sequence()
            
            if success:
                self.system_ready = True
                # Switch GUI to QR screen
                if self.gui:
                    self.gui.show_screen('qr')
                    
            return success
            
        except Exception as e:
            print(f"❌ Boot sequence failed: {e}")
            return False
    
    def update_gui_boot_status(self, message: str, hw_status: dict):
        """Update GUI with boot status."""
        if self.gui:
            self.gui.update_boot_status(message, hw_status)
    
    def speak_boot_message(self, text: str, priority: bool = False):
        """Speak boot message via TTS."""
        if self.tts:
            self.tts.speak(text, priority)
    
    def start_web_interface(self):
        """Start web dashboard."""
        if self.web:
            try:
                self.web.start()
                print(f"📱 Web Dashboard: {DASHBOARD_URL}")
                print(f"📈 History page: {DASHBOARD_URL}/history")
                print(f"📊 Analysis page: {DASHBOARD_URL}/analysis")
            except Exception as e:
                print(f"⚠️ Web start failed: {e}")
    
    def main_loop(self):
        """Main system processing loop."""
        print("\n🚀 Starting main processing loop...")
        
        if self.gui:
            self.gui.show_screen('ready' if self.system_ready else 'qr')
        
        self.running = True
        latest_keypoints = None
        latest_frame = None
        
        try:
            while self.running:
                # Get frame from camera
                frame = self.camera.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                self.frame_count += 1
                self.fps_count += 1
                
                # Calculate FPS
                if self.fps_count % 30 == 0:
                    self.current_fps = 30 / (time.time() - self.fps_start)
                    self.fps_start = time.time()
                
                # Process pose estimation
                keypoints, frame_with_pose = self.pose.process_frame(frame)
                latest_keypoints = keypoints
                latest_frame = frame
                
                # Update person tracker
                locked = self.tracker.update(keypoints, frame_with_pose)
                
                # Handle servo auto-positioning
                if self.servo and not locked:
                    # Check if we need to start auto-positioning
                    if not self.servo.auto_mode:
                        self.servo.start_auto_positioning(self.on_person_found)
                    
                    # Notify servo of person detection
                    keypoint_count = len(keypoints) if keypoints else 0
                    self.servo.person_detected(keypoint_count)
                
                elif self.servo and locked:
                    # Stop auto-positioning and track person
                    if self.servo.auto_mode:
                        self.servo.stop_auto_positioning()
                    
                    # Track person movement
                    if keypoints:
                        self.servo.track_person(keypoints, frame.shape)
                
                # Process exercise analysis if locked
                if locked and keypoints:
                    result = self.bio.analyze(keypoints)
                    phase = result.get('phase', 'idle')
                    if hasattr(phase, 'value'):
                        phase = phase.value
                    errors = result.get('errors', [])
                    angles = result.get('angles', {})
                    
                    # Process coaching
                    self.coach.process(
                        exercise=self.current_exercise.value,
                        errors=errors,
                        angles=angles,
                        rep_count=self.bio.rep_count
                    )
                    
                    # Announce reps
                    if self.bio.rep_count > 0:
                        self.coach.announce_rep(self.bio.rep_count, self.current_exercise.value)
                    
                    # Update session tracker
                    if self.session_tracker:
                        self.session_tracker.update(self.bio.rep_count, errors, angles)
                        self.session_tracker.user_id = getattr(self.tracker, 'locked_id', '')
                else:
                    phase, errors, angles = "idle", [], {}
                
                # Update GUI
                self.update_displays(locked, phase, errors, angles)
                
                # Handle web commands
                self.handle_web_commands(latest_keypoints, latest_frame)
                
                # Update web stream
                self.update_web_stream(frame_with_pose, locked, phase, errors, angles)
                
                # Check for no person detected
                if locked and (not keypoints or len(keypoints) < 10):
                    if self.frame_count % 150 == 0:  # Every 5 seconds at 30fps
                        if self.tts:
                            self.tts.speak("Stand in front of camera")
                
        except KeyboardInterrupt:
            print("\n❌ Interrupted by user")
        
        except Exception as e:
            print(f"\n❌ Main loop error: {e}")
        
        finally:
            print("\n🛑 Shutting down...")
            self.cleanup()
    
    def update_displays(self, locked: bool, phase: str, errors: list, angles: dict):
        """Update GUI and determine appropriate screen."""
        if not self.gui:
            return
        
        # Determine screen based on state
        if locked:
            # Show exercise screen during workout
            if self.gui.current_screen != 'exercise':
                self.gui.show_screen('exercise')
            
            # Update exercise display
            self.gui.update_exercise_display(
                rep_count=self.bio.rep_count,
                exercise=self.current_exercise.value,
                phase=phase,
                errors=errors,
                locked=locked
            )
        else:
            # Show QR/ready screen when not locked
            if self.gui.current_screen not in ['qr', 'ready']:
                self.gui.show_screen('qr' if self.system_ready else 'ready')
    
    def update_web_stream(self, frame, locked: bool, phase: str, errors: list, angles: dict):
        """Update web interface and video stream.""" 
        if not (self.web and self.app_state):
            return
        
        # Update app state
        coaching_stats = self.coach.get_stats() if self.coach else {}
        self.app_state.update({
            'rep_count': self.bio.rep_count,
            'exercise': self.current_exercise.value,
            'phase': phase,
            'errors': errors,
            'angles': angles,
            'fps': self.current_fps,
            'locked': locked,
            'session_secs': int(time.time() - self.session_start_time),
            'total_feedbacks': coaching_stats.get('total_feedbacks', 0),
            'ai_ready': coaching_stats.get('ollama_used', False),
            'user_id': getattr(self.tracker, 'locked_id', ''),
            'body_visible': (len(latest_keypoints) >= 17 if latest_keypoints else False),
        })
        
        # Update video stream
        if frame is not None:
            overlay_frame = self.draw_overlay(
                frame.copy(),
                exercise=self.current_exercise.value,
                phase=phase,
                rep_count=self.bio.rep_count,
                fps=self.current_fps,
                locked=locked,
                errors=errors,
                angles=angles,
            )
            
            ok, buf = cv2.imencode('.jpg', overlay_frame, 
                                  [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])
            if ok:
                self.web.push_frame(buf.tobytes())
    
    def draw_overlay(self, frame, exercise: str, phase: str, rep_count: int,
                     fps: float, locked: bool, errors: list, angles: dict):
        """Draw overlay information on video frame."""
        h, w = frame.shape[:2]
        
        # Header with exercise info
        cv2.rectangle(frame, (0, 0), (w, 40), (30, 30, 30), -1)
        cv2.putText(frame, f"{exercise.upper()} | {phase.upper()}",
                    (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"REPS: {rep_count}",
                    (w - 130, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        # Footer with status
        cv2.putText(frame, f"{fps:.0f} FPS",
                    (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        
        lock_color = (0, 255, 0) if locked else (0, 165, 255)
        lock_txt = "LOCKED" if locked else "searching..."
        cv2.putText(frame, lock_txt, (w - 150, h - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, lock_color, 1)
        
        # Error display
        for i, err in enumerate(errors[:3]):
            cv2.putText(frame, f"! {err.replace('_', ' ')}", (10, 60 + i * 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        
        # Angle display  
        y = h - 80
        for k, v in list(angles.items())[:4]:
            if isinstance(v, (int, float)):
                cv2.putText(frame, f"{k}: {v:.0f}deg", (10, y),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                y += 16
        
        return frame
    
    def handle_web_commands(self, keypoints=None, frame=None):
        """Process commands from web dashboard."""
        if not self.app_state:
            return
            
        try:
            cmd_data = self.app_state.command_queue.get_nowait()
            cmd = cmd_data.get('cmd', '')
            print(f"🌐 Web command: {cmd}")
            
            if cmd == 'lock':
                self.lock_person(keypoints, frame)
            elif cmd == 'unlock':
                self.unlock_person()
            elif cmd == 'reset':
                self.reset_session()
            elif cmd == 'set_exercise':
                exercise = cmd_data.get('exercise', 'squat')
                self.set_exercise(exercise)
                
        except Exception:
            pass  # Queue empty
    
    def lock_person(self, keypoints=None, frame=None):
        """Lock onto person for tracking."""
        if keypoints:
            self.tracker.lock_person(keypoints, frame)
        else:
            self.tracker.lock_person()
        
        self.bio.reset()
        if self.tts:
            self.tts.speak("Person locked! Let's begin!", True)
        
        print("🔒 Person locked")
    
    def unlock_person(self):
        """Unlock person tracking."""
        self.tracker.unlock()
        
        if self.tts:
            self.tts.speak("Person unlocked!")
        
        # Show analysis if we have reps
        if self.bio.rep_count > 0 and self.gui:
            stats = {
                'rep_count': self.bio.rep_count,
                'exercise': self.current_exercise.value,
                'duration_mins': (time.time() - self.session_start_time) / 60.0
            }
            self.gui.show_screen('analysis')
            self.gui.update_analysis(stats)
            
            # Mark session available for web
            if self.app_state and self.session_tracker:
                self.app_state.update({'last_session_available': True})
        
        print("🔓 Person unlocked")
    
    def reset_session(self):
        """Reset current session."""
        self.bio.reset()
        self.tracker.unlock()
        
        if self.session_tracker:
            self.session_tracker = SessionTracker(exercise=self.current_exercise.value.lower())
        
        self.session_start_time = time.time()
        
        if self.tts:
            self.tts.speak("Session reset!")
        
        if self.gui:
            self.gui.show_screen('qr')
        
        print("🔄 Session reset")
    
    def set_exercise(self, exercise_name: str):
        """Change exercise type."""
        try:
            new_exercise = ExerciseType[exercise_name.upper()]
            self.current_exercise = new_exercise
            self.bio.set_exercise(new_exercise)
            
            if self.session_tracker:
                self.session_tracker = SessionTracker(exercise=exercise_name.lower())
            
            if self.tts:
                self.tts.speak(f"Exercise changed to {exercise_name}!")
            
            print(f"✅ Exercise set to: {exercise_name}")
            
        except KeyError:
            print(f"⚠️ Unknown exercise: {exercise_name}")
    
    def on_person_found(self):
        """Callback when servo finds person during auto-positioning."""
        if self.tts:
            self.tts.speak("Person detected! Ready to start.")
        print("👤 Auto-positioning found person")
    
    # Manual control methods (for GUI buttons)
    def manual_lock(self):
        """Manual lock from GUI."""
        self.lock_person()
    
    def manual_unlock(self):
        """Manual unlock from GUI."""
        self.unlock_person()
    
    def manual_reset(self):
        """Manual reset from GUI."""
        self.reset_session()
    
    def shutdown(self):
        """Shutdown system."""
        print("\n🛑 Shutdown requested...")
        self.running = False
    
    def cleanup(self):
        """Clean shutdown of all components."""
        print("🧹 Cleaning up system components...")
        
        # Finish session tracking
        if self.session_tracker and self.bio.rep_count > 0:
            try:
                session_data = self.session_tracker.finish()
                print("\n" + "=" * 50)
                print(session_data['summary'])
                print("=" * 50)
                
                if self.tts:
                    reps = session_data.get('rep_count', 0)
                    if reps > 0:
                        self.tts.speak(f"Session complete! You did {reps} reps. Great work!", True)
                        time.sleep(3)
            except Exception as e:
                print(f"⚠️ Session finish error: {e}")
        
        # Goodbye message
        if self.tts:
            self.tts.speak("Goodbye!", True)
            time.sleep(2)
        
        # Hardware cleanup
        if self.camera:
            self.camera.release()
        
        if self.servo:
            self.servo.close()
        
        if self.usb_audio:
            self.usb_audio.close()
        
        if self.coach:
            self.coach.close()
        
        if self.tts:
            self.tts.stop()
        
        if self.web:
            self.web.stop()
        
        if self.gui:
            self.gui.close()
        
        print("✅ System shutdown complete")


def main():
    """Main entry point."""
    print("\n" + "=" * 80)
    print("  ROBOT-GYM V3 - COMPLETE HARDWARE INTEGRATION")
    print("  Jetson Nano + USB Audio + TouchScreen + Servo + OAK-D")
    print(f"  Dashboard: {DASHBOARD_URL}")
    print("=" * 80)
    
    # Disable screen saver
    for cmd in [['xset', 's', 'off'], ['xset', '-dpms'], ['xset', 's', 'noblank']]:
        try:
            subprocess.Popen(cmd, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    
    # Initialize system
    system = RobotGymSystem()
    
    # Load configuration
    config_path = os.path.join(_HERE, 'config.yaml')
    config = system.load_config(config_path)
    
    # Initialize hardware
    if not system.initialize_hardware(config):
        print("❌ Hardware initialization failed!")
        return 1
    
    # Initialize GUI
    if not system.initialize_gui(config):
        print("⚠️ GUI initialization failed - continuing without GUI")
    
    # Start web interface
    system.start_web_interface()
    
    # Execute boot sequence
    if not system.start_boot_sequence(config):
        print("❌ Boot sequence failed!")
        return 1
    
    # Start main processing loop
    try:
        system.main_loop()
    except KeyboardInterrupt:
        print("\n❌ Interrupted by user")
    except Exception as e:
        print(f"\n❌ System error: {e}")
    
    return 0


if __name__ == "__main__":
    exit(main())