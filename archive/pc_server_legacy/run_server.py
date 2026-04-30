"""
run_server.py — Launch the Fitness Coach web server.
Usage: python pc_server/run_server.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from coaching_engine import app, ollama_alive

if __name__ == '__main__':
    if not ollama_alive():
        print("⚠️  Ollama offline")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)