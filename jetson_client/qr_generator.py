"""
QR Code Generator for Fitness Coach Dashboard
Fixed IP: 10.37.139.83
"""

import qrcode
import socket

def get_local_ip():
    """Fixed IP for consistent access"""
    return "10.37.139.83"

def generate_qr_code():
    """Generate and save QR code"""
    local_ip = get_local_ip()
    url = f"http://{local_ip}:8080"
    
    # Create QR code
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(url)
    qr.make(fit=True)
    
    # Create image
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Save to file
    qr_path = "fitness_coach_qr.png"
    img.save(qr_path)
    
    print(f"QR code generated: {qr_path}")
    print(f"URL: {url}")
    
    return qr_path

if __name__ == "__main__":
    generate_qr_code()
