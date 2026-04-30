# 🤖 Robot Gym - Quick Start Guide

## ✅ **System Status**
All core files have been updated with the correct IP address (`10.37.139.83`) and network configuration.

## 🚀 **Quick Start Instructions**

### **1. Copy Files to Jetson Nano**
Transfer all files from this directory to your Jetson Nano:
```bash
/home/pfe/robot-gym-main/jetson_client/
```

### **2. Run System Test** 
```bash
cd /home/pfe/robot-gym-main/jetson_client
chmod +x startup_test.sh
./startup_test.sh
```

### **3. Start the System**
```bash
conda activate pfe_env
python ./main.py
```

## 📱 **Access Dashboard**

- **🌐 Web Dashboard:** `http://10.37.139.83:8080`
- **📱 QR Code:** Displayed on Jetson screen (now larger and clearer)
- **📊 History:** `http://10.37.139.83:8080/history`
- **📈 Analysis:** `http://10.37.139.83:8080/analysis`

## 🔧 **System Components**

### **✅ Fixed Issues:**
- ✅ **QR Code Display:** Now larger (480x480px), clearer, with green border
- ✅ **Person Tracking:** Fixed `update_target` error - now uses proper methods
- ✅ **Servo Control:** Fixed indentation errors in servo_controller.py
- ✅ **Network Access:** All files use `10.37.139.83` consistently
- ✅ **Web Interface:** Accessible from any device on network (`0.0.0.0:8080`)

### **🎯 How Servo Tracking Works:**
1. Camera detects person using YOLOv8-pose
2. PersonTracker auto-locks onto person
3. Servo moves left/right to keep person centered
4. System provides real-time coaching feedback

## 🧪 **Testing & Troubleshooting**

### **Test Network Connectivity:**
```bash
python test_connection.py
```

### **Common Issues:**

**❌ "Site inaccessible"**
- Check IP address: `hostname -I`
- Open firewall: `sudo ufw allow 8080`
- Test locally: `curl http://127.0.0.1:8080`

**❌ "QR code too small/blurry"**
- Updated QR generation - now 480x480px with green border
- QR code displays full-screen with clear instructions

**❌ "Servo not moving"**
- Check I2C connection: `i2cdetect -y 1`
- Verify PCA9685 at address 0x40
- Person must be detected and locked for servo to track

**❌ "'PersonTracker' object has no attribute 'update_target'"**
- Fixed: PersonTracker now has all required methods
- Uses proper `update()` method for tracking

## 📊 **System Specs**

- **🎥 Camera:** OAK-D Lite (320x240@15fps)
- **🤖 AI Model:** YOLOv8-pose (`~/models/yolov8n-pose.pt`)
- **🔧 Servo:** SG-5010 via PCA9685 I2C controller
- **🌐 Web Server:** Flask on `0.0.0.0:8080`
- **💻 Platform:** Jetson Nano 4GB + JetPack 4.6+

## 💡 **Usage Instructions**

1. **Power on Jetson** - QR code appears on screen
2. **Scan QR code** with phone/tablet camera
3. **Open dashboard** in web browser
4. **Stand in camera view** - system auto-locks onto you
5. **Select exercise** (squats/push-ups) and click "Start Session"
6. **Begin workout** - servo tracks your movement, AI coaches your form
7. **View results** in History/Analysis pages

## 🎯 **Expected Output**

When system starts successfully:
```
🤖 FITNESS COACH V3 - JETSON CLIENT
==================================================
🌐 Network IP  : 10.37.139.83
🎯 Dashboard   : http://10.37.139.83:8080
🎤 TTS Engine  : espeak → HDMI
📱 QR Access   : Scan to connect
==================================================
✅ Web Dashboard : http://10.37.139.83:8080
🔄 Loading YOLOv8-pose from: /home/pfe/models/yolov8n-pose.pt
✅ YOLOv8-pose loaded: /home/pfe/models/yolov8n-pose.pt
✅ Servo controller initialized
✅ System ready! Access dashboard at:
   http://10.37.139.83:8080
```

## 🆘 **Support**

If issues persist:
1. Run `./startup_test.sh` for full system diagnostics
2. Check `python test_connection.py` for network issues
3. Verify all components are properly connected
4. Ensure Jetson and client device on same network

**System is now ready for full fitness coaching with servo tracking!** 🏋️‍♀️