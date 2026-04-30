# ROBOT-GYM JETSON NANO CONFIGURATION GUIDE
## Complete Hardware Integration Setup via SSH/PuTTY

### 📋 **HARDWARE REQUIREMENTS**

**Primary Components:**
- Jetson Nano 4GB Developer Kit
- USB 2.0 Kisonli Speaker
- 3.5" LCD HDMI Touchscreen (480x320)
- PCA9685 16-Channel PWM Driver
- Tower Pro SG-5010 Servo Motor  
- OAK-D Lite Camera (USB 3.0)
- WiFi USB Adapter (if not using Ethernet)
- 64GB+ microSD Card (Class 10)
- 5V 4A Power Supply

**Connections:**
```
Jetson Nano Pinout:
├── Pin 3 (SDA) → PCA9685 SDA
├── Pin 5 (SCL) → PCA9685 SCL  
├── Pin 6 (GND) → PCA9685 GND
├── Pin 4 (5V)  → PCA9685 VCC
└── USB Ports:
    ├── USB-A → Kisonli Speaker
    ├── USB-A → OAK-D Lite Camera
    └── USB-A → WiFi Adapter (optional)

PCA9685 → Servo:
├── Channel 0 → SG-5010 Signal (Orange)
├── V+ → SG-5010 Red (5V)
└── GND → SG-5010 Brown (Ground)

Display:
├── HDMI → Jetson HDMI
├── USB → Jetson USB (for touch)
└── 5V → External power or Jetson GPIO
```

---

### 🔧 **JETSON NANO SETUP**

#### **1. Initial Jetson Setup**

```bash
# First boot - connect via HDMI/keyboard for initial setup
# Follow Ubuntu setup wizard:
# - Username: pfe (or your preferred username)  
# - Password: [your choice]
# - Enable SSH server when prompted

# Update system
sudo apt update && sudo apt upgrade -y

# Install essential tools
sudo apt install -y ssh curl wget git nano htop
```

#### **2. Enable SSH Access**

```bash
# Enable SSH service
sudo systemctl enable ssh
sudo systemctl start ssh

# Get IP address for remote access
ip addr show

# Note down the IP address (typically 192.168.1.x or 10.x.x.x)
```

---

### 💻 **SSH/PuTTY CONNECTION**

#### **From Windows PC:**

1. **Download PuTTY:** https://www.putty.org/
2. **Connect to Jetson:**
   - Host Name: `<jetson_ip_address>` (e.g., 192.168.1.100)
   - Port: 22
   - Connection Type: SSH
   - Click "Open"
3. **Login:**
   - Username: `pfe` (or your username)  
   - Password: [your password]

#### **From macOS/Linux:**

```bash
# Connect via terminal
ssh pfe@<jetson_ip_address>
```

---

### 🚀 **COMPLETE INSTALLATION PROCESS**

#### **Step 1: Download Robot-Gym Project**

```bash
# Navigate to home directory
cd ~

# Clone or download the project
# Option A: If you have git access
git clone https://github.com/your-repo/robot-gym.git

# Option B: Manual upload via SCP
# From Windows: Use WinSCP or FileZilla
# From Linux/Mac:
scp -r /path/to/robot-gym pfe@<jetson_ip>:~/

# Option C: Direct download (if available)
wget -O robot-gym.zip <download_link>
unzip robot-gym.zip
```

#### **Step 2: Run Complete Installation**

```bash
# Navigate to project directory
cd ~/robot-gym

# Make installation script executable
chmod +x setup/install_complete.sh

# Run complete installation (takes 20-30 minutes)
./setup/install_complete.sh

# Follow prompts and wait for completion
# The script will:
# - Install all dependencies
# - Configure hardware interfaces
# - Setup systemd service
# - Configure audio routing
# - Setup touchscreen
# - Create virtual environment
# - Install Python packages
```

#### **Step 3: Hardware Configuration**

```bash
# After installation, configure specific hardware settings

# 1. I2C Configuration
# Edit boot configuration
sudo nano /boot/config.txt

# Ensure these lines are present:
# dtparam=i2c_arm=on
# gpu_mem=128
# start_x=1

# 2. Test I2C connectivity
sudo i2cdetect -y 1
# Should show device at address 0x40 (PCA9685)

# 3. Audio configuration  
# Test USB speaker detection
lsusb | grep -i audio
pactl list sinks short

# 4. Camera test
ls /dev/video*
# Should show /dev/video0 or similar
```

#### **Step 4: System Reboot and Service Start**

```bash
# Reboot to apply all changes
sudo reboot

# After reboot, reconnect via SSH and check service
sudo systemctl status robot-gym

# Start service manually if needed
sudo systemctl start robot-gym

# Check logs
tail -f ~/robot-gym/logs/robot-gym.log
```

---

### 🔧 **CONFIGURATION FILES**

#### **Main Configuration (`config/config.yaml`):**

```yaml
# Audio - USB Kisonli Speaker + HDMI Fallback
audio:
  enabled: true
  usb_preferred: true
  volume: 80

# Camera - OAK-D Lite
camera:
  width: 320
  height: 240
  fps: 15
  use_oakd: true

# Servo - SG-5010 + PCA9685
servo:
  enabled: true
  channel: 0
  i2c_bus: 1
  i2c_addr: 0x40
  auto_positioning: true
  auto_scan_range: 60
  scan_speed: 2

# TouchScreen GUI
gui:
  enabled: true
  width: 480
  height: 320
  fullscreen: true
  dashboard_url: "http://10.109.159.83:8080"

# Web Dashboard
web:
  enabled: true
  port: 8080
  host: 0.0.0.0
```

---

### 🎮 **SYSTEM FLOW TESTING**

#### **1. Boot Sequence Test**

```bash
# Monitor boot process
sudo journalctl -f -u robot-gym

# Expected sequence:
# 1. Hardware detection
# 2. Audio configuration (USB speaker)
# 3. Camera initialization
# 4. Servo controller setup  
# 5. Web interface start
# 6. TouchScreen GUI launch
# 7. "Hello, let's start!" audio message
```

#### **2. Hardware Component Tests**

```bash
# A. Test USB Kisonli Speaker
echo "Audio test from Robot-Gym" | espeak

# B. Test Servo Movement
# (Run from Python shell)
python3 -c "
from jetson_client.servo_controller import ServoController
servo = ServoController()
servo.center()  # Should move to center position
servo.close()
"

# C. Test Camera
python3 -c "
from jetson_client.camera_capture import CameraCapture
cam = CameraCapture()
frame = cam.get_frame()
print('Camera working!' if frame is not None else 'Camera failed!')
cam.release()
"

# D. Test TouchScreen (check if GUI appears on screen)
# Physical check - GUI should be visible on 3.5" display

# E. Test Web Dashboard  
curl http://localhost:8080
# Should return HTML content
```

#### **3. Complete System Flow Test**

```bash
# Start system and test complete flow:

# 1. Boot → Check touchscreen shows boot sequence
# 2. WiFi → Verify connection: ping google.com  
# 3. Audio → Should hear "Hello, let's start"
# 4. GUI → Should show QR code screen
# 5. Web → Access http://<jetson_ip>:8080 from phone/PC
# 6. Lock → Click lock button, servo should start scanning
# 7. Person detection → Stand in front of camera
# 8. Exercise → Perform squats/pushups, count should increase
# 9. Coaching → Should hear audio corrections
# 10. Unlock → Click unlock, see analysis screen
```

---

### 🛠️ **TROUBLESHOOTING**

#### **Audio Issues:**

```bash
# Check USB devices
lsusb | grep -i audio

# Check PulseAudio sinks
pactl list sinks short

# Restart PulseAudio
pulseaudio -k && pulseaudio --start

# Test espeak
echo "test" | espeak -v en+m3 -s 140 -a 180

# Manual USB audio setup
pactl set-default-sink <usb_sink_name>
```

#### **Servo Issues:**

```bash
# Check I2C bus
sudo i2cdetect -y 1
# Should show 40: 40

# Check I2C permissions
sudo usermod -a -G i2c $USER
# Reboot after adding to group

# Test manual I2C communication
i2cset -y 1 0x40 0x00 0x20  # Wake PCA9685
```

#### **Camera Issues:**

```bash
# Check video devices
ls -la /dev/video*

# Check USB connections
lsusb | grep -i camera

# Test with v4l2
v4l2-ctl --list-devices

# Check permissions
sudo usermod -a -G video $USER
```

#### **TouchScreen Issues:**

```bash
# Check input devices
ls /dev/input/

# Test X11 display
echo $DISPLAY
xrandr  # Should show display info

# Check touchscreen events
sudo evtest
# Select touchscreen device and test touch
```

#### **Web Dashboard Issues:**

```bash
# Check port availability
sudo netstat -tlnp | grep :8080

# Check firewall
sudo ufw status
sudo ufw allow 8080

# Test local access
curl http://localhost:8080

# Check network configuration
ip addr show
```

#### **Service Issues:**

```bash
# Check service status
sudo systemctl status robot-gym

# View logs  
sudo journalctl -u robot-gym -f

# Restart service
sudo systemctl restart robot-gym

# Check service file
sudo systemctl cat robot-gym

# Reload after changes
sudo systemctl daemon-reload
```

---

### 📱 **MOBILE DASHBOARD ACCESS**

#### **Setup:**

1. **Get Jetson IP:**
   ```bash
   hostname -I
   ```

2. **Update Configuration:**
   ```bash
   nano ~/robot-gym/jetson_client/config.yaml
   # Update dashboard_url: "http://<jetson_ip>:8080"
   ```

3. **Access from Phone/PC:**
   - Open browser
   - Navigate to: `http://<jetson_ip>:8080`
   - Scan QR code shown on touchscreen

#### **Dashboard Features:**
- 🎮 Lock/Unlock controls
- 📊 Real-time rep counter  
- 📹 Live camera feed
- ⚙️ Exercise selection
- 📈 Performance analytics
- 📱 Mobile-responsive design

---

### 🔄 **MAINTENANCE**

#### **Daily Operations:**

```bash
# Check system status
sudo systemctl status robot-gym

# View recent logs
tail -n 50 ~/robot-gym/logs/robot-gym.log

# Check hardware health
i2cdetect -y 1  # Servo controller
lsusb | grep -i audio  # USB speaker
ls /dev/video*  # Camera
```

#### **Updates:**

```bash
# Update system packages
sudo apt update && sudo apt upgrade

# Update Python packages
cd ~/robot-gym
source venv/bin/activate
pip install --upgrade -r requirements.txt

# Restart after updates
sudo systemctl restart robot-gym
```

#### **Backup Configuration:**

```bash
# Backup important files
tar -czf ~/robot-gym-backup-$(date +%Y%m%d).tar.gz \
    ~/robot-gym/config/ \
    ~/robot-gym/jetson_client/sessions.json \
    ~/robot-gym/logs/
```

---

### 📞 **SUPPORT**

**Hardware Issues:**
- Check physical connections
- Verify power supply (5V 4A minimum)  
- Test components individually

**Software Issues:**
- Check logs: `~/robot-gym/logs/robot-gym.log`
- Restart service: `sudo systemctl restart robot-gym`
- Reboot system if needed

**Network Issues:**
- Verify WiFi connection: `ping google.com`
- Check IP assignment: `ip addr show`
- Test local dashboard: `curl http://localhost:8080`

**Audio Issues:**
- Check USB speaker connection
- Restart PulseAudio: `pulseaudio -k && pulseaudio --start`
- Test espeak: `echo "test" | espeak`

---

### ✅ **INSTALLATION CHECKLIST**

- [ ] Jetson Nano flashed with Ubuntu 18.04/20.04
- [ ] SSH access configured
- [ ] Robot-gym project uploaded
- [ ] Complete installation script executed
- [ ] System rebooted
- [ ] Hardware connections verified:
  - [ ] USB Kisonli speaker connected and detected
  - [ ] PCA9685 servo controller on I2C (0x40)
  - [ ] SG-5010 servo connected to PCA9685 channel 0
  - [ ] OAK-D Lite camera connected via USB
  - [ ] 3.5" touchscreen via HDMI + USB
- [ ] Service running: `sudo systemctl status robot-gym`
- [ ] Audio test: "Hello, let's start" heard
- [ ] TouchScreen GUI visible and responsive  
- [ ] Web dashboard accessible from mobile/PC
- [ ] Complete system flow tested successfully

**🎉 Your Robot-Gym system is ready for fitness coaching!**