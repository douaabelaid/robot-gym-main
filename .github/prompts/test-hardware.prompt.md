---
description: "Génère un script de test pour un périphérique matériel du robot-gym (LCD, Bluetooth, Camera, I2C). Teste avec et sans matériel présent."
argument-hint: "Périphérique à tester (lcd, bluetooth, camera, i2c, all)"
agent: "Embedded Hardware Expert"
tools: [read, edit, execute]
---
Génère un script de test Python autonome pour le périphérique matériel spécifié du projet robot-gym.

## Périphérique à Tester

{{input}} <!-- Utilisateur spécifie: lcd, bluetooth, camera, i2c, ou all -->

## Exigences du Script de Test

Le script doit:

### 1. Import Protégé
```python
try:
    from <module> import <Class>
    HAS_HARDWARE = True
except ImportError:
    HAS_HARDWARE = False
    print("⚠️ Module non disponible - test en mode simulation")
```

### 2. Tests Avec Matériel (si disponible)
- Initialisation du périphérique
- Test de chaque méthode publique
- Vérification des retours/états
- Affichage clair du résultat (✅ PASS / ❌ FAIL)

### 3. Tests Sans Matériel (simulation)
- Vérifier que le module se charge sans crash
- Tester les fallbacks
- Valider que l'application peut fonctionner sans le périphérique

### 4. Rapport de Test
```
=== TEST: <Périphérique> ===
Matériel détecté: OUI/NON
Tests exécutés: X/Y
Résultat: ✅ SUCCÈS / ❌ ÉCHEC

Détails:
  [✅] Test 1: Description
  [✅] Test 2: Description
  [❌] Test 3: Description - Erreur détaillée
```

## Structure du Script

```python
#!/usr/bin/env python3
"""
Script de test pour <périphérique> - Robot-Gym
Usage: python3 test_<device>.py
"""

import sys
import time
from pathlib import Path

# Ajouter le projet au path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import protégé
try:
    from <module> import <Class>
    HAS_HARDWARE = True
except ImportError as e:
    HAS_HARDWARE = False
    print(f"⚠️ {e}")

def test_with_hardware():
    """Tests avec matériel présent"""
    pass

def test_without_hardware():
    """Tests en mode simulation"""
    pass

def main():
    print("=" * 50)
    print(f"TEST: <Périphérique>")
    print("=" * 50)
    
    if HAS_HARDWARE:
        test_with_hardware()
    else:
        test_without_hardware()

if __name__ == "__main__":
    main()
```

## Tests Spécifiques par Périphérique

### LCD HD44780
- `show_boot()` : Affichage message de démarrage
- `show_ready()` : Message prêt
- `show_status("Test")` : Affichage statut
- `show_error("Erreur")` : Affichage erreur
- `show_locked()` : Affichage verrouillé
- `clear()` : Effacement écran
- Test avec adresse I2C invalide (doit fallback gracefully)

### Bluetooth Audio
- `connect()` avec MAC auto
- `connect(mac="XX:XX:XX:XX:XX:XX")` avec MAC spécifique
- `set_default_sink()` : Routing PulseAudio
- `disconnect()` : Déconnexion propre
- Vérifier état de connexion
- Test sans Bluetooth activé (doit fallback)

### Camera OAK-D
- Initialisation DepthAI
- Capture d'une frame
- Vérification résolution (320x240)
- Vérification FPS
- Test sans caméra connectée (fallback)

### I2C Bus
- Scan des adresses I2C actives
- Lecture/écriture test sur PCF8574 (0x27)
- Test avec bus invalide (doit gérer l'erreur)

### All
- Exécute tous les tests ci-dessus
- Génère un rapport consolidé

## Configuration

Charger la configuration depuis [config/config.yaml](config/config.yaml):
```python
import yaml

with open("config/config.yaml") as f:
    config = yaml.safe_load(f)

lcd_config = config.get("lcd", {})
bt_config = config.get("bluetooth", {})
```

## Sortie du Script

Le script doit:
1. Créer le fichier dans `tests/test_<device>.py`
2. Le rendre exécutable (`chmod +x`)
3. Ajouter dans `.gitignore` le dossier `tests/` s'il n'existe pas déjà
4. Fournir les instructions d'exécution:

```bash
# Test sur PC (sans matériel)
python3 tests/test_<device>.py

# Test sur Jetson (avec matériel)
ssh jetson@<ip>
cd robot-gym
python3 tests/test_<device>.py
```

## Exemple de Sortie Attendue

```
==================================================
TEST: LCD HD44780
==================================================
Matériel détecté: OUI
Adresse I2C: 0x27

[✅] Initialisation réussie
[✅] show_boot() - Message affiché
[✅] show_ready() - Message affiché
[✅] show_status("Test") - Message affiché
[✅] show_error("Erreur") - Message affiché
[✅] show_locked() - Message affiché
[✅] clear() - Écran effacé

Tests exécutés: 7/7
Résultat: ✅ SUCCÈS - Tous les tests passés
```

---

**Note**: Le script doit être autonome et ne pas nécessiter de dépendances autres que celles déjà dans requirements.txt.
