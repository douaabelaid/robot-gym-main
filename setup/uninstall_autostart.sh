#!/bin/bash
#
# UNINSTALL_AUTOSTART.SH - Désinstallation du service systemd Robot-Gym
# Usage: sudo ./uninstall_autostart.sh
#
# Exit immediately if a command exits with a non-zero status
set -euo pipefail


# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color


echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}Robot-Gym - Désinstallation Auto-Start${NC}"
echo -e "${YELLOW}========================================${NC}"
echo


# Check if run as root
if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    echo -e "${RED}❌ Ce script doit être exécuté avec sudo${NC}"
    echo "   Usage: sudo ./uninstall_autostart.sh"
    exit 1
fi


SERVICE_FILE="/etc/systemd/system/fitness-coach.service"


# Check if the service file exists
if [[ ! -f "$SERVICE_FILE" ]]; then
    echo -e "${YELLOW}⚠️  Service non installé${NC}"
    exit 0
fi


# Stop the service if running
echo "🛑 Arrêt du service..."
if systemctl is-active --quiet fitness-coach.service; then
    systemctl stop fitness-coach.service
    echo "✅ Service arrêté"
else
    echo "ℹ️  Service déjà arrêté"
fi


# Disable the service
echo "❌ Désactivation du service..."
systemctl disable fitness-coach.service


# Remove the service file
echo "🗑️  Suppression du fichier service..."
rm -f "$SERVICE_FILE"


# Reload systemd
echo "🔄 Rechargement systemd..."
systemctl daemon-reload
systemctl reset-failed


echo
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ Désinstallation terminée !${NC}"
echo -e "${GREEN}========================================${NC}"
echo
echo "Le service ne démarrera plus automatiquement au boot."
echo
echo -e "${YELLOW}Note: Les logs dans logs/ n'ont pas été supprimés${NC}"
echo


# Ask if logs should be deleted
read -rp "Supprimer les logs? (o/N): " -n 1 REPLY
echo
if [[ $REPLY =~ ^[OoYy]$ ]]; then
    SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
    INSTALL_DIR="$( dirname "$SCRIPT_DIR" )"
    LOGS_DIR="$INSTALL_DIR/logs"
    if [[ -d "$LOGS_DIR" ]]; then
        rm -rf "$LOGS_DIR"
        echo "✅ Logs supprimés"
    fi
fi

echo
echo -e "${GREEN}✅ Désinstallation terminée avec succès !${NC}"
