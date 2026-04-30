# Tests - Robot-Gym Hardware

Ce dossier contient les scripts de test pour les périphériques matériels.

## Tests Disponibles

Les modules LCD et Bluetooth incluent déjà des tests intégrés :

### Test LCD

```bash
cd ~/robot-gym/jetson_client
python3 lcd_display.py
```

**Mode avec matériel** (Jetson avec LCD connecté) :
- Affiche séquentiellement : boot → ready → status → error → locked
- Chaque écran visible pendant 2 secondes

**Mode simulation** (PC sans matériel) :
- Simule les appels sans crash
- Affiche les warnings appropriés

### Test Bluetooth Audio

```bash
cd ~/robot-gym/jetson_client
python3 bluetooth_audio.py
```

**Mode avec Bluetooth** :
- Scan des appareils disponibles
- Connexion (auto ou MAC configuré)
- Routing PulseAudio
- Déconnexion propre

**Mode simulation** :
- Simule les appels sans crash
- Affiche les warnings

## Test Complet

Pour tester l'intégration complète :

```bash
cd ~/robot-gym/jetson_client
python3 main.py
```

Vérifier :
- ✅ LCD affiche "ROBOT-GYM v1.0" puis "SYSTEM READY"
- ✅ Bluetooth se connecte (si `auto_connect: true`)
- ✅ Pas de crash si LCD/BT absent
- ✅ Warnings clairs si matériel manquant

## Génération de Tests avec Prompt

Utiliser le prompt personnalisé pour générer des tests automatisés :

```
/test-hardware lcd
/test-hardware bluetooth
/test-hardware all
```

Cela générera des scripts de test complets dans ce dossier.

## Dépannage

### LCD : erreur I2C

```bash
# Vérifier que I2C est activé
ls -l /dev/i2c-*

# Scanner le bus I2C
sudo i2cdetect -y 1

# Devrait afficher 0x27 ou 0x3F si LCD connecté
```

### Bluetooth : périphérique introuvable

```bash
# Vérifier Bluetooth UP
hciconfig

# Si DOWN :
sudo hciconfig hci0 up

# Scan manuel
bluetoothctl scan on
```

### PulseAudio : sink Bluetooth absent

```bash
# Lister les sinks
pactl list short sinks

# Redémarrer PulseAudio
pulseaudio -k
pulseaudio --start
```

## Tests Sans Matériel (PC de Développement)

Tous les modules robot-gym supportent le mode simulation :

```bash
# Sur PC
cd /workspaces/robot-gym/jetson_client
python3 main.py
```

Attendu :
```
⚠️  LCD non disponible (smbus2 manquant)
⚠️  Bluetooth audio non disponible (bluetoothctl manquant)
✅ Fitness Coach ready
```

L'application continue de fonctionner normalement sans LCD/BT.
