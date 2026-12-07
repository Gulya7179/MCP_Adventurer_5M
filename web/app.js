const POLL_MS = 2000;
const CAM_MS = 1200;

const el = (id) => document.getElementById(id);

let camPaused = false;
let camTimer = null;

function fmtTemp(pair) {
  if (!pair || !Array.isArray(pair)) return { cur: '—', tgt: '—' };
  const [cur, tgt] = pair;
  return {
    cur: cur.toFixed(1),
    tgt: tgt > 0 ? tgt.toFixed(0) : '—',
  };
}

function stateClass(state) {
  const s = (state || '').toLowerCase();
  if (s.includes('print') || s.includes('busy') || s.includes('heating')) return 'printing';
  if (s.includes('ready')) return 'ready';
  if (s.includes('error') || s.includes('cancel')) return 'error';
  return '';
}

function renderStatus(data) {
  const dot = el('conn-dot');
  dot.className = 'dot ' + (data.ok ? 'online' : 'offline');

  el('host-label').textContent = data.host || '—';

  const badge = el('state-badge');
  badge.textContent = data.ok ? (data.state || '—') : 'нет связи';
  badge.className = 'state ' + stateClass(data.state);

  const nozzle = fmtTemp(data.nozzle);
  const bed = fmtTemp(data.bed);
  el('nozzle-cur').textContent = nozzle.cur;
  el('nozzle-tgt').textContent = nozzle.tgt;
  el('bed-cur').textContent = bed.cur;
  el('bed-tgt').textContent = bed.tgt;

  const p = data.progress || {};
  const pct = p.percent || 0;
  el('bar').style.width = pct.toFixed(1) + '%';
  el('pct').textContent = pct.toFixed(0) + '%';

  el('cur-file').textContent = data.current_file || '—';
  el('cur-layer').textContent = p.total_layers
    ? `${p.layer} / ${p.total_layers}`
    : '—';
  el('firmware').textContent = data.firmware || '—';
  el('serial').textContent = data.serial || '—';

  const files = data.files || [];
  el('file-count').textContent = files.length;
  const list = el('files');
  list.replaceChildren();
  if (!files.length) {
    const li = document.createElement('li');
    li.className = 'empty';
    li.textContent = data.ok ? 'Файлов нет' : 'Принтер недоступен';
    list.append(li);
  } else {
    for (const path of files) {
      const li = document.createElement('li');
      li.textContent = path;
      list.append(li);
    }
  }

  el('updated').textContent = 'обновлено ' + new Date().toLocaleTimeString('ru-RU');
  updateCamera(data.camera);
}

async function poll() {
  try {
    const res = await fetch('/api/status', { cache: 'no-store' });
    renderStatus(await res.json());
  } catch (err) {
    renderStatus({ ok: false, host: '—' });
  }
}

function updateCamera(available) {
  const img = el('cam');
  const ph = el('cam-placeholder');
  if (!available) {
    img.classList.remove('visible');
    ph.textContent = 'Камера недоступна';
    ph.style.display = 'block';
    return;
  }
  ph.style.display = 'none';
  img.classList.add('visible');
  if (!camTimer && !camPaused) startCamera();
}

function refreshFrame() {
  const img = el('cam');
  const stamp = Date.now();
  img.src = `/api/snapshot?t=${stamp}`;
}

function startCamera() {
  refreshFrame();
  camTimer = setInterval(refreshFrame, CAM_MS);
}

function stopCamera() {
  if (camTimer) {
    clearInterval(camTimer);
    camTimer = null;
  }
}

el('cam-toggle').addEventListener('click', (e) => {
  camPaused = !camPaused;
  e.target.textContent = camPaused ? 'Продолжить' : 'Пауза';
  if (camPaused) stopCamera();
  else startCamera();
});

el('cam').addEventListener('error', () => {
  el('cam').classList.remove('visible');
  const ph = el('cam-placeholder');
  ph.textContent = 'Кадр не получен';
  ph.style.display = 'block';
});

poll();
setInterval(poll, POLL_MS);
