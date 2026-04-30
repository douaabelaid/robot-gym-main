"""
Network connectivity test for Robot Gym system
Run this to test if the web interface is accessible
"""

import requests
import socket
import time
import sys

def get_local_ip():
    """Get the local IP address"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"

def test_connection():
    """Test connectivity to the Robot Gym system"""
    
    print("🔍 ROBOT GYM - CONNECTIVITY TEST")
    print("=" * 40)
    
    # Get current IP
    current_ip = get_local_ip()
    expected_ip = "10.37.139.83"
    
    print(f"📡 Current IP: {current_ip}")
    print(f"🎯 Expected IP: {expected_ip}")
    
    if current_ip != expected_ip:
        print(f"⚠️  Warning: IP mismatch!")
        print(f"   Update config files to use {current_ip}")
    
    # Test URLs
    test_urls = [
        f"http://{current_ip}:8080",
        f"http://{current_ip}:8080/api/test_connection",
        f"http://{current_ip}:8080/qr"
    ]
    
    print(f"\n🧪 Testing connectivity...")
    
    for url in test_urls:
        try:
            print(f"   Testing: {url}")
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"   ✅ SUCCESS (Status: {response.status_code})")
            else:
                print(f"   ❌ FAILED (Status: {response.status_code})")
        except requests.exceptions.ConnectionError:
            print(f"   ❌ CONNECTION REFUSED - Server not running")
        except requests.exceptions.Timeout:
            print(f"   ❌ TIMEOUT - Server too slow or unreachable")
        except Exception as e:
            print(f"   ❌ ERROR: {e}")
    
    # Generate QR code URLs for testing
    print(f"\n📱 QR CODE URLS TO TEST:")
    print(f"   Dashboard: http://{current_ip}:8080")
    print(f"   QR Image:  http://{current_ip}:8080/qr")
    print(f"   History:   http://{current_ip}:8080/history")
    print(f"   Analysis:  http://{current_ip}:8080/analysis")
    
    # Network diagnostics
    print(f"\n🔧 NETWORK DIAGNOSTICS:")
    
    # Test port 8080 availability
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            result = s.connect_ex((current_ip, 8080))
            if result == 0:
                print(f"   ✅ Port 8080 is open and listening")
            else:
                print(f"   ❌ Port 8080 is not accessible")
    except Exception as e:
        print(f"   ❌ Port test failed: {e}")
    
    # Firewall check hint
    print(f"\n💡 TROUBLESHOOTING TIPS:")
    print(f"   1. Make sure Robot Gym system is running (python ./main.py)")
    print(f"   2. Check firewall: sudo ufw allow 8080")
    print(f"   3. Verify same network: ping {current_ip}")
    print(f"   4. Test locally first: curl http://127.0.0.1:8080")
    
    print(f"\n✅ Test complete!")

if __name__ == "__main__":
    test_connection()