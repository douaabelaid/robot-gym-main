# 🎯 FITNESS COACH V2 - QUICK REFERENCE

## 📦 Installation (3 Commands)

```bash
cd FITNESS_COACH_V2
pip install face-recognition
python main.py
```

---

## 🎮 Controls

| Key | Action |
|-----|--------|
| **SPACE** | Lock onto person (30-min session) |
| **U** | Unlock |
| **R** | Reset reps |
| **1** | Squat mode |
| **2** | Push-up mode |
| **Q** | Quit |

---

## 📁 Files to Download

Replace in `FITNESS_COACH_V2/`:

1. ✨ **person_tracker.py** (NEW)
2. 🔄 **main.py** (UPDATED)
3. 🔄 **pose_estimator.py** (UPDATED)
4. 🔄 **coaching_engine.py** (UPDATED)
5. 🔄 **tts_engine.py** (UPDATED)

Keep: `camera_capture.py`, `biomechanics.py`, `config/`

---

## 🔄 Usage Flow

```
1. Run: python main.py
2. Stand in front of camera
3. Press SPACE to lock
4. Exercise for up to 30 minutes
5. Press U to unlock (or wait 30 min)
```

---

## 🆕 What's New?

✅ 30-minute person locking  
✅ Face recognition tracking  
✅ Multi-person detection  
✅ Spatial fallback tracking  
✅ Fixed TTS flooding  
✅ Enhanced HUD with timer  

---

## 🐛 Common Issues

**"No module named 'face_recognition'"**
→ `pip install face-recognition`

**Lock takes 2-3 seconds**
→ Normal! Face capture is one-time, then fast

**"Tracking lost"**
→ Face the camera, system will re-lock

**No coaching voice**
→ Check Ollama is running: `ollama list`

---

## 📊 Visual Changes

### Before:
- Single orange box around person
- No lock status
- Anyone can be analyzed

### After:
- Orange boxes = unlocked people
- Green skeleton = locked person
- Timer shows: "LOCKED | 28:45"
- Ignores everyone except locked user

---

## ✅ Test Checklist

- [ ] `python main.py` starts
- [ ] Camera shows video
- [ ] Orange boxes around people
- [ ] Press SPACE → "Locked!" message
- [ ] Timer counts down
- [ ] Green skeleton tracks you
- [ ] Rep counter works
- [ ] AI coaching speaks
- [ ] Press U → unlocks

---

## 🚀 Performance

| Metric | Value |
|--------|-------|
| **FPS** | 20-25 |
| **Lock Time** | 2-3s (one-time) |
| **RAM** | ~2.5GB |
| **Tracking** | <50ms/frame |

---

## 📞 Quick Help

**Installation issues?**
→ See UPGRADE_GUIDE.md

**Testing fails?**
→ Run: `python -c "from person_tracker import PersonTracker"`

**Ollama needed?**
→ Download: https://ollama.com
→ Install Phi-3: `ollama pull phi3:mini`

---

## 🎓 Next: Jetson Deployment

Follow the 8-week plan:
- Weeks 1-4: PC testing ✅
- Weeks 5-8: Jetson hardware + deployment

---

**Ready to test? Run:** `python main.py` 🏋️

---

## 🔌 HARDWARE INTEGRATION (Jetson Nano)

### LCD Display (HD44780 16x2)

**Hardware:**
- LCD HD44780 16x2 avec I2C (PCF8574)
- Connexion I2C sur bus 1
- Adresse par défaut: 0x27 (ou 0x3F)

**Installation:**
```bash
pip3 install smbus2
```

**Configuration:** `config/config.yaml`
```yaml
lcd:
  enabled: true
  i2c_address: 0x27
  bus: 1
```

**Test:**
```bash
cd jetson_client
python3 lcd_display.py
```

**Affichage:**
- Boot : "ROBOT-GYM v1.0 | Initialisation"
- Ready : "SYSTEM READY | Attente..."
- Locked : "ACTIF | Reps: 12"
- Error : "ERREUR | Genoux!"

**Fallback:** Fonctionne sans matériel (warnings uniquement)

---

### Bluetooth Audio

**Hardware:**
- Enceinte/casque Bluetooth
- PulseAudio + Bluez

**Installation:**
```bash
sudo apt-get install -y bluetooth bluez pulseaudio pulseaudio-module-bluetooth
```

**Configuration:** `config/config.yaml`
```yaml
bluetooth:
  enabled: true
  device_mac: "auto"         # ou "XX:XX:XX:XX:XX:XX"
  auto_connect: true
  device_name: "Speaker"     # pour auto-scan
```

**Test:**
```bash
cd jetson_client
python3 bluetooth_audio.py
```

**Fonctionnalités:**
- Auto-découverte d'appareils
- Pairing automatique
- Routing PulseAudio
- Reconnexion si perte

**Fallback:** Fonctionne sans Bluetooth (warnings uniquement)

---

### Auto-Start (Service Systemd)

**Installation:**
```bash
cd setup
sudo ./install_autostart.sh
```

**Service démarre automatiquement après:**
- ✅ Bluetooth ready
- ✅ Audio ready
- ✅ Network ready

**Logs:**
- Fichiers : `~/robot-gym/logs/coach.log`
- Système : `sudo journalctl -u fitness-coach -f`

**Commandes:**
```bash
sudo systemctl status fitness-coach   # Statut
sudo systemctl restart fitness-coach  # Redémarrer
sudo systemctl stop fitness-coach     # Arrêter
```

**Désinstallation:**
```bash
cd setup
sudo ./uninstall_autostart.sh
```

**Restart automatique:** Si crash, redémarre après 10s

---

## 🧪 Test Hardware

### Vérifier I2C (LCD)
```bash
sudo i2cdetect -y 1
# Doit montrer 0x27 ou 0x3F
```

### Vérifier Bluetooth
```bash
hciconfig
bluetoothctl scan on
```

### Test Complet
```bash
cd jetson_client
python3 main.py
# LCD doit afficher "ROBOT-GYM v1.0"
# Bluetooth doit se connecter si auto_connect: true
```

---

## 📂 Nouveaux Fichiers

```
robot-gym/
├── jetson_client/
│   ├── lcd_display.py         ✨ Driver LCD I2C
│   ├── bluetooth_audio.py     ✨ Gestionnaire BT
│   └── main.py                🔄 Intégration LCD+BT
├── setup/
│   ├── fitness-coach.service  ✨ Service systemd
│   ├── install_autostart.sh   ✨ Installation auto-start
│   ├── uninstall_autostart.sh ✨ Désinstallation
│   └── README.md              ✨ Documentation
├── tests/
│   └── README.md              ✨ Guide de test
└── config/
    └── config.yaml            🔄 Sections lcd + bluetooth
```

---

## 🎯 Mode Sans Matériel (PC)

**Développement sur PC :**
- LCD : warnings mais pas de crash
- BT : warnings mais pas de crash
- Application fonctionne normalement

**Désactiver complètement :** `config/config.yaml`
```yaml
lcd:
  enabled: false
bluetooth:
  enabled: false
```

---