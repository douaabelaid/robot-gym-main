#!/usr/bin/env bash
# setup_hotspot.sh — Create a WiFi access point on the Jetson Nano
# so the dashboard is reachable from any phone/laptop WITHOUT
# needing to be on the same router LAN.
#
# SSID     : RobotGym
# Password : fitness2026
# IP       : 10.42.0.1   (Jetson)
# Clients  : 10.42.0.x
# Dashboard: http://10.42.0.1:8080
#
# Requirements: NetworkManager (nmcli) — pre-installed on JetPack 4.6
# Run once:  sudo bash setup_hotspot.sh

set -e

SSID="RobotGym"
PASSWORD="fitness2026"
CON_NAME="robot-gym-hotspot"

echo "=== Robot-Gym WiFi Hotspot Setup ==="
echo "SSID     : $SSID"
echo "Password : $PASSWORD"
echo "Gateway  : 10.42.0.1"
echo ""

# Delete any existing connection with the same name
nmcli connection delete "$CON_NAME" 2>/dev/null || true

# Create hotspot connection
nmcli connection add \
    type wifi \
    ifname wlan0 \
    con-name "$CON_NAME" \
    autoconnect yes \
    ssid "$SSID" \
    mode ap \
    ipv4.method shared \
    ipv4.addresses 10.42.0.1/24 \
    wifi-sec.key-mgmt wpa-psk \
    wifi-sec.psk "$PASSWORD" \
    802-11-wireless.band bg \
    802-11-wireless.channel 6

# Bring it up
nmcli connection up "$CON_NAME"

echo ""
echo "=== Hotspot active ==="
echo "Connect your phone/laptop to Wi-Fi:"
echo "  SSID     : $SSID"
echo "  Password : $PASSWORD"
echo ""
echo "Then open browser to:"
echo "  http://10.42.0.1:8080"
echo ""
echo "To auto-start at boot (already set via autoconnect yes)."
echo "To disable:  sudo nmcli connection down $CON_NAME"
