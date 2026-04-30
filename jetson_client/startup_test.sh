#!/bin/bash
# Robot Gym System Startup & Test Script
# Run this to verify all components are working properly

echo "🤖 ROBOT GYM - SYSTEM STARTUP & TEST"
echo "======================================"

# Check if we're in the right directory
if [ ! -f "main.py" ]; then
    echo "❌ Error: Please run this script from the jetson_client directory"
    echo "   cd /home/pfe/robot-gym-main/jetson_client"
    exit 1
fi

# Check conda environment
echo "🔍 Checking Python environment..."
if [ -z "$CONDA_DEFAULT_ENV" ]; then
    echo "⚠️  Warning: Not in conda environment. Activating pfe_env..."
    source ~/miniforge3/etc/profile.d/conda.sh
    conda activate pfe_env
    if [ $? -ne 0 ]; then
        echo "❌ Failed to activate conda environment 'pfe_env'"
        exit 1
    fi
fi

echo "✅ Python environment: $CONDA_DEFAULT_ENV"

# Check YOLO model
echo "🔍 Checking YOLO model..."
if [ -f "/home/pfe/models/yolov8n-pose.pt" ]; then
    MODEL_SIZE=$(du -h "/home/pfe/models/yolov8n-pose.pt" | cut -f1)
    echo "✅ YOLO model found: ${MODEL_SIZE}"
else
    echo "❌ YOLO model not found at ~/models/yolov8n-pose.pt"
    echo "📥 Downloading model..."
    mkdir -p ~/models
    cd ~/models
    wget -O yolov8n-pose.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n-pose.pt
    if [ $? -eq 0 ]; then
        echo "✅ YOLO model downloaded successfully"
    else
        echo "❌ Failed to download YOLO model"
        exit 1
    fi
    cd -
fi

# Check network configuration
echo "🔍 Checking network configuration..."
CURRENT_IP=$(hostname -I | awk '{print $1}')
echo "📡 Current IP address: $CURRENT_IP"

if [ "$CURRENT_IP" != "10.37.139.83" ]; then
    echo "⚠️  Warning: IP address is $CURRENT_IP but config expects 10.37.139.83"
    echo "   You may need to update the IP address in config files"
fi

# Check camera (OAK-D)
echo "🔍 Checking camera..."
python3 -c "
import depthai as dai
try:
    devices = dai.Device.getAllAvailableDevices()
    if devices:
        print('✅ OAK-D camera found:', devices[0].getMxId())
    else:
        print('❌ No OAK-D camera detected')
        exit(1)
except Exception as e:
    print('❌ Camera check failed:', e)
    exit(1)
" 2>/dev/null

if [ $? -ne 0 ]; then
    echo "❌ Camera check failed - make sure OAK-D is connected"
fi

# Check servo hardware (optional)
echo "🔍 Checking servo controller..."
python3 -c "
try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685
    i2c = busio.I2C(board.SCL, board.SDA)
    pca = PCA9685(i2c, address=0x40)
    print('✅ Servo controller (PCA9685) detected')
    pca.deinit()
except Exception as e:
    print('⚠️  Servo controller not detected (optional):', e)
" 2>/dev/null

# Check required packages
echo "🔍 Checking Python packages..."
REQUIRED_PACKAGES="ultralytics opencv-python flask numpy yaml qrcode"
for pkg in $REQUIRED_PACKAGES; do
    python3 -c "import ${pkg//-/_}" 2>/dev/null
    if [ $? -eq 0 ]; then
        echo "✅ $pkg"
    else
        echo "❌ $pkg - not installed"
        MISSING_PACKAGES="$MISSING_PACKAGES $pkg"
    fi
done

if [ -n "$MISSING_PACKAGES" ]; then
    echo "📦 Installing missing packages..."
    pip install $MISSING_PACKAGES
fi

# Test web server startup
echo "🔍 Testing web server..."
timeout 10s python3 -c "
from web_interface import WebInterface, AppState
app_state = AppState()
web = WebInterface(app_state, {'host': '0.0.0.0', 'port': 8080})
print('✅ Web interface can be initialized')
" 2>/dev/null

if [ $? -ne 0 ]; then
    echo "❌ Web interface test failed"
else
    echo "✅ Web interface test passed"
fi

echo ""
echo "🚀 SYSTEM READY!"
echo "=================="
echo "📱 Dashboard will be available at: http://$CURRENT_IP:8080"
echo "🎯 To start the system run: python ./main.py"
echo ""
echo "💡 If you have issues:"
echo "   1. Check that your device is on the same network"
echo "   2. Make sure firewall allows port 8080"
echo "   3. Verify camera and servo connections"
echo ""

# Ask if user wants to start the system
read -p "🚀 Start the fitness coach system now? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🚀 Starting Robot Gym Fitness Coach..."
    python ./main.py
fi