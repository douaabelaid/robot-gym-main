#!/bin/bash
# ============================================================================
# PULSEAUDIO USB KISONLI CONFIGURATION SCRIPT
# Configures PulseAudio for USB Kisonli speaker with HDMI fallback
# ============================================================================

set -e

echo "🔊 Configuring PulseAudio for USB Kisonli Speaker..."

# Configuration paths
PA_CONFIG_DIR="/home/$USER/.config/pulse"
PA_SYSTEM_CONFIG="/etc/pulse"
UDEV_RULES="/etc/udev/rules.d/99-usb-audio-kisonli.rules"

# Create user pulse config directory
mkdir -p "$PA_CONFIG_DIR"

# ── 1. Create PulseAudio default.pa configuration ──────────────────────────
echo "📝 Creating PulseAudio configuration..."

cat > "$PA_CONFIG_DIR/default.pa" << 'EOF'
#!/usr/bin/pulseaudio -nF
# Robot-Gym PulseAudio Configuration
# USB Kisonli Speaker + HDMI fallback

# Load system modules
.include /etc/pulse/default.pa

# USB Audio preference policy
load-module module-udev-detect
load-module module-detect

# Automatically switch to USB audio when available
load-module module-switch-on-connect

# Set default sample format for quality
default-sample-format = s16le
default-sample-rate = 44100
default-sample-channels = 2

# Resample method for better quality
resample-method = speex-float-1

# Module for automatic device switching based on priority
load-module module-device-manager do_routing=1

# Enable echo cancellation if needed
# load-module module-echo-cancel use_master_format=1 aec_method=webrtc aec_args="analog_gain_control=0 digital_gain_control=1 noise_suppression=1 high_pass_filter=1"
EOF

# ── 2. Create client configuration ──────────────────────────────────────────
echo "📝 Creating client configuration..."

cat > "$PA_CONFIG_DIR/client.conf" << 'EOF'
# Robot-Gym PulseAudio Client Configuration

# Enable automatic spawning
autospawn = yes

# Connection settings
default-server = unix:/run/user/%i/pulse/native

# Default sink preference (will be overridden by device manager)
default-sink = auto

# Enable flat volumes for easier management
flat-volumes = no

# Disable cork requests (prevents audio interruption)
disable-shm = no
EOF

# ── 3. Create udev rule for USB audio hotplug ───────────────────────────────
echo "📝 Creating udev rules for USB audio..."

sudo tee "$UDEV_RULES" > /dev/null << 'EOF'
# Robot-Gym USB Audio Rules
# Auto-configure Kisonli USB speakers

# Kisonli USB Audio devices
SUBSYSTEM=="usb", ATTR{idVendor}=="0d8c", ATTR{idProduct}=="*", TAG+="systemd", ENV{SYSTEMD_WANTS}+="usb-audio-setup@$name.service"

# Generic USB Audio Class devices (fallback)
SUBSYSTEM=="sound", KERNEL=="card*", ATTRS{idVendor}=="0d8c", TAG+="systemd", ENV{SYSTEMD_WANTS}+="pulseaudio-usb-setup.service"

# Set permissions for audio group
KERNEL=="controlC[0-9]*", GROUP="audio", MODE="0664"
EOF

# ── 4. Create USB audio setup service ───────────────────────────────────────
echo "📝 Creating USB audio setup service..."

sudo tee /etc/systemd/system/pulseaudio-usb-setup.service > /dev/null << EOF
[Unit]
Description=USB Audio Setup for Robot-Gym
After=sound.target pulseaudio.service

[Service]
Type=oneshot
User=$USER
Group=audio
ExecStart=/usr/local/bin/setup-usb-audio.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

# ── 5. Create USB audio setup script ────────────────────────────────────────
echo "📝 Creating USB audio setup script..."

sudo tee /usr/local/bin/setup-usb-audio.sh > /dev/null << 'EOF'
#!/bin/bash
# USB Audio Auto-Setup Script

sleep 2  # Wait for device to be ready

# Restart PulseAudio to detect new device
export PULSE_RUNTIME_PATH="/run/user/$(id -u)/pulse"
pulseaudio -k 2>/dev/null || true
sleep 1
pulseaudio --start --daemonize=no --system=false &

sleep 3

# List audio devices
echo "🎧 Available audio devices:" | logger -t usb-audio-setup
pactl list sinks short | logger -t usb-audio-setup

# Set USB device as default if Kisonli found
USB_SINK=$(pactl list sinks | grep -A5 -i "kisonli\|usb.*audio" | grep "Name:" | head -1 | cut -d: -f2 | xargs)

if [ -n "$USB_SINK" ]; then
    echo "🎧 Setting USB Kisonli as default: $USB_SINK" | logger -t usb-audio-setup
    pactl set-default-sink "$USB_SINK"
    pactl set-sink-volume "$USB_SINK" 80%
    pactl suspend-sink "$USB_SINK" 0
else
    echo "⚠️ USB Kisonli not found, using HDMI fallback" | logger -t usb-audio-setup
    HDMI_SINK="alsa_output.platform-70030000.hda.hdmi-stereo"
    pactl set-default-sink "$HDMI_SINK" 2>/dev/null || true
fi
EOF

sudo chmod +x /usr/local/bin/setup-usb-audio.sh

# ── 6. Install dependencies ─────────────────────────────────────────────────
echo "📦 Installing PulseAudio utilities..."

sudo apt update
sudo apt install -y \
    pulseaudio \
    pulseaudio-utils \
    pavucontrol \
    alsa-utils \
    espeak \
    python3-pyudev

# ── 7. Add user to audio group ──────────────────────────────────────────────
echo "👤 Adding user to audio group..."
sudo usermod -a -G audio $USER

# ── 8. Enable and start services ────────────────────────────────────────────
echo "🔧 Enabling services..."
sudo systemctl daemon-reload
sudo systemctl enable pulseaudio-usb-setup.service
sudo udevadm control --reload-rules

# ── 9. Test audio setup ─────────────────────────────────────────────────────
echo "🧪 Testing audio setup..."

# Kill existing PulseAudio
pulseaudio -k 2>/dev/null || true
sleep 1

# Start PulseAudio
pulseaudio --start --daemonize

# Wait for startup
sleep 3

# List devices
echo "📋 Audio devices:"
pactl list sinks short

# Test audio if device available
DEFAULT_SINK=$(pactl get-default-sink)
if [ -n "$DEFAULT_SINK" ]; then
    echo "🔊 Testing audio on: $DEFAULT_SINK"
    echo "Audio test from Robot-Gym setup" | espeak 2>/dev/null || echo "⚠️ espeak test failed"
else
    echo "⚠️ No default sink found"
fi

echo ""
echo "✅ PulseAudio USB configuration complete!"
echo ""
echo "📋 Manual commands for troubleshooting:"
echo "   List sinks:     pactl list sinks short"
echo "   Set USB sink:   pactl set-default-sink <sink_name>"
echo "   Set volume:     pactl set-sink-volume <sink_name> 80%"
echo "   Test audio:     speaker-test -c2 -r44100 -D default"
echo "   Restart PA:     pulseaudio -k && pulseaudio --start"
echo ""
echo "🔄 Please reboot or log out/in for full effect"