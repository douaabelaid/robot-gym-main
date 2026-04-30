# Installation Auto-Start - Robot-Gym

Ce dossier contient les fichiers nécessaires pour installer le service systemd qui démarre automatiquement Robot-Gym au boot du Jetson Nano.

## Fichiers

- **fitness-coach.service** : Service systemd (template)
- **install_autostart.sh** : Script d'installation
- **uninstall_autostart.sh** : Script de désinstallation

## Installation

### 1. Prérequis

Installer les dépendances Python supplémentaires :

```bash
pip3 install smbus2
```

Vérifier que Bluetooth et PulseAudio sont installés :

```bash
sudo apt-get update
sudo apt-get install -y bluetooth bluez pulseaudio pulseaudio-module-bluetooth
```

### 2. Installer le service

```bash
cd ~/robot-gym/setup
sudo ./install_autostart.sh
```

Le script va :
- ✅ Créer le dossier `~/robot-gym/logs/`
- ✅ Installer le service dans `/etc/systemd/system/`
- ✅ Activer le démarrage automatique
- ✅ Vous proposer de démarrer immédiatement

### 3. Vérifier le statut

```bash
sudo systemctl status fitness-coach
```

### 4. Voir les logs en temps réel

```bash
# Logs système
sudo journalctl -u fitness-coach -f

# Logs fichiers
tail -f ~/robot-gym/logs/coach.log
tail -f ~/robot-gym/logs/coach.err
```

## Commandes Utiles

```bash
# Démarrer le service
sudo systemctl start fitness-coach

# Arrêter le service
sudo systemctl stop fitness-coach

# Redémarrer le service
sudo systemctl restart fitness-coach

# Désactiver le démarrage automatique (sans désinstaller)
sudo systemctl disable fitness-coach

# Réactiver le démarrage automatique
sudo systemctl enable fitness-coach

# Voir les 50 dernières lignes de logs
sudo journalctl -u fitness-coach -n 50
```

## Désinstallation

```bash
cd ~/robot-gym/setup
sudo ./uninstall_autostart.sh
```

Le script va :
- 🛑 Arrêter le service
- ❌ Désactiver le démarrage automatique
- 🗑️ Supprimer le fichier service
- ℹ️ Proposer de supprimer les logs

## Configuration

Le service démarre après :
- `bluetooth.target` (Bluetooth prêt)
- `sound.target` (Audio prêt)
- `network.target` (Réseau prêt)

En cas de crash, le service redémarre automatiquement après 10 secondes (`Restart=on-failure`).

## Dépannage

### Le service ne démarre pas

Vérifier les logs d'erreur :
```bash
sudo journalctl -u fitness-coach -xe
cat ~/robot-gym/logs/coach.err
```

### LCD ne fonctionne pas

Vérifier que l'adresse I2C est correcte :
```bash
sudo i2cdetect -y 1
```

Si votre LCD est à 0x3F au lieu de 0x27, modifier `config/config.yaml` :
```yaml
lcd:
  i2c_address: 0x3F
```

### Bluetooth ne se connecte pas

Tester manuellement :
```bash
bluetoothctl
> power on
> scan on
# Attendre et noter le MAC
> scan off
> pair XX:XX:XX:XX:XX:XX
> connect XX:XX:XX:XX:XX:XX
```

Puis mettre le MAC dans `config/config.yaml` :
```yaml
bluetooth:
  device_mac: "XX:XX:XX:XX:XX:XX"
```

### Désactiver LCD ou Bluetooth

Dans `config/config.yaml` :
```yaml
lcd:
  enabled: false

bluetooth:
  enabled: false
```

Le service continuera de fonctionner sans matériel.

## Architecture

```
fitness-coach.service
├── Démarre après: bluetooth.target, sound.target
├── Lance: python3 jetson_client/main.py
├── Logs stdout → ~/robot-gym/logs/coach.log
├── Logs stderr → ~/robot-gym/logs/coach.err
└── Redémarre automatiquement si crash
```
