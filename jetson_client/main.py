"""
MAIN.PY - FITNESS COACH V2 - Jetson Client (STANDALONE)
Audio : HDMI speaker via espeak (PulseAudio routing)
Display: HDMI screen via cv2.imshow (fullscreen)
No LCD, no Bluetooth, no PC server
"""

import cv2
import time
import yaml
import os
import sys
import threading
import numpy as np
import qrcode
import subprocess

# ── Path setup ──────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

# ── Core modules (from root directory) ──────────────────────────────────────
try:
    from biomechanics import BiomechanicsAnalyzer, ExerciseType
    from tts_engine import TTSEngine
    from coaching_engine import CoachingEngine
except ImportError as e:
    print(f"❌ Failed to import root modules: {e}")
    sys.exit(1)

# ── Constants ───────────────────────────────────────────────────────────────
COLOR_GREEN  = (0, 255, 0)
COLOR_RED    = (0, 0, 255)
COLOR_CYAN   = (0, 255, 255)
COLOR_ORANGE = (0, 165, 255)
COLOR_YELLOW = (0, 255, 255)
COLOR_WHITE  = (255, 255, 255)
COLOR_DARK   = (30, 30, 30)

JETSON_IP      = "10.37.139.83"  # ← IP mise à jour depuis hostname -I
STREAM_QUALITY = 60
DASHBOARD_URL  = f"http://{JETSON_IP}:8080"
HDMI_SINK      = "alsa_output.platform-70030000.hda.hdmi-stereo"

# ── Global screens ──────────────────────────────────────────────────────────
_qr_screen    = None
_hello_screen = None

# ── TTS lock ────────────────────────────────────────────────────────────────
_tts_lock     = threading.Lock()
_last_spoken  = ""
_last_speak_t = 0.0


# ── TTS via espeak → HDMI (memory-safe version) ───────────────────────────
def speak(text: str, force: bool = False):
    """Speak text through HDMI speaker — memory-safe, non-blocking, dedup."""
    global _last_spoken, _last_speak_t
    now = time.time()
    with _tts_lock:
        if not force and text == _last_spoken and now - _last_speak_t < 4.0:
            return
        _last_spoken  = text
        _last_speak_t = now
    print(f"🔊 TTS: {text}")
    try:
        # Use os.system() instead of subprocess.Popen() to avoid memory leaks
        cmd = f'pactl suspend-sink {HDMI_SINK} 0 2>/dev/null; PULSE_SINK={HDMI_SINK} espeak -v en+m3 -s 140 -a 180 ",,, {text}" 2>/dev/null &'
        os.system(cmd)
    except Exception as e:
        print(f"⚠️  TTS error: {e}")


# ── Optional web interface ──────────────────────────────────────────────────
try:
    from web_interface import WebInterface, AppState
    _WEB_AVAILABLE = True
except ImportError:
    _WEB_AVAILABLE = False

# ── Session tracker ─────────────────────────────────────────────────────────
try:
    from session_tracker import SessionTracker
    _TRACKER_AVAILABLE = True
except ImportError:
    _TRACKER_AVAILABLE = False
    print("⚠️  session_tracker not found - progress tracking disabled")

# ── Jetson-specific modules (from jetson_client directory) ──────────────────
from camera_capture  import CameraCapture
from pose_estimator  import PoseEstimator
from person_tracker  import PersonTracker

# ── Optional servo ──────────────────────────────────────────────────────────
try:
    from servo_controller import ServoController
    _SERVO_AVAILABLE = True
except ImportError:
    _SERVO_AVAILABLE = False


# ── Hello screen (shown at boot before camera loads) ────────────────────────
def generate_hello_screen(width=1280, height=720):
    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

    cv2.putText(screen, "Hello!",
                (width // 2 - 210, height // 2 - 70),
                cv2.FONT_HERSHEY_SIMPLEX, 4.2, COLOR_CYAN, 9)

    cv2.putText(screen, "Scan me to start your session",
                (width // 2 - 370, height // 2 + 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1.4, COLOR_WHITE, 3)

    cv2.putText(screen, "Loading system, please wait...",
                (width // 2 - 290, height // 2 + 115),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_YELLOW, 2)

    cv2.putText(screen, DASHBOARD_URL,
                (width // 2 - 240, height - 35),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (60, 100, 140), 2)
    return screen


# ── QR screen for HDMI ──────────────────────────────────────────────────────
def generate_qr_screen(url: str, width=1280, height=720):
    try:
        # Larger QR code with higher resolution
        qr = qrcode.QRCode(box_size=12, border=2)  # Increased from box_size=9
        qr.add_data(url)
        qr.make(fit=True)
        qr_pil = qr.make_image(fill_color="black", back_color="white")
        qr_np  = cv2.cvtColor(
            np.array(qr_pil.convert('RGB')), cv2.COLOR_RGB2BGR)
        qr_np  = cv2.resize(qr_np, (480, 480))  # Increased from 380x380
    except Exception as e:
        print(f"⚠️  QR generation failed: {e}")
        qr_np = np.ones((480, 480, 3), dtype=np.uint8) * 200

    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

    # Header with larger text
    cv2.rectangle(screen, (0, 0), (width, 120), (20, 35, 55), -1)
    cv2.putText(screen, "🤖 FITNESS COACH - SCAN QR CODE 📱",
                (width // 2 - 420, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 1.8, COLOR_CYAN, 4)
    cv2.line(screen, (0, 120), (width, 120), (40, 80, 120), 3)

    # Larger QR code positioning
    x_off = (width  - 480) // 2
    y_off = 140
    cv2.rectangle(screen,
                  (x_off - 20, y_off - 20),
                  (x_off + 500, y_off + 500),
                  COLOR_WHITE, -1)
    # Add green border around QR code for visibility
    cv2.rectangle(screen,
                  (x_off - 25, y_off - 25),
                  (x_off + 505, y_off + 505),
                  COLOR_GREEN, 5)
    screen[y_off:y_off + 480, x_off:x_off + 480] = qr_np

    # URL with larger, more visible text
    cv2.putText(screen, f"📱 {url}",
                (width // 2 - 280, y_off + 540),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, COLOR_YELLOW, 3)

    # Instructions section
    cv2.rectangle(screen, (0, height - 120), (width, height), (0, 50, 0), -1)
    cv2.putText(screen,
                "1️⃣  Scan QR code with your phone camera",
                (width // 2 - 350, height - 85),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    cv2.putText(screen,
                "2️⃣  Open the fitness coach dashboard",
                (width // 2 - 350, height - 55),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    cv2.putText(screen,
                "3️⃣  Click 'Start Session' to begin workout",
                (width // 2 - 350, height - 25),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    return screen


# ── Exercise screen for HDMI (no camera feed) ───────────────────────────────
def draw_exercise_screen(exercise: str, phase: str, rep_count: int,
                         errors: list, fps: float,
                         width=1280, height=720):
    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

    cv2.rectangle(screen, (0, 0), (width, 95), (20, 40, 60), -1)
    cv2.putText(screen, exercise.upper(),
                (width // 2 - 220, 72),
                cv2.FONT_HERSHEY_SIMPLEX, 2.8, COLOR_CYAN, 6)
    cv2.line(screen, (0, 95), (width, 95), (40, 80, 120), 3)

    rep_str = str(rep_count)
    (tw, _), _ = cv2.getTextSize(rep_str, cv2.FONT_HERSHEY_SIMPLEX, 14, 28)
    rep_x = max((width - tw) // 2, 0)
    cv2.putText(screen, rep_str,
                (rep_x + 6, height // 2 + 100),
                cv2.FONT_HERSHEY_SIMPLEX, 14, (0, 80, 0), 28)
    cv2.putText(screen, rep_str,
                (rep_x, height // 2 + 94),
                cv2.FONT_HERSHEY_SIMPLEX, 14, COLOR_GREEN, 28)
    cv2.putText(screen, "REPETITIONS",
                (width // 2 - 185, height // 2 + 170),
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (100, 220, 100), 3)

    phase_color = (COLOR_GREEN
                   if phase.lower() in ['top', 'ascending']
                   else COLOR_ORANGE)
    phase_bg    = (0, 60, 0) if phase.lower() in ['top', 'ascending'] else (0, 50, 80)
    ph_text     = f"  {phase.upper()}  "
    (pw, _), _  = cv2.getTextSize(ph_text, cv2.FONT_HERSHEY_SIMPLEX, 1.1, 2)
    px = (width - pw) // 2
    cv2.rectangle(screen, (px - 10, height - 205),
                  (px + pw + 10, height - 158), phase_bg, -1)
    cv2.rectangle(screen, (px - 10, height - 205),
                  (px + pw + 10, height - 158), phase_color, 2)
    cv2.putText(screen, ph_text,
                (px, height - 168),
                cv2.FONT_HERSHEY_SIMPLEX, 1.1, phase_color, 2)

    if errors:
        cv2.rectangle(screen,
                      (0, height - 120), (width, height - 60),
                      (100, 0, 0), -1)
        err_txt = "  |  ".join(
            e.replace('_', ' ').upper() for e in errors[:3])
        cv2.putText(screen, f"!  {err_txt}",
                    (20, height - 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_WHITE, 2)

    cv2.rectangle(screen, (0, height - 45), (width, height), (15, 15, 20), -1)
    cv2.putText(screen,
                "U = unlock    R = reset    Q = quit    1 = squat    2 = pushup",
                (width // 2 - 390, height - 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 100), 1)
    cv2.putText(screen, f"FPS: {fps:.0f}",
                (10, height - 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 60, 80), 1)

    cv2.putText(screen, DASHBOARD_URL,
                (width - 370, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (60, 100, 140), 1)

    return screen


# ── Config loader ───────────────────────────────────────────────────────────
def load_config(path: str) -> dict:
    try:
        with open(path, 'r') as f:
            cfg = yaml.safe_load(f) or {}
        print(f"✅ Config loaded: {path}")
        return cfg
    except FileNotFoundError:
        print(f"⚠️  Config not found at {path}, using defaults.")
        return {}
    except Exception as e:
        print(f"⚠️  Config load error: {e}")
        return {}


# ── Overlay drawing (for web stream only) ───────────────────────────────────
def draw_overlay(frame, exercise: str, phase: str, rep_count: int,
                 fps: float, locked: bool, errors: list, angles: dict):
    h, w = frame.shape[:2]

    cv2.rectangle(frame, (0, 0), (w, 40), COLOR_DARK, -1)
    cv2.putText(frame, f"{exercise.upper()}  |  {phase.upper()}",
                (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_WHITE, 2)
    cv2.putText(frame, f"REPS: {rep_count}",
                (w - 130, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_GREEN, 2)
    cv2.putText(frame, f"{fps:.0f} FPS",
                (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_CYAN, 1)

    lock_color = COLOR_GREEN if locked else COLOR_ORANGE
    lock_txt   = "LOCKED" if locked else "searching..."
    cv2.putText(frame, lock_txt,
                (w - 150, h - 10), cv2.FONT_HERSHEY_SIMPLEX,
                0.4, lock_color, 1)

    for i, err in enumerate(errors[:3]):
        cv2.putText(frame, f"! {err.replace('_', ' ')}",
                    (10, 60 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_RED, 1)

    y = h - 80
    for k, v in list(angles.items())[:4]:
        if isinstance(v, (int, float)):
            cv2.putText(frame, f"{k}: {v:.0f}deg",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                        0.4, COLOR_YELLOW, 1)
            y += 16

    return frame


# ── Handle web commands ─────────────────────────────────────────────────────
def handle_web_commands(app_state, coach, bio, tracker,
                        current_exercise_ref: list,
                        session_tracker_ref: list,
                        keypoints=None, frame=None):
    if not app_state or not app_state.command_queue:
        return
    try:
        cmd_data = app_state.command_queue.get_nowait()
        cmd = cmd_data.get('cmd', '')
        print(f"🌐 Web command: {cmd}")

        if cmd == 'lock':
            if keypoints:
                tracker.lock_person(keypoints, frame)
            else:
                tracker.lock_person()
            bio.reset()
            speak("Person locked! Lets begin!", force=True)

        elif cmd == 'unlock':
            tracker.unlock()
            speak("Person unlocked!")
            
            if app_state and _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                if bio.rep_count > 0:
                    app_state.update({'last_session_available': True})

        elif cmd == 'reset':
            bio.reset()
            tracker.unlock()
            if _TRACKER_AVAILABLE:
                session_tracker_ref[0] = SessionTracker(
                    exercise=current_exercise_ref[0].value)
            speak("Session reset!")

        elif cmd == 'set_exercise':
            ex = cmd_data.get('exercise', 'squat')
            try:
                new_ex = ExerciseType[ex.upper()]
                current_exercise_ref[0] = new_ex
                bio.set_exercise(new_ex)
                if _TRACKER_AVAILABLE:
                    session_tracker_ref[0] = SessionTracker(
                        exercise=ex.lower())
                speak(f"Exercise changed to {ex}!")
                print(f"✅ Exercise set to: {ex}")
            except KeyError:
                print(f"⚠️  Unknown exercise: {ex}")

    except Exception:
        pass


# ── Main ────────────────────────────────────────────────────────────────────
def main():
    global _qr_screen, _hello_screen

    print("=" * 60)
    print("  FITNESS COACH V2 - JETSON STANDALONE")
    print(f"  Dashboard : {DASHBOARD_URL}")
    print("=" * 60)

    for cmd in [['xset', 's', 'off'],
                ['xset', '-dpms'],
                ['xset', 's', 'noblank']]:
        try:
            subprocess.Popen(cmd, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    try:
        subprocess.Popen(
            ['pactl', 'set-default-sink', HDMI_SINK],
            stderr=subprocess.DEVNULL)
        subprocess.Popen(
            ['pactl', 'suspend-sink', HDMI_SINK, '0'],
            stderr=subprocess.DEVNULL)
    except Exception:
        pass

    config_path = os.path.join(_HERE, 'config.yaml')
    cfg = load_config(config_path)

    _hello_screen = generate_hello_screen()
    _qr_screen    = generate_qr_screen(DASHBOARD_URL)

    cv2.namedWindow("FC", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("FC", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.moveWindow("FC", 0, 0)
    cv2.imshow("FC", _hello_screen)
    cv2.waitKey(1)

    speak("Hello! Scan me to start your session.", force=True)

    web       = None
    app_state = None
    if _WEB_AVAILABLE:
        try:
            app_state = AppState()
            web_cfg   = cfg.get('web', {})
            web_cfg['host'] = '0.0.0.0'
            web_cfg['port'] = 8080
            web = WebInterface(app_state, web_cfg)
            web.start()
            print(f"📱 Web Dashboard : {DASHBOARD_URL}")
            print(f"📈 History page  : {DASHBOARD_URL}/history")
            print(f"📊 Analysis page : {DASHBOARD_URL}/analysis")
            print(f"📷 QR code image : {DASHBOARD_URL}/qr")
        except Exception as e:
            print(f"⚠️  Web interface failed: {e}")

    cv2.imshow("FC", _qr_screen)
    cv2.waitKey(1)
    print(f"📱 QR points to  : {DASHBOARD_URL}")

    print("Loading camera and AI model...")
    camera  = CameraCapture(cfg.get('camera', {}))
    pose    = PoseEstimator(cfg.get('pose', {}))
    bio     = BiomechanicsAnalyzer(cfg.get('biomechanics', {}))
    tts     = TTSEngine(cfg.get('tts', {}))
    coach   = CoachingEngine(tts, cfg.get('coaching', {}))
    tracker = PersonTracker()
    bio.set_exercise(ExerciseType.SQUAT)

    session_tracker_ref = [None]
    if _TRACKER_AVAILABLE:
        session_tracker_ref[0] = SessionTracker(exercise='squat')
        print("✅ Session tracker ready")

    servo = None
    if _SERVO_AVAILABLE:
        try:
            servo = ServoController(cfg.get('servo', {}))
            print("✅ Servo controller ready")
        except Exception as e:
            print(f"⚠️  Servo init failed: {e}")

    current_exercise_ref = [ExerciseType.SQUAT]
    session_start_time   = time.time()
    fps_start            = time.time()
    fps_count            = 0
    current_fps          = 0.0
    frame_count          = 0
    latest_keypoints     = [None]
    latest_frame         = [None]

    speak("System ready. Scan the QR code and click lock to begin.", force=True)

    print("\n✅ System ready!")
    print("   L = lock | U = unlock | R = reset | 1 = squat | 2 = pushup | Q = quit\n")

    try:
        while True:
            frame = camera.get_frame()
            if frame is None:
                time.sleep(0.01)
                continue

            frame_count += 1
            fps_count   += 1
            if fps_count % 30 == 0:
                current_fps = 30 / (time.time() - fps_start)
                fps_start   = time.time()

            keypoints, frame_with_pose = pose.process_frame(frame)
            latest_keypoints[0] = keypoints
            latest_frame[0]     = frame
            locked = tracker.update(keypoints, frame_with_pose)

            if locked and keypoints:
                result = bio.analyze(keypoints)
                phase  = result.get('phase', 'idle')
                if hasattr(phase, 'value'):
                    phase = phase.value
                errors = result.get('errors', [])
                angles = result.get('angles', {})

                coach.process(
                    exercise  = current_exercise_ref[0].value,
                    errors    = errors,
                    angles    = angles,
                    rep_count = bio.rep_count
                )
                if bio.rep_count > 0:
                    coach.announce_rep(bio.rep_count,
                                       current_exercise_ref[0].value)

                if _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                    session_tracker_ref[0].update(bio.rep_count, errors, angles)
                    session_tracker_ref[0].user_id = getattr(
                        tracker, 'locked_id', '')
            else:
                phase, errors, angles = "idle", [], {}

            if servo and locked and keypoints:
                servo.track_person(keypoints, frame.shape)

            if app_state:
                coaching_stats = coach.get_stats()
                app_state.update({
                    'rep_count':       bio.rep_count,
                    'exercise':        current_exercise_ref[0].value,
                    'phase':           phase,
                    'errors':          errors,
                    'angles':          angles,
                    'fps':             current_fps,
                    'locked':          locked,
                    'session_secs':    int(time.time() - session_start_time),
                    'total_feedbacks': coaching_stats.get('total_feedbacks', 0),
                    'ai_ready':        coaching_stats.get('ollama_used', False),
                    'user_id':         getattr(tracker, 'locked_id', ''),
                    'body_visible':    (len(keypoints) >= 17
                                        if keypoints else False),
                })

            handle_web_commands(
                app_state, coach, bio, tracker,
                current_exercise_ref, session_tracker_ref,
                keypoints = latest_keypoints[0],
                frame     = latest_frame[0],
            )

            web_frame = draw_overlay(
                frame_with_pose.copy()
                if frame_with_pose is not None else frame.copy(),
                exercise  = current_exercise_ref[0].value,
                phase     = phase,
                rep_count = bio.rep_count,
                fps       = current_fps,
                locked    = locked,
                errors    = errors,
                angles    = angles,
            )

            if web and app_state:
                ok, buf = cv2.imencode(
                    '.jpg', web_frame,
                    [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])
                if ok:
                    web.push_frame(buf.tobytes())

            if locked:
                hdmi = draw_exercise_screen(
                    exercise  = current_exercise_ref[0].value,
                    phase     = phase,
                    rep_count = bio.rep_count,
                    errors    = errors,
                    fps       = current_fps,
                )
            else:
                hdmi = _qr_screen.copy()

            cv2.imshow("FC", hdmi)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('l'):
                if keypoints:
                    tracker.lock_person(keypoints, frame)
                else:
                    tracker.lock_person()
                bio.reset()
                speak("Person locked!", force=True)
            elif key == ord('u'):
                tracker.unlock()
                speak("Person unlocked!")
                if app_state and _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                    if bio.rep_count > 0:
                        app_state.update({'last_session_available': True})
            elif key == ord('r'):
                bio.reset()
                tracker.unlock()
                if _TRACKER_AVAILABLE:
                    session_tracker_ref[0] = SessionTracker(
                        exercise=current_exercise_ref[0].value)
                speak("Session reset!")
            elif key == ord('1'):
                current_exercise_ref[0] = ExerciseType.SQUAT
                bio.set_exercise(ExerciseType.SQUAT)
                speak("Switching to squat.")
            elif key == ord('2'):
                current_exercise_ref[0] = ExerciseType.PUSHUP
                bio.set_exercise(ExerciseType.PUSHUP)
                speak("Switching to pushup.")

    except KeyboardInterrupt:
        print("\nInterrupted by user")

    finally:
        print("\nCleaning up...")

        if _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
            try:
                session_data = session_tracker_ref[0].finish()
                reps = session_data.get('rep_count', 0)
                print("\n" + "=" * 50)
                print(session_data['summary'])
                print("=" * 50 + "\n")
                if reps > 0:
                    speak(f"Session complete! You did {reps} reps. Great work!",
                          force=True)
                    time.sleep(3)
                else:
                    print("ℹ️  No reps recorded - skipping voice summary.")
            except Exception as e:
                print(f"⚠️  Summary error: {e}")

        speak("Goodbye!", force=True)
        time.sleep(2)

        camera.release()
        if web:
            web.stop()
        if servo:
            servo.close()
        coach.close()
        cv2.destroyAllWindows()
        print("✅ Shutdown complete")


if __name__ == "__main__":
    main()