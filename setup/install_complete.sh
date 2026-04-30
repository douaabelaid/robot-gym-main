#!/bin/bash
# ============================================================================
# ROBOT-GYM COMPLETE INSTALLATION SCRIPT
# Jetson Nano 4GB + USB Kisonli + TouchScreen + Servo Integration
# ============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   print_error "This script should not be run as root"
   exit 1
fi

# Configuration
INSTALL_DIR="/home/$USER/robot-gym"
SERVICE_NAME="robot-gym"
PYTHON_VENV="$INSTALL_DIR/venv"

print_status "Starting Robot-Gym Complete Installation..."
echo "=============================================="
echo "Target Directory: $INSTALL_DIR"
echo "User: $USER"
echo "Service: $SERVICE_NAME"
echo "=============================================="

# ── 1. System Updates and Dependencies ──────────────────────────────────────
print_status "Updating system and installing dependencies..."

sudo apt update
sudo apt install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-dev \
    git \
    cmake \
    build-essential \
    pkg-config \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev \
    libv4l-dev \
    libxvidcore-dev \
    libx264-dev \
    libgtk-3-dev \
    libatlas-base-dev \
    gfortran \
    espeak \
    pulseaudio \
    pulseaudio-utils \
    pavucontrol \
    alsa-utils \
    i2c-tools \
    python3-pyudev \
    python3-tk \
    xorg \
    xinit \
    x11-xserver-utils \
    lightdm

print_success "System dependencies installed"

# ── 2. I2C and Hardware Setup ───────────────────────────────────────────────
print_status "Configuring I2C for servo controller..."

# Enable I2C in boot config
if ! grep -q "dtparam=i2c_arm=on" /boot/config.txt; then
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/config.txt
fi

# Load I2C modules
echo "i2c-dev" | sudo tee -a /etc/modules
echo "i2c-bcm2708" | sudo tee -a /etc/modules

# Add user to i2c group
sudo usermod -a -G i2c,gpio,audio,video $USER

print_success "I2C configured"

# ── 3. Create Installation Directory ────────────────────────────────────────
print_status "Creating installation directory..."

# Create directories
mkdir -p "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR/logs"
mkdir -p "$INSTALL_DIR/config"

# Copy project files (assuming we're in the project directory)
if [ -d "jetson_client" ]; then
    cp -r jetson_client "$INSTALL_DIR/"
    cp -r config "$INSTALL_DIR/"
    cp -r setup "$INSTALL_DIR/"
    print_success "Project files copied"
else
    print_error "jetson_client directory not found. Please run from project root."
    exit 1
fi

print_success "Installation directory created"

# ── 4. Python Virtual Environment ───────────────────────────────────────────
print_status "Setting up Python virtual environment..."

python3 -m venv "$PYTHON_VENV"
source "$PYTHON_VENV/bin/activate"

# Upgrade pip
pip install --upgrade pip setuptools wheel

# Install Python dependencies
cat > "$INSTALL_DIR/requirements.txt" << 'EOF'
# Core ML/CV libraries
torch>=1.11.0
torchvision>=0.12.0
opencv-python>=4.5.0
numpy>=1.21.0
ultralytics>=8.0.0
Pillow>=8.3.0

# Hardware interfaces
adafruit-circuitpython-pca9685>=3.4.0
adafruit-blinka>=8.0.0
pyserial>=3.5
smbus2>=0.4.0
pyudev>=0.24

# Web interface
Flask>=2.0.0
qrcode[pil]>=7.3.0

# Audio/TTS
pydub>=0.25.0

# Configuration
PyYAML>=6.0
python-dotenv>=0.19.0

# GUI (TouchScreen)
tkinter-dev>=3.9.0

# Development/Debug
pytest>=6.0.0
EOF

pip install -r "$INSTALL_DIR/requirements.txt"

print_success "Python environment configured"

# ── 5. USB Audio Configuration ──────────────────────────────────────────────
print_status "Configuring USB audio..."

# Run USB audio setup script
if [ -f "$INSTALL_DIR/setup/setup_usb_audio.sh" ]; then
    chmod +x "$INSTALL_DIR/setup/setup_usb_audio.sh"
    bash "$INSTALL_DIR/setup/setup_usb_audio.sh"
    print_success "USB audio configured"
else
    print_warning "USB audio setup script not found"
fi

# ── 6. Systemd Service Installation ─────────────────────────────────────────
print_status "Installing systemd service..."

# Replace placeholders in service file
sed -e "s|%USER%|$USER|g" \
    -e "s|%INSTALL_DIR%|$INSTALL_DIR|g" \
    "$INSTALL_DIR/setup/fitness-coach.service" | \
    sudo tee "/etc/systemd/system/$SERVICE_NAME.service" > /dev/null

# Enable service
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME.service"

print_success "Systemd service installed"

# ── 7. Touchscreen Configuration ────────────────────────────────────────────
print_status "Configuring touchscreen..."

# X11 configuration for touchscreen
sudo tee /etc/X11/xorg.conf.d/99-touchscreen.conf > /dev/null << 'EOF'
Section "InputClass"
    Identifier "touchscreen"
    Driver "evdev"
    MatchIsTouchscreen "on"
    Option "InvertY" "true"
    Option "SwapAxes" "false"
EndSection
EOF

# Auto-start X server
if [ ! -f "/home/$USER/.xsession" ]; then
    cat > "/home/$USER/.xsession" << 'EOF'
#!/bin/bash
# Robot-Gym X Session

# Disable screen saver
xset s off
xset -dpms
xset s noblank

# Hide cursor after 5 seconds
unclutter -idle 5 &

# Start window manager (lightweight)
exec openbox-session
EOF
    chmod +x "/home/$USER/.xsession"
fi

# Auto-login configuration
sudo tee /etc/systemd/system/getty@tty1.service.d/override.conf > /dev/null << EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $USER --noclear %I \$TERM
EOF

print_success "Touchscreen configured"

# ── 8. Boot Configuration ───────────────────────────────────────────────────
print_status "Configuring boot settings..."

# GPU memory split for camera
if ! grep -q "gpu_mem" /boot/config.txt; then
    echo "gpu_mem=128" | sudo tee -a /boot/config.txt
fi

# Camera support
if ! grep -q "start_x=1" /boot/config.txt; then
    echo "start_x=1" | sudo tee -a /boot/config.txt
fi

# Disable camera LED (optional)
if ! grep -q "disable_camera_led=1" /boot/config.txt; then
    echo "disable_camera_led=1" | sudo tee -a /boot/config.txt
fi

print_success "Boot configuration updated"

# ── 9. Permissions and Final Setup ──────────────────────────────────────────
print_status "Setting permissions..."

# Set ownership
sudo chown -R $USER:$USER "$INSTALL_DIR"

# Make scripts executable  
find "$INSTALL_DIR" -name "*.sh" -exec chmod +x {} \;
chmod +x "$INSTALL_DIR/jetson_client/main_integrated.py"

# Create desktop shortcut
if [ -d "/home/$USER/Desktop" ]; then
    cat > "/home/$USER/Desktop/Robot-Gym.desktop" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Robot-Gym
Comment=Fitness Coaching System
Exec=$PYTHON_VENV/bin/python $INSTALL_DIR/jetson_client/main_integrated.py
Icon=applications-games
Terminal=true
Categories=Application;
EOF
    chmod +x "/home/$USER/Desktop/Robot-Gym.desktop"
fi

print_success "Permissions configured"

# ── 10. Hardware Tests ──────────────────────────────────────────────────────
print_status "Running hardware tests..."

# Test I2C
if command -v i2cdetect >/dev/null; then
    print_status "I2C bus scan:"
    i2cdetect -y 1 || print_warning "I2C scan failed"
fi

# Test camera
if [ -e "/dev/video0" ]; then
    print_success "Camera device detected: /dev/video0"
else
    print_warning "No camera device found"
fi

# Test audio
if command -v pactl >/dev/null; then
    print_status "Audio devices:"
    pactl list sinks short || print_warning "PulseAudio not running"
fi

# ── 11. Installation Summary ────────────────────────────────────────────────
print_success "Installation complete!"
echo ""
echo "=============================================="
echo "ROBOT-GYM INSTALLATION SUMMARY"
echo "=============================================="
echo "📁 Installation Directory: $INSTALL_DIR"
echo "🐍 Python Virtual Env: $PYTHON_VENV"
echo "🔧 Systemd Service: $SERVICE_NAME.service"
echo "🌐 Web Dashboard: http://$(hostname -I | awk '{print $1}'):8080"
echo "📱 TouchScreen: Configured for 480x320"
echo "🔊 Audio: USB Kisonli + HDMI fallback"
echo "🤖 Servo: PCA9685 on I2C bus 1"
echo "📷 Camera: OAK-D Lite via USB"
echo ""
echo "=============================================="
echo "NEXT STEPS"
echo "=============================================="
echo "1. 🔄 Reboot the system:"
echo "   sudo reboot"
echo ""
echo "2. 🚀 Manual start (after reboot):"
echo "   sudo systemctl start $SERVICE_NAME"
echo ""
echo "3. 📊 Check status:"
echo "   sudo systemctl status $SERVICE_NAME"
echo ""
echo "4. 📋 View logs:"
echo "   tail -f $INSTALL_DIR/logs/robot-gym.log"
echo ""
echo "5. 🛠️ Hardware troubleshooting:"
echo "   - I2C scan:        i2cdetect -y 1"
echo "   - Audio devices:   pactl list sinks"
echo "   - Camera test:     ls /dev/video*"
echo "   - USB devices:     lsusb"
echo ""
echo "6. 🌐 Access dashboard:"
echo "   Open http://$(hostname -I | awk '{print $1}'):8080 on phone/PC"
echo ""
echo "=============================================="

print_warning "IMPORTANT: Reboot required for all changes to take effect!"
echo ""
read -p "🔄 Reboot now? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_status "Rebooting system..."
    sudo reboot
else
    print_status "Remember to reboot before using the system!"
fi