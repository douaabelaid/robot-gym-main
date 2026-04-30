#!/bin/bash
#
# INSTALL_AUTOSTART.SH - Installation du service systemd Robot-Gym
# Usage: sudo ./install_autostart.sh
#

set -e

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Robot-Gym - Installation Auto-Start${NC}"
echo -e "${GREEN}========================================${NC}"
echo

# Vérifier si root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}❌ Ce script doit être exécuté avec sudo${NC}"
    echo "   Usage: sudo ./install_autostart.sh"
    exit 1
fi

# Détecter l'utilisateur réel (pas root)
REAL_USER="${SUDO_USER:-$USER}"
if [ "$REAL_USER" = "root" ]; then
    echo -e "${YELLOW}⚠️  Utilisateur détecté: root${NC}"
    read -p "Entrez le nom d'utilisateur pour le service: " REAL_USER
fi

# Déterminer le répertoire d'installation
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
INSTALL_DIR="$( dirname "$SCRIPT_DIR" )"

echo "👤 Utilisateur: $REAL_USER"
echo "📁 Répertoire: $INSTALL_DIR"
echo

# Créer le dossier logs
LOGS_DIR="$INSTALL_DIR/logs"
if [ ! -d "$LOGS_DIR" ]; then
    echo "📂 Création du dossier logs..."
    mkdir -p "$LOGS_DIR"
    chown "$REAL_USER:$REAL_USER" "$LOGS_DIR"
fi

# Générer le fichier service avec les bonnes variables
SERVICE_FILE="$SCRIPT_DIR/fitness-coach.service"
SERVICE_INSTALLED="/etc/systemd/system/fitness-coach.service"

echo "🔧 Génération du service systemd..."
sed -e "s|%USER%|$REAL_USER|g" \
    -e "s|%INSTALL_DIR%|$INSTALL_DIR|g" \
    "$SERVICE_FILE" > /tmp/fitness-coach.service

# Copier le service
echo "📋 Installation du service..."
cp /tmp/fitness-coach.service "$SERVICE_INSTALLED"
chmod 644 "$SERVICE_INSTALLED"
rm /tmp/fitness-coach.service

# Recharger systemd
echo "🔄 Rechargement systemd..."
systemctl daemon-reload

# Activer le service
echo "✅ Activation du service..."
systemctl enable fitness-coach.service

echo
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ Installation terminée !${NC}"
echo -e "${GREEN}========================================${NC}"
echo
echo "Commandes disponibles:"
echo "  sudo systemctl start fitness-coach    # Démarrer maintenant"
echo "  sudo systemctl stop fitness-coach     # Arrêter"
echo "  sudo systemctl status fitness-coach   # Voir le statut"
echo "  sudo systemctl restart fitness-coach  # Redémarrer"
echo "  sudo journalctl -u fitness-coach -f   # Voir les logs en direct"
echo
echo "Logs écrits dans:"
echo "  $LOGS_DIR/coach.log"
echo "  $LOGS_DIR/coach.err"
echo
echo -e "${YELLOW}Note: Le service démarrera automatiquement au prochain boot${NC}"
echo

# Demander si on démarre maintenant
read -p "Démarrer le service maintenant? (o/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[OoYy]$ ]]; then
    systemctl start fitness-coach.service
    sleep 2
    systemctl status fitness-coach.service --no-pager
fi

echo
echo -e "${GREEN}✅ Installation terminée avec succès !${NC}"
