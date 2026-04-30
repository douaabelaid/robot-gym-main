"""
BOOT_SEQUENCE.PY - Robot-Gym System Boot Manager
Coordinates hardware initialization, WiFi connection, and audio announcements
Provides status updates to TouchScreen GUI
"""

import os
import subprocess
import time
import threading
import json
from typing import Dict, Callable, Optional


class BootSequenceManager:
    """
    Manages the complete boot sequence for robot-gym system.
    
    Boot Flow:
    1. Hardware Detection (USB audio, servo, camera)
    2. WiFi Connection Check
    3. Audio System Test
    4. Service Status Check  
    5. GUI Initialization
    6. Welcome Message
    """
    
    def __init__(self, config: dict = None, gui_callback: Callable = None, 
                 audio_callback: Callable = None):
        self.config = config or {}
        self.gui_callback = gui_callback  # For GUI status updates
        self.audio_callback = audio_callback  # For speech synthesis
        
        # Boot status tracking
        self.boot_status = {
            'hardware': {},
            'network': False,
            'audio': False,
            'services': {},
            'gui': False,
            'complete': False
        }
        
        # Hardware managers (will be set by main)
        self.camera = None
        self.audio_manager = None
        self.servo = None
        
        # Boot steps configuration
        self.boot_steps = [
            ('audio_detection', 'Detecting audio devices...', self._detect_audio),
            ('camera_init', 'Initializing camera...', self._init_camera),
            ('servo_init', 'Checking servo controller...', self._init_servo),
            ('wifi_check', 'Checking WiFi connection...', self._check_wifi),
            ('audio_test', 'Testing audio system...', self._test_audio),
            ('services_check', 'Checking system services...', self._check_services),
            ('gui_ready', 'Starting interface...', self._init_gui),
            ('welcome', 'System ready!', self._welcome_sequence),
        ]
        
        print("✅ Boot Sequence Manager initialized")
    
    def set_hardware_managers(self, camera=None, audio_manager=None, servo=None):
        """Set hardware manager references."""
        self.camera = camera
        self.audio_manager = audio_manager
        self.servo = servo
    
    def start_boot_sequence(self) -> bool:
        """
        Execute complete boot sequence.
        Returns True if successful, False if critical failure.
        """
        print("\n" + "=" * 60)
        print("  ROBOT-GYM BOOT SEQUENCE")
        print("=" * 60)
        
        start_time = time.time()
        success = True
        
        try:
            for step_id, description, step_func in self.boot_steps:
                self._update_gui(description)
                print(f"🔧 {description}")
                
                try:
                    step_result = step_func()
                    if not step_result and step_id in ['audio_detection', 'camera_init']:
                        # Critical failure
                        print(f"❌ CRITICAL: {step_id} failed")
                        success = False
                        break
                    elif not step_result:
                        # Non-critical failure
                        print(f"⚠️  WARNING: {step_id} failed (continuing)")
                        
                except Exception as e:
                    print(f"❌ {step_id} error: {e}")
                    if step_id in ['audio_detection', 'camera_init']:
                        success = False
                        break
                
                time.sleep(0.5)  # Visual delay for GUI
        
        except KeyboardInterrupt:
            print("\n❌ Boot sequence interrupted")
            success = False
        
        boot_time = time.time() - start_time
        
        if success:
            self.boot_status['complete'] = True
            print(f"\n✅ Boot sequence complete ({boot_time:.1f}s)")
            self._speak("System ready. Hello, let's start!")
            self._update_gui("System Ready", self.boot_status['hardware'])
        else:
            print(f"\n❌ Boot sequence failed ({boot_time:.1f}s)")
            self._speak("System startup failed. Check hardware connections.")
            self._update_gui("Boot Failed - Check Hardware", self.boot_status['hardware'])
        
        print("=" * 60)
        return success
    
    def _detect_audio(self) -> bool:
        """Detect and configure audio devices."""
        try:
            if self.audio_manager:
                # Audio manager handles detection
                detected = self.audio_manager.detect_and_set_audio_device()
                self.boot_status['hardware']['USB Audio'] = self.audio_manager.is_usb_active()
                self.boot_status['hardware']['HDMI Audio'] = not self.audio_manager.is_usb_active()
                self.boot_status['audio'] = detected
                return detected
            else:
                # Manual detection fallback
                return self._detect_audio_fallback()
                
        except Exception as e:
            print(f"Audio detection error: {e}")
            return False
    
    def _detect_audio_fallback(self) -> bool:
        """Fallback audio detection without USBAudioManager."""
        try:
            # Check if PulseAudio is running
            result = subprocess.run(['pactl', 'info'], 
                                  capture_output=True, timeout=5)
            
            if result.returncode == 0:
                self.boot_status['hardware']['Audio System'] = True
                self.boot_status['audio'] = True
                return True
            else:
                self.boot_status['hardware']['Audio System'] = False
                return False
                
        except Exception:
            self.boot_status['hardware']['Audio System'] = False
            return False
    
    def _init_camera(self) -> bool:
        """Initialize camera system."""
        try:
            if self.camera:
                # Camera should already be initialized by main
                test_frame = self.camera.get_frame()
                success = test_frame is not None
            else:
                # Test camera availability
                success = self._test_camera_availability()
            
            self.boot_status['hardware']['Camera'] = success
            return success
            
        except Exception as e:
            print(f"Camera init error: {e}")
            self.boot_status['hardware']['Camera'] = False
            return False
    
    def _test_camera_availability(self) -> bool:
        """Test if camera device is available."""
        try:
            # Check if OAK-D device is connected via USB
            result = subprocess.run(['lsusb'], capture_output=True, text=True, timeout=5)
            
            if result.returncode == 0:
                # Look for OAK-D or generic USB camera
                usb_output = result.stdout.lower()
                if 'luxonis' in usb_output or 'oak-d' in usb_output:
                    return True
                elif 'camera' in usb_output or 'video' in usb_output:
                    return True
            
            # Check /dev/video* devices
            video_devices = [f for f in os.listdir('/dev') if f.startswith('video')]
            return len(video_devices) > 0
            
        except Exception:
            return False
    
    def _init_servo(self) -> bool:
        """Initialize servo controller."""
        try:
            if self.servo and hasattr(self.servo, 'enabled'):
                success = self.servo.enabled
            else:
                # Test I2C bus for PCA9685
                success = self._test_i2c_servo()
            
            self.boot_status['hardware']['Servo'] = success
            return success
            
        except Exception as e:
            print(f"Servo init error: {e}")
            self.boot_status['hardware']['Servo'] = False
            return False
    
    def _test_i2c_servo(self) -> bool:
        """Test I2C bus for servo controller."""
        try:
            # Check if i2c-tools is available and scan for devices
            result = subprocess.run(['i2cdetect', '-y', '1'], 
                                  capture_output=True, text=True, timeout=5)
            
            if result.returncode == 0:
                # Look for PCA9685 default address (0x40)
                return '40' in result.stdout
            return False
            
        except Exception:
            return False
    
    def _check_wifi(self) -> bool:
        """Check WiFi connectivity."""
        try:
            # Test internet connectivity
            result = subprocess.run(['ping', '-c', '1', '-W', '3', '8.8.8.8'], 
                                  capture_output=True, timeout=10)
            
            if result.returncode == 0:
                self.boot_status['network'] = True
                self.boot_status['hardware']['WiFi'] = True
                
                # Get local IP
                ip_result = subprocess.run(['hostname', '-I'], 
                                         capture_output=True, text=True, timeout=3)
                if ip_result.returncode == 0:
                    local_ip = ip_result.stdout.strip().split()[0]
                    print(f"📡 WiFi connected - IP: {local_ip}")
                
                return True
            else:
                self.boot_status['network'] = False  
                self.boot_status['hardware']['WiFi'] = False
                print("⚠️  No internet connection")
                return False
                
        except Exception as e:
            print(f"WiFi check error: {e}")
            self.boot_status['network'] = False
            self.boot_status['hardware']['WiFi'] = False
            return False
    
    def _test_audio(self) -> bool:
        """Test audio system with short beep."""
        try:
            if self.audio_callback:
                # Use TTS system for test
                self._speak("Audio test", priority=True)
                time.sleep(2)  # Wait for speech
                return True
            else:
                # Fallback: generate test tone
                return self._test_audio_fallback()
                
        except Exception as e:
            print(f"Audio test error: {e}")
            return False
    
    def _test_audio_fallback(self) -> bool:
        """Fallback audio test using speaker-test."""
        try:
            # Brief test tone
            result = subprocess.run(['timeout', '1', 'speaker-test', '-t', 'sine', '-f', '800'], 
                                  capture_output=True, timeout=3)
            return True  # If command ran without error
            
        except Exception:
            return False
    
    def _check_services(self) -> bool:
        """Check system service status."""
        services = ['bluetooth.service', 'pulseaudio.service', 'networking.service']
        
        all_good = True
        for service in services:
            try:
                result = subprocess.run(['systemctl', 'is-active', service], 
                                      capture_output=True, text=True, timeout=3)
                
                active = result.stdout.strip() == 'active'
                self.boot_status['services'][service] = active
                
                if not active and service in ['pulseaudio.service']:
                    all_good = False  # Critical service failed
                    
            except Exception:
                self.boot_status['services'][service] = False
        
        return all_good
    
    def _init_gui(self) -> bool:
        """Initialize GUI system."""
        try:
            # GUI should be initialized externally
            # This just marks it as ready
            self.boot_status['gui'] = True
            return True
            
        except Exception as e:
            print(f"GUI init error: {e}")
            self.boot_status['gui'] = False
            return False
    
    def _welcome_sequence(self) -> bool:
        """Final welcome message and system ready state."""
        try:
            # Announce completion
            self._speak("Hello! Let's start your fitness journey.")
            
            # Show system info
            self._show_system_summary()
            
            return True
            
        except Exception as e:
            print(f"Welcome sequence error: {e}")
            return False
    
    def _show_system_summary(self):
        """Display hardware and network summary."""
        print("\n📋 SYSTEM STATUS:")
        
        # Hardware status
        for device, status in self.boot_status['hardware'].items():
            icon = "✅" if status else "❌"
            print(f"   {icon} {device}")
        
        # Network status
        wifi_icon = "✅" if self.boot_status['network'] else "❌"
        print(f"   {wifi_icon} Network")
        
        # Services summary
        active_services = sum(1 for active in self.boot_status['services'].values() if active)
        total_services = len(self.boot_status['services'])
        print(f"   📊 Services: {active_services}/{total_services} active")
    
    def _update_gui(self, message: str, hw_status: dict = None):
        """Send status update to GUI."""
        if self.gui_callback:
            self.gui_callback(message, hw_status or self.boot_status['hardware'])
    
    def _speak(self, text: str, priority: bool = False):
        """Send speech request to TTS system."""
        if self.audio_callback:
            self.audio_callback(text, priority)
    
    def get_boot_status(self) -> dict:
        """Get complete boot status."""
        return self.boot_status.copy()
    
    def is_boot_complete(self) -> bool:
        """Check if boot sequence completed successfully."""
        return self.boot_status['complete']
    
    def get_hardware_summary(self) -> str:
        """Get human-readable hardware summary."""
        hw = self.boot_status['hardware']
        working = [name for name, status in hw.items() if status]
        failing = [name for name, status in hw.items() if not status]
        
        summary = f"Hardware: {len(working)}/{len(hw)} devices ready"
        if failing:
            summary += f" (Issues: {', '.join(failing)})"
        
        return summary


# ── Test function ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    def mock_gui_callback(message, hw_status):
        print(f"GUI Update: {message}")
        for device, status in hw_status.items():
            print(f"  {device}: {'OK' if status else 'FAIL'}")
    
    def mock_audio_callback(text, priority=False):
        priority_text = " [PRIORITY]" if priority else ""
        print(f"TTS: {text}{priority_text}")
    
    # Test boot sequence
    boot_manager = BootSequenceManager(
        config={},
        gui_callback=mock_gui_callback,
        audio_callback=mock_audio_callback
    )
    
    success = boot_manager.start_boot_sequence()
    
    print(f"\nBoot Status: {'SUCCESS' if success else 'FAILED'}")
    print(f"Summary: {boot_manager.get_hardware_summary()}")