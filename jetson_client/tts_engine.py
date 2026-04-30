"""
TTS_ENGINE.PY - Text To Speech Engine
Jetson Nano: espeak → PulseAudio → USB Kisonli Speaker (fallback to HDMI)
PC: Windows SAPI via PowerShell
"""

import platform
import threading
import queue
import time
import subprocess

# USB Audio Manager integration
try:
    from usb_audio_manager import USBAudioManager
    _USB_AUDIO_AVAILABLE = True
except ImportError:
    _USB_AUDIO_AVAILABLE = False
    print("⚠️ USB Audio Manager not available")


class TTSEngine:
    """
    Text-to-Speech engine with platform-specific audio routing.
    
    Jetson Nano (aarch64):
    - Uses espeak (lightweight, ARM-native)
    - Routes through PulseAudio → USB Kisonli Speaker
    - Fallback to HDMI if USB unavailable
    - Wakes audio sink before speech
    - Adds silence padding to prevent audio cutoff
    
    PC (Windows):
    - Uses SAPI via PowerShell (stable, no freeze)
    - Male voice: Microsoft David Desktop
    """
    
    def __init__(self, config: dict = None, usb_audio_manager=None):
        self.config = config or {}
        self.is_jetson = platform.machine() == 'aarch64'
        self._backend = None
        self.usb_audio_manager = usb_audio_manager
        
        # Audio sinks
        self.hdmi_sink = self.config.get('hdmi_sink', 'alsa_output.platform-70030000.hda.hdmi-stereo')
        self.current_sink = None
        
        self.tts_queue = queue.Queue(maxsize=3)
        self.running = False
        self._thread = None
        self._is_speaking = False
        self.initialize()
    
    def initialize(self):
        """Initialize TTS backend and start worker thread."""
        try:
            if self.is_jetson:
                self._init_espeak()
            else:
                self._init_sapi()
        except Exception as e:
            print(f"⚠️  TTS init warning: {e} — TTS disabled")
            self._backend = None
        
        self.running = True
        self._thread = threading.Thread(target=self._speaker_loop, daemon=True)
        self._thread.start()
        print(f"✅ TTSEngine started ({self._backend or 'disabled'})")
    
    def _init_sapi(self):
        """Initialize Windows SAPI via PowerShell."""
        result = subprocess.run(
            ['powershell', '-Command',
             'Add-Type -AssemblyName System.Speech; '
             '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
             '$s.Volume = 100'],
            capture_output=True, timeout=5
        )
        if result.returncode != 0:
            raise RuntimeError("Windows SAPI not available")
        self._backend = 'sapi'
        print("🔊 TTS: Windows SAPI — en-US male voice")
    
    def _init_espeak(self):
        """Initialize espeak for Jetson Nano with USB audio support."""
        result = subprocess.run(['espeak', '--version'], capture_output=True)
        if result.returncode != 0:
            raise RuntimeError("espeak not found. Run: sudo apt install espeak")
        
        # Determine audio sink (USB first, HDMI fallback)
        if self.usb_audio_manager:
            self.current_sink = self.usb_audio_manager.get_current_sink()
            if self.usb_audio_manager.is_usb_active():
                print(f"🎧 TTS: espeak → USB Kisonli Speaker ({self.current_sink})")
            else:
                print(f"🖥️ TTS: espeak → HDMI fallback ({self.current_sink})")
        else:
            # Manual fallback to HDMI
            self.current_sink = self.hdmi_sink
            try:
                subprocess.run(['pactl', 'set-default-sink', self.hdmi_sink],
                             capture_output=True, timeout=2)
            except Exception:
                pass
            print(f"🖥️ TTS: espeak → HDMI ({self.hdmi_sink})")
        
        self._backend = 'espeak'
    
    def _speaker_loop(self):
        """Background thread that processes TTS queue."""
        while self.running:
            try:
                text = self.tts_queue.get(timeout=0.5)
                self._is_speaking = True
                try:
                    self._speak_now(text)
                except Exception as e:
                    print(f"⚠️  TTS speaker error: {e}")
                finally:
                    self._is_speaking = False
                self.tts_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                print(f"⚠️  TTS loop error: {e}")
                self._is_speaking = False
    
    def _speak_now(self, text: str):
        """Execute speech synthesis (blocking)."""
        try:
            if self._backend == 'sapi':
                # Windows SAPI via PowerShell
                safe_text = text.replace("'", " ").replace('"', ' ')
                ps_script = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "$s.Rate = 0; "
                    "$s.Volume = 100; "
                    "$s.SelectVoice('Microsoft David Desktop'); "
                    f"$s.Speak('{safe_text}')"
                )
                subprocess.run(['powershell', '-Command', ps_script],
                             capture_output=True, timeout=20)
            
            elif self._backend == 'espeak':
                # Jetson Nano: espeak → PulseAudio → USB/HDMI
                
                # Update sink if USB audio manager available
                if self.usb_audio_manager:
                    self.current_sink = self.usb_audio_manager.get_current_sink()
                
                # Wake audio sink first (prevent audio cutoff)
                if self.current_sink:
                    subprocess.run(['pactl', 'suspend-sink', self.current_sink, '0'],
                                 capture_output=True, timeout=1)
                
                # Add leading silence so sink wakes before speech
                padded_text = f",,, {text}"
                
                # Speak through current sink (USB or HDMI)
                sink_to_use = self.current_sink or self.hdmi_sink
                subprocess.run(
                    ['bash', '-c',
                     f'PULSE_SINK={sink_to_use} espeak -v en+m3 -s 140 -a 180 "{padded_text}"'],
                    capture_output=True, timeout=15
                )
        
        except subprocess.TimeoutExpired:
            print("⚠️  TTS timeout — skipping")
        except Exception as e:
            if 'Cannot allocate memory' not in str(e):
                print(f"⚠️  TTS speak error: {e}")
    
    def speak(self, text: str, priority: bool = False):
        """
        Queue text for speech synthesis.
        
        Args:
            text: Text to speak
            priority: If True, clear queue and speak immediately
        """
        if not text or self._backend is None:
            return
        
        if priority:
            # Clear queue and add priority message
            while not self.tts_queue.empty():
                try:
                    self.tts_queue.get_nowait()
                except queue.Empty:
                    break
        
        try:
            self.tts_queue.put_nowait(text)
        except queue.Full:
            pass  # Silently drop if queue full
    
    def is_speaking(self) -> bool:
        """Returns True if currently speaking or queue has pending messages."""
        return self._is_speaking or not self.tts_queue.empty()
    
    def stop(self):
        """Stop TTS engine and worker thread."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)
        print("✅ TTSEngine stopped")