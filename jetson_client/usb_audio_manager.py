"""
USB_AUDIO_MANAGER.PY - Kisonli USB Speaker Management
Handles automatic detection and routing of audio to USB Kisonli speaker
Fallback to HDMI if USB not available
"""

import subprocess
import re
import time
import threading

try:
    import pyudev
    _PYUDEV_AVAILABLE = True
except ImportError:
    _PYUDEV_AVAILABLE = False
    print("⚠️ pyudev not available - USB hotplug disabled")


class USBAudioManager:
    """
    Manages USB Kisonli speaker detection and PulseAudio routing.
    
    Features:
    - Auto-detect Kisonli USB speakers
    - Fallback to HDMI if USB unavailable  
    - Volume control and device monitoring
    - Hotplug support with pyudev
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.usb_sink = None
        self.hdmi_sink = self.config.get('hdmi_sink', 'alsa_output.platform-70030000.hda.hdmi-stereo')
        self.current_sink = None
        self.monitoring = False
        self.monitor_thread = None
        
        # Kisonli device patterns (vendor:product IDs)
        self.kisonli_patterns = [
            r'Kisonli',
            r'USB\s+Audio',
            r'0d8c:',  # Common USB audio chip vendor
            r'Speakers',
        ]
        
        self.initialize()
    
    def initialize(self):
        """Initialize audio manager and detect USB speaker."""
        print("🔊 Initializing USB Audio Manager...")
        
        # Detect and set best available audio device
        self.detect_and_set_audio_device()
        
        # Start device monitoring if pyudev available
        if _PYUDEV_AVAILABLE:
            self.start_monitoring()
        
        print(f"✅ Audio Manager ready - using: {self.current_sink or 'None'}")
    
    def detect_and_set_audio_device(self):
        """Detect USB Kisonli speaker or fallback to HDMI."""
        try:
            # Get all PulseAudio sinks
            result = subprocess.run(['pactl', 'list', 'sinks'], 
                                  capture_output=True, text=True, timeout=5)
            
            if result.returncode != 0:
                print("⚠️ PulseAudio not available")
                return False
            
            sinks = self._parse_sinks(result.stdout)
            
            # Look for Kisonli USB speaker first
            for sink in sinks:
                if self._is_kisonli_device(sink):
                    self.usb_sink = sink['name']
                    self._set_default_sink(self.usb_sink)
                    self.current_sink = self.usb_sink
                    print(f"🎧 USB Kisonli speaker detected: {sink['description']}")
                    return True
            
            # Fallback to HDMI
            for sink in sinks:
                if self.hdmi_sink in sink['name']:
                    self._set_default_sink(self.hdmi_sink)
                    self.current_sink = self.hdmi_sink
                    print(f"🖥️ Using HDMI audio fallback: {sink['description']}")
                    return True
                    
            print("⚠️ No suitable audio device found")
            return False
            
        except Exception as e:
            print(f"⚠️ Audio detection failed: {e}")
            return False
    
    def _parse_sinks(self, pactl_output):
        """Parse pactl list sinks output into structured data."""
        sinks = []
        current_sink = {}
        
        for line in pactl_output.split('\n'):
            line = line.strip()
            
            if line.startswith('Sink #'):
                if current_sink:
                    sinks.append(current_sink)
                current_sink = {'name': '', 'description': '', 'state': ''}
                
            elif line.startswith('Name:'):
                current_sink['name'] = line.split(':', 1)[1].strip()
                
            elif line.startswith('Description:'):
                current_sink['description'] = line.split(':', 1)[1].strip()
                
            elif line.startswith('State:'):
                current_sink['state'] = line.split(':', 1)[1].strip()
        
        if current_sink:
            sinks.append(current_sink)
            
        return sinks
    
    def _is_kisonli_device(self, sink):
        """Check if sink matches Kisonli USB speaker patterns."""
        text = f"{sink['name']} {sink['description']}".lower()
        
        for pattern in self.kisonli_patterns:
            if re.search(pattern.lower(), text):
                return True
        return False
    
    def _set_default_sink(self, sink_name):
        """Set PulseAudio default sink and wake device."""
        try:
            # Set default sink
            subprocess.run(['pactl', 'set-default-sink', sink_name],
                         capture_output=True, timeout=3)
            
            # Wake sink (prevents audio cutoff)
            subprocess.run(['pactl', 'suspend-sink', sink_name, '0'],
                         capture_output=True, timeout=3)
            
            # Set volume to reasonable level
            subprocess.run(['pactl', 'set-sink-volume', sink_name, '80%'],
                         capture_output=True, timeout=3)
            
            print(f"🔊 Audio sink set: {sink_name}")
            
        except Exception as e:
            print(f"⚠️ Failed to set audio sink: {e}")
    
    def get_current_sink(self):
        """Get currently active audio sink."""
        return self.current_sink
    
    def is_usb_active(self):
        """Check if USB Kisonli speaker is active."""
        return self.current_sink == self.usb_sink
    
    def set_volume(self, volume_percent):
        """Set volume on current sink (0-100%)."""
        if not self.current_sink:
            return
            
        try:
            subprocess.run(['pactl', 'set-sink-volume', self.current_sink, f'{volume_percent}%'],
                         capture_output=True, timeout=3)
        except Exception as e:
            print(f"⚠️ Volume set failed: {e}")
    
    def start_monitoring(self):
        """Start USB device monitoring thread."""
        if not _PYUDEV_AVAILABLE or self.monitoring:
            return
            
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_usb_devices, daemon=True)
        self.monitor_thread.start()
        print("👁️ USB audio monitoring started")
    
    def _monitor_usb_devices(self):
        """Monitor USB device changes and re-detect audio."""
        try:
            context = pyudev.Context()
            monitor = pyudev.Monitor.from_netlink(context)
            monitor.filter_by(subsystem='usb')
            
            for device in iter(monitor.poll, None):
                if not self.monitoring:
                    break
                    
                if device.action in ['add', 'remove']:
                    # Small delay to let system register device
                    time.sleep(2)
                    print(f"🔌 USB device {device.action}: re-detecting audio...")
                    self.detect_and_set_audio_device()
                    
        except Exception as e:
            print(f"⚠️ USB monitoring error: {e}")
    
    def stop_monitoring(self):
        """Stop USB device monitoring."""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2)
        print("✅ USB audio monitoring stopped")
    
    def close(self):
        """Clean shutdown."""
        self.stop_monitoring()
        print("✅ USB Audio Manager closed")


# ── Test function ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import time
    
    # Test USB audio detection
    audio_mgr = USBAudioManager()
    
    print(f"\nCurrent sink: {audio_mgr.get_current_sink()}")
    print(f"USB active: {audio_mgr.is_usb_active()}")
    
    # Test volume control
    audio_mgr.set_volume(75)
    
    # Monitor for 30 seconds if pyudev available
    if _PYUDEV_AVAILABLE:
        print("\nMonitoring USB changes for 30s (plug/unplug USB speaker)...")
        time.sleep(30)
    
    audio_mgr.close()