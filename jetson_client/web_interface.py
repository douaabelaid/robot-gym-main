"""
web_interface.py — Fitness Coach Web Dashboard
Professional UI - Clean & Modern
Includes Analysis page for post-session breakdown
"""

import io
import json
import os
import queue
import socket
import threading
import time

try:
    import qrcode
    _QRCODE_AVAILABLE = True
except ImportError:
    _QRCODE_AVAILABLE = False

from flask import Flask, Response, jsonify, render_template_string, request, stream_with_context

_HERE = os.path.dirname(os.path.abspath(__file__))
SESSIONS_FILE = os.path.join(_HERE, 'sessions.json')


def get_local_ip():
    return "10.37.139.83"


def load_sessions():
    try:
        if os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return []


class AppState:
    def __init__(self):
        self.data = {
            'rep_count':       0,
            'exercise':        'squat',
            'phase':           'idle',
            'errors':          [],
            'angles':          {},
            'fps':             0,
            'locked':          False,
            'session_secs':    0,
            'total_feedbacks': 0,
            'ai_ready':        False,
            'user_id':         '',
            'body_visible':    False,
            'last_session_available': False,
        }
        self.command_queue = queue.Queue()
        self.feedback_log  = []
        self.frame_data    = None
        self.lock          = threading.Lock()

    def update(self, new_data):
        with self.lock:
            self.data.update(new_data)

    def get_snapshot(self):
        with self.lock:
            return self.data.copy()

    def add_feedback(self, msg_type: str, message: str):
        with self.lock:
            self.feedback_log.append({
                'timestamp': time.strftime('%H:%M:%S'),
                'type':      msg_type,
                'message':   message
            })
            if len(self.feedback_log) > 100:
                self.feedback_log.pop(0)


class WebInterface:
    def __init__(self, app_state: AppState, config: dict = None):
        self.app_state = app_state
        self.config    = config or {}
        self.port      = self.config.get('port', 8080)
        self.host      = self.config.get('host', '0.0.0.0')
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'fitness-coach-2025'
        self._setup_routes()
        self.server_thread = None
        self.running       = False

    def _setup_routes(self):

        @self.app.route('/')
        def dashboard():
            return render_template_string(DASHBOARD_HTML)

        @self.app.route('/video_feed')
        def video_feed():
            return Response(
                self._generate_frames(),
                mimetype='multipart/x-mixed-replace; boundary=frame'
            )

        @self.app.route('/stream')
        def stream():
            return Response(
                stream_with_context(self._generate_events()),
                mimetype='text/event-stream'
            )

        @self.app.route('/api/status')
        def api_status():
            return jsonify(self.app_state.get_snapshot())

        @self.app.route('/api/feedback_log')
        def api_feedback_log():
            with self.app_state.lock:
                return jsonify(self.app_state.feedback_log.copy())

        @self.app.route('/api/command', methods=['POST'])
        def api_command():
            try:
                data = request.get_json() or {}
                self.app_state.command_queue.put(data)
                return jsonify({'status': 'ok'})
            except Exception as e:
                return jsonify({'error': str(e)}), 400

        @self.app.route('/health')
        def health():
            data = self.app_state.get_snapshot()
            return jsonify({
                'status':   'ok',
                'ai_model': data.get('ai_ready', False)
            })

        @self.app.route('/api/summary')
        def api_summary():
            user_id  = request.args.get('user', '')
            sessions = load_sessions()
            if user_id:
                sessions = [s for s in sessions if s.get('user_id', '') == user_id]
            if not sessions:
                return jsonify({
                    'summary':  'No sessions yet. Complete a workout first!',
                    'sessions': []
                })
            last = sessions[-1]
            return jsonify({
                'summary':  last.get('summary', 'No summary available.'),
                'sessions': sessions[-20:]
            })

        @self.app.route('/history')
        def history_page():
            return render_template_string(HISTORY_HTML)

        @self.app.route('/analysis')
        def analysis_page():
            return render_template_string(ANALYSIS_HTML)
        
        @self.app.route('/api/analysis')
        def api_analysis():
            user_id = request.args.get('user', '')
            sessions = load_sessions()
            
            if user_id:
                sessions = [s for s in sessions if s.get('user_id', '') == user_id]
            
            if not sessions:
                return jsonify({
                    'error': 'No sessions found',
                    'message': 'Complete a workout first to see analysis!'
                })
            
            last_session = sessions[-1]
            
            from session_tracker import generate_next_session_tips
            tips = generate_next_session_tips(last_session)
            
            return jsonify({
                'session': last_session,
                'tips': tips,
                'total_sessions': len(sessions)
            })

        @self.app.route('/api/test_connection')
        def test_connection():
            \"\"\"Test endpoint for connectivity check.\"\"\"
            return jsonify({
                'status': 'connected',
                'server_time': time.time(),
                'server_ip': get_local_ip(),
                'message': 'Connection successful!'
            })

        @self.app.route('/qr')
        def qr_code():
            if not _QRCODE_AVAILABLE:
                return "QR code generation not available", 500
            local_ip = get_local_ip()
            url = f"http://{local_ip}:{self.port}"
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(url)
            qr.make(fit=True)
            img    = qr.make_image(fill_color="black", back_color="white")
            img_io = io.BytesIO()
            img.save(img_io, 'PNG')
            img_io.seek(0)
            return Response(img_io.getvalue(), mimetype='image/png')

    def _generate_frames(self):
        while self.running:
            if self.app_state.frame_data:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' +
                       self.app_state.frame_data + b'\r\n')
            time.sleep(0.033)

    def _generate_events(self):
        while self.running:
            data = self.app_state.get_snapshot()
            yield f"data: {json.dumps(data)}\n\n"
            time.sleep(0.5)

    def push_frame(self, frame_bytes):
        self.app_state.frame_data = frame_bytes

    def start(self):
        self.running = True
        self.server_thread = threading.Thread(
            target=self._run_server, daemon=True)
        self.server_thread.start()
        if _QRCODE_AVAILABLE:
            self._print_qr_info()

    def _run_server(self):
        self.app.run(
            host=self.host, port=self.port,
            debug=False, threaded=True, use_reloader=False
        )

    def _print_qr_info(self):
        local_ip = get_local_ip()
        url = f"http://{local_ip}:{self.port}"
        print(f"📱 Web Dashboard: {url}")
        print(f"🔗 QR Code: {url}/qr")

    def stop(self):
        self.running = False


# =============================================================================
# DASHBOARD HTML
# =============================================================================
DASHBOARD_HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>FITNESS COACH</title>
  <style>
    :root {
      --main: #294059;
      --accent: #0077b6;
      --primary: #58b368;
      --danger: #ed254e;
      --warn: #f9dc5c;
      --text-dark: #23272b;
      --soft-bg: #f9fafb;
    }
    * { margin:0; padding:0; box-sizing:border-box; }
    body {
      font-family: "Segoe UI", Arial, sans-serif;
      background: var(--soft-bg);
      min-height: 100vh;
      color: var(--text-dark);
    }
    .container { max-width:1080px; margin:24px auto; padding:0 18px; }

    .header {
      background: var(--main);
      color: #fff;
      padding: 28px 28px 18px 28px;
      border-radius: 16px;
      box-shadow: 0 4px 14px rgba(41,64,89,0.13);
      margin-bottom: 28px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .title {
      font-size: 2rem;
      font-weight: 700;
      letter-spacing: 0.02em;
      color: #fff;
    }
    .subtitle {
      font-size: 0.9rem;
      color: #a0b4c8;
      margin-top: 4px;
    }
    .status-bar {
      display: flex;
      gap: 14px;
      margin-top: 12px;
    }
    .status-item {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 0.88rem;
      color: #c8d8e8;
    }
    .status-dot {
      width: 9px; height: 9px;
      border-radius: 50%;
      background: #666;
    }
    .status-dot.ok     { background: var(--primary); }
    .status-dot.warn   { background: var(--warn); }
    .status-dot.danger { background: var(--danger); }

    .user-badge {
      background: rgba(255,255,255,0.12);
      border: 1px solid rgba(255,255,255,0.22);
      border-radius: 40px;
      padding: 8px 18px 8px 10px;
      display: none;
      align-items: center;
      gap: 10px;
      color: #fff;
    }
    .user-badge.show { display: flex; }
    .user-avatar {
      background: var(--primary);
      color: #fff;
      border-radius: 50%;
      width: 34px; height: 34px;
      display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 1rem;
    }
    .user-name { font-weight: 600; font-size: 0.95rem; }
    .user-sub  { font-size: 0.74rem; color: #a0b4c8; }

    .main-grid {
      display: flex;
      gap: 24px;
      align-items: flex-start;
    }
    @media (max-width: 820px) { .main-grid { flex-direction: column; } }

    .card {
      background: #fff;
      border-radius: 14px;
      box-shadow: 0 2px 14px rgba(41,64,89,0.08);
      padding: 22px;
      margin-bottom: 0;
    }

    .video-section { flex: 1.2; }
    .video-container {
      width: 100%;
      border-radius: 12px;
      overflow: hidden;
      background: #111;
      position: relative;
      aspect-ratio: 4/3;
      box-shadow: 0 4px 24px rgba(41,64,89,0.18);
    }
    .video-stream { width:100%; height:100%; object-fit:cover; display:block; }
    .body-status {
      position: absolute;
      bottom: 10px; left: 50%;
      transform: translateX(-50%);
      background: rgba(41,64,89,0.72);
      color: #fff;
      border-radius: 20px;
      padding: 5px 18px;
      font-size: 0.88rem;
      font-weight: 600;
      white-space: nowrap;
      pointer-events: none;
    }
    .body-status.visible     { background: rgba(88,179,104,0.88); }
    .body-status.not-visible { background: rgba(237,37,78,0.82); }

    .stats-panel { flex: 1; display: flex; flex-direction: column; gap: 16px; }

    .rep-box {
      text-align: center;
      padding: 10px 0 4px 0;
    }
    .rep-number {
      font-size: 4rem;
      font-weight: 900;
      color: var(--primary);
      line-height: 1;
      letter-spacing: 0.04em;
    }
    .rep-label {
      font-size: 0.85rem;
      font-weight: 700;
      color: #888;
      letter-spacing: 0.12em;
      margin-top: 4px;
    }

    .badges-row {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    .ex-badge {
      background: #e8f4fd;
      color: var(--accent);
      font-weight: 700;
      border-radius: 20px;
      padding: 5px 16px;
      font-size: 0.92rem;
      letter-spacing: 0.06em;
    }
    .phase-badge {
      border-radius: 20px;
      padding: 5px 14px;
      font-size: 0.88rem;
      font-weight: 700;
      letter-spacing: 0.04em;
    }
    .phase-idle        { background:#f0f0f0;  color:#888; }
    .phase-descending  { background:#daeeff; color:#0077b6; }
    .phase-ascending   { background:#e6faec; color:#2d8c4e; }
    .phase-bottom      { background:#fff3e0; color:#e07b20; }
    .phase-top         { background:#e6faec; color:#2d8c4e; }
    .phase-starting    { background:#daeeff; color:#0077b6; }

    .error-card {
      background: #fff0f3;
      border-left: 4px solid var(--danger);
      color: var(--danger);
      border-radius: 8px;
      padding: 10px 16px;
      font-weight: 700;
      font-size: 0.92rem;
      display: none;
    }

    .angles-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .angle-item {
      background: #f4faf5;
      border-radius: 10px;
      padding: 10px 6px;
      text-align: center;
    }
    .angle-label { font-size:0.73rem; color:#888; font-weight:600;
                   letter-spacing:0.08em; margin-bottom:4px; }
    .angle-value { font-size:1.22rem; font-weight:800; color:var(--primary); }

    .controls {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .btn {
      padding: 12px 6px;
      border: none;
      border-radius: 10px;
      font-size: 0.95rem;
      font-weight: 700;
      cursor: pointer;
      transition: opacity 0.15s, transform 0.12s;
      letter-spacing: 0.03em;
    }
    .btn:active { transform: scale(0.97); }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .btn-lock    { background: #fff3cd; color: #856404; }
    .btn-start   { background: var(--primary); color: #fff; }
    .btn-unlock  { background: #e8f4fd; color: var(--accent); }
    .btn-reset   { background: #fde8ec; color: var(--danger); }
    .btn-refresh { background: #f0f0f0; color: #555; }

    .ex-selector {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    .btn-ex {
      background: #fff;
      border: 1.5px solid #c8dff2;
      color: var(--accent);
      padding: 9px 4px;
      border-radius: 9px;
      font-size: 0.88rem;
      font-weight: 700;
      cursor: pointer;
      transition: background 0.15s, color 0.15s;
      letter-spacing: 0.06em;
    }
    .btn-ex:hover { background: var(--accent); color:#fff; border-color:var(--accent); }

    .history-row {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
      margin-top: 8px;
    }
    .btn-history {
      background: var(--main);
      color: #fff;
      padding: 9px 22px;
      border-radius: 9px;
      border: none;
      font-size: 0.92rem;
      font-weight: 700;
      cursor: pointer;
      transition: background 0.15s;
      letter-spacing: 0.03em;
    }
    .btn-history:hover { background: var(--accent); }
    .btn-history:disabled { opacity: 0.5; cursor: not-allowed; }
    .btn-analysis {
      background: var(--primary);
      color: #fff;
    }
    .btn-analysis:hover { background: #4a9c5a; }

    .pulse { animation: pulse 0.55s ease-in-out; }
    @keyframes pulse { 0%,100%{transform:scale(1);} 50%{transform:scale(1.1);} }
  </style>
</head>
<body>
<div class="container">

  <div class="header">
    <div>
      <div class="title">FITNESS COACH</div>
      <div class="subtitle">AI-Powered Movement Analysis</div>
      <div class="status-bar">
        <div class="status-item">
          <span class="status-dot ok" id="serverDot"></span>
          <span id="serverLabel">Jetson Online</span>
        </div>
        <div class="status-item">
          <span class="status-dot" id="aiDot"></span>
          <span id="aiLabel">AI Model</span>
        </div>
      </div>
    </div>
    <div class="user-badge" id="userBadge">
      <div class="user-avatar" id="userAvatar">?</div>
      <div>
        <div class="user-name" id="userNameDisplay">Athlete</div>
        <div class="user-sub">Active session</div>
      </div>
    </div>
  </div>

  <div class="main-grid">

    <div class="card video-section">
      <div class="video-container">
        <img src="/video_feed" alt="Live Feed" class="video-stream"/>
        <div class="body-status not-visible" id="bodyStatus">
          Stand in frame
        </div>
      </div>
    </div>

    <div class="stats-panel">

      <div class="card rep-box">
        <div class="rep-number" id="repCount">0</div>
        <div class="rep-label">REPETITIONS</div>
      </div>

      <div class="card" style="padding:16px 18px">
        <div class="badges-row">
          <span class="ex-badge" id="exerciseBadge">SQUAT</span>
          <span class="phase-badge phase-idle" id="phaseBadge">IDLE</span>
        </div>
        <div class="error-card" id="errorCard" style="margin-top:12px">
          <span id="errorText"></span>
        </div>
      </div>

      <div class="card" style="padding:16px 18px">
        <div style="font-size:0.78rem;font-weight:700;color:#aaa;
                    letter-spacing:0.1em;margin-bottom:10px">JOINT ANGLES</div>
        <div class="angles-grid">
          <div class="angle-item">
            <div class="angle-label">AVG KNEE</div>
            <div class="angle-value" id="ang-avg_knee">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">LEFT HIP</div>
            <div class="angle-value" id="ang-left_hip">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">RIGHT HIP</div>
            <div class="angle-value" id="ang-right_hip">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">BACK</div>
            <div class="angle-value" id="ang-back">—</div>
          </div>
        </div>
      </div>

      <div class="card" style="padding:16px 18px">
        <div style="font-size:0.78rem;font-weight:700;color:#aaa;
                    letter-spacing:0.1em;margin-bottom:10px">CONTROLS</div>
        <div class="controls" style="margin-bottom:10px">
          <button class="btn btn-lock" id="lockBtn" onclick="handleLock()">
            LOCK
          </button>
          <button class="btn btn-unlock" onclick="sendCmd('unlock')">
            UNLOCK
          </button>
          <button class="btn btn-reset" onclick="handleReset()">
            RESET
          </button>
          <button class="btn btn-refresh" onclick="location.reload()">
            REFRESH
          </button>
        </div>
        <div style="font-size:0.78rem;font-weight:700;color:#aaa;
                    letter-spacing:0.1em;margin:12px 0 8px 0">EXERCISE</div>
        <div class="ex-selector">
          <button class="btn-ex" onclick="setExercise('squat')">SQUAT</button>
          <button class="btn-ex" onclick="setExercise('pushup')">PUSHUP</button>
          <button class="btn-ex" onclick="setExercise('lunge')">LUNGE</button>
          <button class="btn-ex" onclick="setExercise('plank')">PLANK</button>
        </div>
        <div class="history-row">
          <button class="btn-history btn-analysis" id="analysisBtn" 
                  onclick="goToAnalysis()" disabled>
            ANALYSIS
          </button>
          <button class="btn-history"
                  onclick="window.location='/history'+(currentUserId?'?user='+currentUserId:'')">
            SESSION HISTORY
          </button>
        </div>
      </div>

    </div>
  </div>
</div>

<script>
let prevRepCount  = 0;
let isLocked      = false;
let currentUserId = '';

function connectSSE() {
  const es = new EventSource('/stream');
  es.onopen    = () => setServerStatus(true);
  es.onerror   = () => { setServerStatus(false); setTimeout(connectSSE,3000); es.close(); };
  es.onmessage = e => { try { updateDashboard(JSON.parse(e.data)); } catch(_){} };
}

function updateDashboard(d) {
  const repEl = document.getElementById('repCount');
  if (d.rep_count !== prevRepCount) {
    repEl.classList.remove('pulse'); void repEl.offsetWidth;
    repEl.classList.add('pulse'); prevRepCount = d.rep_count;
  }
  repEl.textContent = d.rep_count;

  document.getElementById('exerciseBadge').textContent = d.exercise.toUpperCase();

  const ph = document.getElementById('phaseBadge');
  ph.textContent = (d.phase||'IDLE').toUpperCase();
  ph.className   = 'phase-badge phase-'+(d.phase||'idle').toLowerCase();

  const ec = document.getElementById('errorCard');
  if (d.errors && d.errors.length) {
    ec.style.display = 'block';
    document.getElementById('errorText').textContent =
      d.errors.map(e => e.replace(/_/g,' ').toUpperCase()).join('  |  ');
  } else { ec.style.display = 'none'; }

  ['avg_knee','left_hip','right_hip','back'].forEach(k => {
    const el  = document.getElementById('ang-'+k);
    if (!el) return;
    const val = d.angles && d.angles[k];
    el.textContent = (val != null) ? Math.round(val)+'deg' : '--';
  });

  const bs = document.getElementById('bodyStatus');
  if (d.body_visible) {
    bs.textContent = 'Full body detected';
    bs.className   = 'body-status visible';
  } else {
    bs.textContent = 'Stand in frame';
    bs.className   = 'body-status not-visible';
  }

  if (d.locked !== isLocked) { 
    isLocked = d.locked; 
    updateLockUI(d.locked, d.user_id||''); 
    updateAnalysisButton(!d.locked);
  }
  if (d.user_id && d.user_id !== currentUserId) { 
    currentUserId = d.user_id; 
    updateUserBadge(d.user_id); 
  }
}

function updateLockUI(locked, userId) {
  const btn = document.getElementById('lockBtn');
  if (locked) {
    btn.textContent = 'SESSION ACTIVE';
    btn.className   = 'btn btn-start';
    btn.onclick     = null;
    btn.disabled    = true;
    updateUserBadge(userId);
  } else {
    btn.textContent = 'LOCK';
    btn.className   = 'btn btn-lock';
    btn.onclick     = handleLock;
    btn.disabled    = false;
    document.getElementById('userBadge').classList.remove('show');
    currentUserId = '';
  }
}

function updateUserBadge(userId) {
  if (!userId) { document.getElementById('userBadge').classList.remove('show'); return; }
  const shortId = userId.replace('user_','').substring(0,6);
  document.getElementById('userAvatar').textContent = shortId.substring(0,2).toUpperCase();
  document.getElementById('userNameDisplay').textContent = 'Athlete #'+shortId;
  document.getElementById('userBadge').classList.add('show');
  currentUserId = userId;
}

function updateAnalysisButton(enabled) {
  const btn = document.getElementById('analysisBtn');
  if (!btn) return;
  
  fetch('/api/summary').then(r=>r.json()).then(d => {
    const hasSessions = d.sessions && d.sessions.length > 0;
    if (hasSessions && enabled) {
      btn.disabled = false;
    } else {
      btn.disabled = true;
    }
  }).catch(() => {
    btn.disabled = true;
  });
}

function goToAnalysis() {
  window.location='/analysis'+(currentUserId?'?user='+currentUserId:'');
}

function handleLock() { sendCmd('lock'); }
function handleReset() {
  sendCmd('reset');
  document.getElementById('userBadge').classList.remove('show');
  currentUserId = '';
  updateLockUI(false,'');
}
function sendCmd(cmd) {
  fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({cmd})}).catch(()=>{});
}
function setExercise(exercise) {
  fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({cmd:'set_exercise',exercise})}).catch(()=>{});
}
function setServerStatus(online) {
  document.getElementById('serverDot').className='status-dot ok';
  document.getElementById('serverLabel').textContent='Jetson Online';
}
function pollAiStatus() {
  fetch('/health').then(r=>r.json()).then(d=>{
    document.getElementById('aiDot').className='status-dot '+(d.ai_model?'ok':'');
    document.getElementById('aiLabel').textContent=d.ai_model?'AI Ready':'Rule-Based AI';
  }).catch(()=>{});
}

connectSSE();
setInterval(pollAiStatus,5000);
pollAiStatus();
updateAnalysisButton(true);
</script>
</body>
</html>'''


# =============================================================================
# HISTORY HTML
# =============================================================================
HISTORY_HTML = '''<!DOCTYPE html>
<html><head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Session History</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body {
  font-family:"Segoe UI",Arial,sans-serif;
  background:#f4f7fb;
  min-height:100vh;
  color:#23272b;
}
.topbar {
  background:#294059;
  color:#fff;
  padding:22px 28px;
  display:flex;
  align-items:center;
  justify-content:space-between;
  box-shadow:0 2px 10px rgba(41,64,89,0.13);
}
.topbar h1 { font-size:1.5rem; font-weight:700; }
.topbar .sub { font-size:0.85rem; color:#a0b4c8; margin-top:3px; }
.back-btn {
  background:rgba(255,255,255,0.12);
  border:1px solid rgba(255,255,255,0.22);
  color:#fff;
  padding:8px 20px;
  border-radius:8px;
  text-decoration:none;
  font-weight:600;
  font-size:0.9rem;
  transition:background 0.15s;
}
.back-btn:hover { background:rgba(255,255,255,0.22); }
.container { max-width:900px; margin:28px auto; padding:0 18px; }
.user-tag {
  display:inline-flex;
  align-items:center;
  gap:8px;
  background:#fff;
  border:1.5px solid #58b368;
  border-radius:30px;
  padding:7px 20px;
  color:#294059;
  font-weight:700;
  font-size:0.95rem;
  margin-bottom:22px;
  box-shadow:0 1px 6px rgba(41,64,89,0.07);
}
.card {
  background:#fff;
  border-radius:14px;
  box-shadow:0 2px 12px rgba(41,64,89,0.07);
  padding:22px;
  margin-bottom:18px;
}
.card-title {
  font-size:0.78rem;
  font-weight:700;
  color:#aaa;
  letter-spacing:0.1em;
  margin-bottom:14px;
}
.chart-row {
  display:flex;
  gap:8px;
  align-items:flex-end;
  height:100px;
}
.bar-wrap {
  flex:1;
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:flex-end;
}
.bar {
  width:100%;
  background:linear-gradient(180deg,#58b368,#0077b6);
  border-radius:5px 5px 0 0;
  min-height:4px;
  transition:height 0.4s;
}
.bar-val  { font-size:0.72rem; font-weight:700; color:#294059; margin-top:3px; }
.bar-date { font-size:0.62rem; color:#aaa; margin-top:1px; text-align:center; }
.badges { display:flex; gap:7px; flex-wrap:wrap; margin-bottom:12px; }
.badge {
  padding:3px 12px;
  border-radius:12px;
  font-size:0.78rem;
  font-weight:700;
}
.b-date { background:#eee; color:#555; }
.b-ex   { background:#e8f4fd; color:#0077b6; }
.b-reps { background:#e6faec; color:#2d8c4e; }
.b-dur  { background:#f0f0f0; color:#555; }
.summary {
  font-size:0.82rem;
  line-height:1.75;
  white-space:pre-wrap;
  font-family:monospace;
  color:#444;
  background:#f9fafb;
  border-radius:8px;
  padding:12px 14px;
  margin-top:10px;
}
.no-data {
  text-align:center;
  color:#aaa;
  margin-top:60px;
  font-size:1.1rem;
}
</style>
</head>
<body>
<div class="topbar">
  <div>
    <h1>Session History</h1>
    <div class="sub">AI Robot Gym — Progress Analysis</div>
  </div>
  <a href="/" class="back-btn">Back to Dashboard</a>
</div>

<div class="container">
  <div id="content"><p class="no-data">Loading...</p></div>
</div>

<script>
const params = new URLSearchParams(window.location.search);
const userId = params.get('user') || '';
const apiUrl = '/api/summary' + (userId ? '?user='+encodeURIComponent(userId) : '');

fetch(apiUrl).then(r=>r.json()).then(data => {
  const sessions = data.sessions || [];
  const content  = document.getElementById('content');
  if (!sessions.length) {
    content.innerHTML = '<p class="no-data">No sessions yet.<br>Complete a workout to see your progress here.</p>';
    return;
  }
  let html = '';
  if (userId) {
    html += '<div class="user-tag">Athlete #' +
            userId.replace('user_','').substring(0,6) +
            ' &nbsp;|&nbsp; ' + sessions.length + ' sessions</div>';
  }
  const maxReps = Math.max(...sessions.map(s=>s.rep_count||0), 1);
  html += '<div class="card"><div class="card-title">REPS PER SESSION</div><div class="chart-row">';
  sessions.slice(-12).forEach(s => {
    const h    = Math.max(((s.rep_count||0)/maxReps*86), 4);
    const date = (s.date||'').slice(5,10);
    html += '<div class="bar-wrap">' +
            '<div class="bar" style="height:'+h+'px"></div>' +
            '<div class="bar-val">'+(s.rep_count||0)+'</div>' +
            '<div class="bar-date">'+date+'</div></div>';
  });
  html += '</div></div>';

  const last = sessions[sessions.length-1];
  html += '<div class="card"><div class="card-title">LATEST SESSION</div>' +
          '<div class="badges">' +
          '<span class="badge b-date">'+(last.date||'')+'</span>' +
          '<span class="badge b-ex">'+(last.exercise||'squat').toUpperCase()+'</span>' +
          '<span class="badge b-reps">'+(last.rep_count||0)+' reps</span>' +
          '<span class="badge b-dur">'+Math.floor((last.duration_secs||0)/60)+'m '+
          ((last.duration_secs||0)%60)+'s</span>' +
          '</div>' +
          '<pre class="summary">'+(last.summary||'No summary available.')+'</pre></div>';

  [...sessions].reverse().slice(1).forEach(s => {
    html += '<div class="card">' +
            '<div class="badges">' +
            '<span class="badge b-date">'+(s.date||'')+'</span>' +
            '<span class="badge b-ex">'+(s.exercise||'squat').toUpperCase()+'</span>' +
            '<span class="badge b-reps">'+(s.rep_count||0)+' reps</span>' +
            '<span class="badge b-dur">'+Math.floor((s.duration_secs||0)/60)+'m '+
            ((s.duration_secs||0)%60)+'s</span>' +
            '</div>' +
            '<pre class="summary">'+(s.summary||'')+'</pre></div>';
  });
  content.innerHTML = html;
}).catch(()=>{
  document.getElementById('content').innerHTML =
    '<p class="no-data">Could not load history.</p>';
});
</script>
</body></html>'''


# =============================================================================
# ANALYSIS HTML (NEW!)
# =============================================================================
ANALYSIS_HTML = '''<!DOCTYPE html>
<html><head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Session Analysis</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body {
  font-family:"Segoe UI",Arial,sans-serif;
  background:#f4f7fb;
  min-height:100vh;
  color:#23272b;
}
.topbar {
  background:#294059;
  color:#fff;
  padding:22px 28px;
  display:flex;
  align-items:center;
  justify-content:space-between;
  box-shadow:0 2px 10px rgba(41,64,89,0.13);
}
.topbar h1 { font-size:1.5rem; font-weight:700; }
.topbar .sub { font-size:0.85rem; color:#a0b4c8; margin-top:3px; }
.back-btn {
  background:rgba(255,255,255,0.12);
  border:1px solid rgba(255,255,255,0.22);
  color:#fff;
  padding:8px 20px;
  border-radius:8px;
  text-decoration:none;
  font-weight:600;
  font-size:0.9rem;
  transition:background 0.15s;
}
.back-btn:hover { background:rgba(255,255,255,0.22); }
.container { max-width:900px; margin:28px auto; padding:0 18px; }

.card {
  background:#fff;
  border-radius:14px;
  box-shadow:0 2px 12px rgba(41,64,89,0.07);
  padding:22px;
  margin-bottom:18px;
}
.card-title {
  font-size:0.78rem;
  font-weight:700;
  color:#aaa;
  letter-spacing:0.1em;
  margin-bottom:14px;
}

.session-header {
  display:flex;
  justify-content:space-between;
  align-items:center;
  flex-wrap:wrap;
  gap:10px;
  margin-bottom:18px;
}
.exercise-name {
  font-size:1.8rem;
  font-weight:800;
  color:#294059;
}
.session-date {
  font-size:0.85rem;
  color:#888;
}

.stats-grid {
  display:grid;
  grid-template-columns:repeat(auto-fit, minmax(120px, 1fr));
  gap:12px;
  margin-bottom:18px;
}
.stat-box {
  background:#f9fafb;
  border-radius:10px;
  padding:14px;
  text-align:center;
  border:1.5px solid #e8eef5;
}
.stat-value {
  font-size:2rem;
  font-weight:900;
  color:#58b368;
}
.stat-label {
  font-size:0.7rem;
  color:#888;
  font-weight:600;
  letter-spacing:0.08em;
  margin-top:4px;
}

.error-list {
  display:flex;
  flex-direction:column;
  gap:8px;
}
.error-item {
  display:flex;
  align-items:center;
  gap:10px;
  padding:10px 14px;
  background:#fff5f8;
  border-left:3px solid #ed254e;
  border-radius:6px;
}
.error-icon {
  font-size:1.2rem;
  min-width:24px;
}
.error-text {
  flex:1;
  font-size:0.9rem;
  font-weight:600;
  color:#ed254e;
}
.error-count {
  font-size:0.8rem;
  color:#888;
}

.perfect-form {
  text-align:center;
  padding:20px;
  background:#e6faec;
  border-radius:10px;
  color:#2d8c4e;
  font-size:1.1rem;
  font-weight:700;
}

.angles-grid {
  display:grid;
  grid-template-columns:repeat(auto-fit, minmax(140px, 1fr));
  gap:10px;
}
.angle-box {
  background:#f4faf5;
  border-radius:10px;
  padding:12px;
  text-align:center;
  border:1.5px solid #d0e8d5;
}
.angle-value {
  font-size:1.5rem;
  font-weight:800;
  color:#58b368;
}
.angle-label {
  font-size:0.7rem;
  color:#888;
  font-weight:600;
  letter-spacing:0.08em;
  margin-top:4px;
}

.progress-item {
  padding:10px 14px;
  background:#e8f4fd;
  border-left:3px solid:#0077b6;
  border-radius:6px;
  margin-bottom:8px;
  display:flex;
  align-items:center;
  gap:10px;
}
.progress-icon { font-size:1.2rem; }
.progress-text { font-size:0.9rem; font-weight:600; color:#0077b6; }

.tips-list {
  display:flex;
  flex-direction:column;
  gap:10px;
}
.tip-item {
  padding:12px 16px;
  background:linear-gradient(135deg, #fff9e6 0%, #fff3cc 100%);
  border-left:4px solid #f9dc5c;
  border-radius:8px;
  font-size:0.9rem;
  line-height:1.6;
  color:#856404;
}
.tip-item strong { color:#5a4203; }

.no-data {
  text-align:center;
  color:#aaa;
  margin-top:60px;
  font-size:1.1rem;
}
</style>
</head>
<body>
<div class="topbar">
  <div>
    <h1>Session Analysis</h1>
    <div class="sub">AI-Powered Performance Breakdown</div>
  </div>
  <a href="/" class="back-btn">Back to Dashboard</a>
</div>

<div class="container">
  <div id="content"><p class="no-data">Loading analysis...</p></div>
</div>

<script>
const params = new URLSearchParams(window.location.search);
const userId = params.get('user') || '';
const apiUrl = '/api/analysis' + (userId ? '?user='+encodeURIComponent(userId) : '');

fetch(apiUrl).then(r=>r.json()).then(data => {
  const content = document.getElementById('content');
  
  if (data.error) {
    content.innerHTML = '<p class="no-data">'+data.message+'</p>';
    return;
  }
  
  const s = data.session;
  const tips = data.tips || [];
  
  let html = '';
  
  // Session Header
  html += '<div class="card">' +
          '<div class="session-header">' +
          '<div><div class="exercise-name">' + (s.exercise||'squat').toUpperCase() + '</div>' +
          '<div class="session-date">' + (s.date||'') + '</div></div>' +
          '</div>' +
          '<div class="stats-grid">' +
          '<div class="stat-box"><div class="stat-value">' + (s.rep_count||0) + '</div>' +
          '<div class="stat-label">REPETITIONS</div></div>' +
          '<div class="stat-box"><div class="stat-value">' + Math.floor((s.duration_secs||0)/60) + 'm</div>' +
          '<div class="stat-label">DURATION</div></div>' +
          '<div class="stat-box"><div class="stat-value">' + data.total_sessions + '</div>' +
          '<div class="stat-label">TOTAL SESSIONS</div></div>' +
          '</div></div>';
  
  // Form Errors
  const errors = s.error_counts || {};
  const totalErrors = Object.values(errors).reduce((a,b)=>a+b, 0);
  
  html += '<div class="card"><div class="card-title">FORM ANALYSIS</div>';
  
  if (totalErrors > 0) {
    html += '<div class="error-list">';
    const errorLabels = {
      'knees_inward': 'Knees caving inward',
      'depth_insufficient': 'Insufficient depth',
      'asymmetry': 'Left/right imbalance',
      'back_bent': 'Back rounding',
      'forward_lean': 'Excessive forward lean',
      'hips_too_high': 'Hips too high (plank)',
      'hips_too_low': 'Hips too low (plank)'
    };
    Object.entries(errors).sort((a,b)=>b[1]-a[1]).forEach(([err, count]) => {
      const pct = Math.round(count / s.rep_count * 100);
      const icon = pct > 50 ? '🔴' : pct > 25 ? '🟡' : '🟢';
      const label = errorLabels[err] || err.replace(/_/g,' ');
      html += '<div class="error-item">' +
              '<span class="error-icon">'+icon+'</span>' +
              '<span class="error-text">'+label+'</span>' +
              '<span class="error-count">'+count+'x ('+pct+'%)</span></div>';
    });
    html += '</div>';
  } else {
    html += '<div class="perfect-form">✅ Perfect form! No errors detected</div>';
  }
  html += '</div>';
  
  // Joint Angles
  const angles = s.avg_angles || {};
  if (Object.keys(angles).length > 0) {
    html += '<div class="card"><div class="card-title">JOINT ANGLES</div>' +
            '<div class="angles-grid">';
    Object.entries(angles).forEach(([k, v]) => {
      const label = k.replace(/_/g,' ').toUpperCase();
      html += '<div class="angle-box">' +
              '<div class="angle-value">' + Math.round(v) + '°</div>' +
              '<div class="angle-label">' + label + '</div></div>';
    });
    html += '</div></div>';
  }
  
  // Progress vs Previous
  if (s.prev_session) {
    const prev = s.prev_session;
    html += '<div class="card"><div class="card-title">PROGRESS COMPARISON</div>';
    
    const repDiff = s.rep_count - (prev.rep_count || 0);
    if (repDiff > 0) {
      html += '<div class="progress-item">' +
              '<span class="progress-icon">🆙</span>' +
              '<span class="progress-text">+' + repDiff + ' more reps than last session (' +
              prev.rep_count + ' → ' + s.rep_count + ')</span></div>';
    } else if (repDiff < 0) {
      html += '<div class="progress-item">' +
              '<span class="progress-icon">📉</span>' +
              '<span class="progress-text">' + Math.abs(repDiff) + ' fewer reps (' +
              prev.rep_count + ' → ' + s.rep_count + ')</span></div>';
    }
    
    // Angle comparison
    if (s.exercise === 'squat') {
      const prevKnee = (prev.avg_angles || {}).avg_knee || 0;
      const currKnee = angles.avg_knee || 0;
      if (prevKnee > 0 && currKnee > 0) {
        const kneeDiff = prevKnee - currKnee;
        if (kneeDiff > 3) {
          html += '<div class="progress-item">' +
                  '<span class="progress-icon">✅</span>' +
                  '<span class="progress-text">Depth improved by ' + Math.round(kneeDiff) + '°!</span></div>';
        }
      }
    }
    
    // Error comparison
    const prevErrors = Object.values(prev.error_counts || {}).reduce((a,b)=>a+b, 0);
    if (totalErrors < prevErrors && prevErrors > 0) {
      html += '<div class="progress-item">' +
              '<span class="progress-icon">✅</span>' +
              '<span class="progress-text">Form improved! Fewer errors (' +
              prevErrors + ' → ' + totalErrors + ')</span></div>';
    }
    
    html += '</div>';
  }
  
  // Next Session Tips
  if (tips.length > 0) {
    html += '<div class="card"><div class="card-title">NEXT SESSION RECOMMENDATIONS</div>' +
            '<div class="tips-list">';
    tips.forEach(tip => {
      html += '<div class="tip-item">' + tip + '</div>';
    });
    html += '</div></div>';
  }
  
  content.innerHTML = html;
  
}).catch(err => {
  document.getElementById('content').innerHTML =
    '<p class="no-data">Could not load analysis.<br>' + err + '</p>';
});
</script>
</body></html>'''