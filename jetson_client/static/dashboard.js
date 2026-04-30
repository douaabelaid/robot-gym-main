/* dashboard.js — Real-time Fitness Coach dashboard */

let prevRepCount = 0;

// ── SSE connection ─────────────────────────────────────────────────────────
function connectSSE() {
  const evtSource = new EventSource('/stream');

  evtSource.onopen = () => {
    setServerStatus(true);
    document.getElementById('videoOverlay').classList.remove('visible');
  };

  evtSource.onerror = () => {
    setServerStatus(false);
    document.getElementById('videoOverlay').classList.add('visible');
    setTimeout(connectSSE, 3000);
    evtSource.close();
  };

  evtSource.onmessage = (e) => {
    try {
      const d = JSON.parse(e.data);
      updateDashboard(d);
    } catch (_) {}
  };
}

// ── Dashboard update ───────────────────────────────────────────────────────
function updateDashboard(d) {
  // Rep counter
  const repEl = document.getElementById('repCount');
  if (d.rep_count !== prevRepCount) {
    repEl.classList.remove('pulse');
    void repEl.offsetWidth;  // reflow
    repEl.classList.add('pulse');
    prevRepCount = d.rep_count;
  }
  repEl.textContent = d.rep_count;
  document.getElementById('statReps').textContent = d.rep_count;

  // Exercise
  document.getElementById('exerciseBadge').textContent = d.exercise.toUpperCase();

  // Lock status
  document.getElementById('lockStatus').textContent = d.locked ? '🔒 LOCKED' : '🔓 UNLOCKED';

  // Session timer
  const m = String(Math.floor(d.session_secs / 60)).padStart(2, '0');
  const s = String(d.session_secs % 60).padStart(2, '0');
  document.getElementById('sessionTimer').textContent = `${m}:${s}`;

  // Phase
  const phaseEl = document.getElementById('phaseBadge');
  phaseEl.textContent = (d.phase || 'IDLE').toUpperCase();
  phaseEl.className = 'phase-badge phase-' + (d.phase || 'idle').toLowerCase();

  // Errors
  const errorCard = document.getElementById('errorCard');
  if (d.errors && d.errors.length > 0) {
    errorCard.style.display = 'block';
    document.getElementById('errorText').textContent =
      d.errors.map(e => e.replace(/_/g, ' ').toUpperCase()).join(' | ');
    // re-trigger flash animation
    errorCard.classList.remove('error-card-anim');
    void errorCard.offsetWidth;
    errorCard.classList.add('error-card-anim');
  } else {
    errorCard.style.display = 'none';
  }

  // Angles
  const angleKeys = ['avg_knee', 'left_hip', 'right_hip', 'avg_elbow', 'back'];
  angleKeys.forEach(key => {
    const el = document.getElementById('ang-' + key);
    if (el) {
      const val = d.angles && d.angles[key];
      el.textContent = (val !== undefined && val !== null) ? Math.round(val) + '°' : '—';
    }
  });

  // FPS
  document.getElementById('fpsBadge').textContent = Math.round(d.fps || 0);

  // Stats
  document.getElementById('statFeedbacks').textContent = d.total_feedbacks || 0;
}

// ── Feedback log (poll every 3s) ───────────────────────────────────────────
function fetchFeedbackLog() {
  fetch('/api/feedback_log')
    .then(r => r.json())
    .then(log => {
      const list = document.getElementById('feedbackList');
      list.innerHTML = '';
      log.slice().reverse().forEach(item => {
        const li = document.createElement('li');
        li.className = item.type || '';
        li.innerHTML = `<span class="fb-time">${item.timestamp}</span><span class="fb-msg">${item.message}</span>`;
        list.appendChild(li);
      });
    })
    .catch(() => {});
}

// ── Commands ───────────────────────────────────────────────────────────────
function sendCmd(cmd) {
  fetch('/api/command', {
    method:  'POST',
    headers: {'Content-Type': 'application/json'},
    body:    JSON.stringify({ cmd })
  }).catch(() => {});
}

function setExercise(exercise) {
  fetch('/api/command', {
    method:  'POST',
    headers: {'Content-Type': 'application/json'},
    body:    JSON.stringify({ cmd: 'set_exercise', exercise })
  }).catch(() => {});
}

// ── Server / Ollama status ─────────────────────────────────────────────────
function setServerStatus(online) {
  const dot   = document.getElementById('serverDot');
  const label = document.getElementById('serverLabel');
  dot.className   = 'status-dot ' + (online ? 'online' : 'offline');
  label.textContent = online ? 'Server Online' : 'Server Offline';
}

function pollOllamaStatus() {
  fetch('/health')
    .then(r => r.json())
    .then(d => {
      const dot   = document.getElementById('ollamaDot');
      const label = document.getElementById('ollamaLabel');
      dot.className     = 'status-dot ollama-dot ' + (d.ollama ? 'online' : 'offline');
      label.textContent = d.ollama ? 'Ollama ✓' : 'Ollama ✗';
    })
    .catch(() => {});
}

// ── Init ───────────────────────────────────────────────────────────────────
connectSSE();
fetchFeedbackLog();
setInterval(fetchFeedbackLog, 3000);
setInterval(pollOllamaStatus, 5000);
pollOllamaStatus();