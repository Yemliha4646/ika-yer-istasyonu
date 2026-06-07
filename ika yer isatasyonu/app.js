'use strict';
/* ═══════════════════════════════════════════════════════
   DGM ŞAHİ · İKA Yer İstasyonu · app.js
   Tek sayfa kontrol merkezi – simülasyon + kontrol mantığı
   ═══════════════════════════════════════════════════════ */

/* ────────── DURUM ────────── */
const S = {
  connected: false,
  mode: 'manual',
  estop: false,
  mission: { running: false, paused: false, t0: null, stage: -1, done: [], shots: 0, hits: 0, penalty: 0 },
  telem: {
    speed: 0, battery: 100, voltage: 24.0, current: 0,
    signal: -60, temp: 25, humidity: 45, pressure: 1013,
    roll: 0, pitch: 0, yaw: 0,
    lat: 39.9208, lon: 32.8541, alt: 850, acc: 1.2,
  },
  lidar: new Float32Array(360),
  waypoints: [],
  path: [],
  map: { zoom: 1, ox: 0, oy: 0, dragging: false, dragStart: null },
  sbus: new Array(16).fill(992),
  joy: { x: 0, y: 0, active: false },
  sim: { t: 0, det: 0 },
  chart: { spd: [], volt: [], curr: [], max: 90 },
  camFrames: [0, 0, 0],
  camFps: [0, 0, 0],
  fpsTimer: 0,
  taret: { pan: 0, tilt: 0, locked: false },
};

/* ────────── DOM ────────── */
const $ = id => document.getElementById(id);
const $$ = sel => document.querySelectorAll(sel);

/* ────────── PARKUR AŞAMALARI ────────── */
const STAGES = [
  { name: 'Su Geçişi',       desc: '≤40 cm su seviyesi', algo: 'EKF' },
  { name: 'Taşlı Yol',       desc: 'Palet stabilizasyonu', algo: 'KISS-ICP' },
  { name: 'Yan Eğim',        desc: 'Devrilme önleme', algo: 'PID' },
  { name: 'Trafik Konileri', desc: 'YOLOv8 tespiti', algo: 'YOLOv8' },
  { name: 'Dik Eğim ↑',      desc: '%45 tırmanma', algo: 'TEB' },
  { name: 'Engebeli Arazi',  desc: 'Süspansiyon + DWA', algo: 'DWA' },
  { name: 'Kayar Engel',     desc: '20 cm/s dinamik engel', algo: 'DWA' },
  { name: 'Atış Bölgesi',    desc: 'Taret + YOLOv8 hedef', algo: 'YOLOv8' },
  { name: 'Dik Eğim ↓',      desc: 'Disk + motor fren', algo: 'PID' },
];

/* ────────── ALGORİTMALAR ────────── */
const ALGOS = [
  { id: 'yolo',  name: 'YOLOv8',       sub: 'Nesne tespiti', on: true },
  { id: 'ekf',   name: 'EKF',          sub: 'Sensör füzyon', on: true },
  { id: 'kiss',  name: 'KISS-ICP',     sub: 'LiDAR odom.', on: false },
  { id: 'teb',   name: 'TEB Planner',  sub: 'Yol planlama', on: false },
  { id: 'dwa',   name: 'DWA',          sub: 'Engel kaçınma', on: false },
  { id: 'pp',    name: 'Pure Pursuit', sub: 'Rota takibi', on: false },
  { id: 'pid',   name: 'PID Ctrl',     sub: 'Kapalı döngü', on: true },
  { id: 'wdg',   name: 'Watchdog',     sub: 'STM32 bekçi', on: true, warn: true },
];

/* ════════════════════ BAŞLANGIC ════════════════════ */
function init() {
  buildStages();
  buildAlgos();
  buildSbus();
  initJoystick();
  resizeCanvases();
  window.addEventListener('resize', resizeCanvases);
  addLog('info', 'DGM ŞAHİ Yer İstasyonu başlatıldı.');
  addLog('info', 'Simülasyon modu aktif. Araç bağlantısı bekleniyor...');
  addLog('info', 'Kısayollar: Ctrl+E = Acil Dur | 1/2/3 = Mod | F = Atiş');
  setMode('manual');
  requestAnimationFrame(loop);
}

/* ────────── Parkur listesi ────────── */
function buildStages() {
  const el = $('stages-list');
  el.innerHTML = STAGES.map((st, i) => `
    <div class="stage-item" id="stage-${i}" data-i="${i}">
      <div class="stage-num">${i + 1}</div>
      <div class="stage-info">
        <div class="stage-name">${st.name}</div>
        <div class="stage-desc">${st.desc}</div>
      </div>
      <div class="stage-badge" id="sb-${i}">BEKL.</div>
    </div>
  `).join('');
}

/* ────────── Algoritma kutuları ────────── */
function buildAlgos() {
  const el = $('algo-grid');
  el.innerHTML = ALGOS.map(a => `
    <div class="algo-item" id="ai-${a.id}" title="${a.sub}">
      <div>
        <div class="algo-name">${a.name}</div>
        <div class="algo-sub">${a.sub}</div>
      </div>
      <div class="algo-dot ${a.on ? (a.warn ? 'warn' : 'on') : ''}" id="ad-${a.id}"></div>
    </div>
  `).join('');

  // Alt bar mini
  const bar = $('algo-bar-mini');
  bar.innerHTML = ALGOS.map(a =>
    `<div class="abm-pill ${a.on ? 'on' : 'off'}" id="abm-${a.id}">${a.name}</div>`
  ).join('');
}

/* ────────── SBUS ────────── */
function buildSbus() {
  const el = $('sbus-mini');
  for (let i = 0; i < 16; i++) {
    el.innerHTML += `
      <div class="sbus-ch" id="sch-${i}">
        <div class="sbus-ch-lbl">CH${i + 1}</div>
        <div class="sbus-ch-val" id="scv-${i}">992</div>
        <div class="sbus-ch-bar"><div class="sbus-ch-fill" id="scf-${i}" style="width:50%"></div></div>
      </div>`;
  }
}

/* ════════════════════ SAAT ════════════════════ */
setInterval(() => {
  const n = new Date();
  $('clock').textContent = [n.getHours(), n.getMinutes(), n.getSeconds()]
    .map(v => String(v).padStart(2, '0')).join(':');
}, 1000);

/* ════════════════════ CANVAS BOYUTLANDIRMA ════════════════════ */
function resizeCanvases() {
  // Harita
  const mapBody = document.querySelector('.map-body');
  if (mapBody) {
    const cv = $('map-cv');
    cv.width = mapBody.clientWidth;
    cv.height = mapBody.clientHeight;
  }
  // Grafik
  const chartCard = document.querySelector('.chart-card');
  if (chartCard) {
    const cv = $('chart-cv');
    cv.width = chartCard.clientWidth - 24;
    cv.height = chartCard.clientHeight - 40;
  }
  // LiDAR
  const lidarCard = document.querySelector('.lidar-card');
  if (lidarCard) {
    const sz = Math.min(lidarCard.clientHeight - 36, lidarCard.clientWidth - 16, 170);
    $('lidar-cv').width = sz;
    $('lidar-cv').height = sz;
  }
  // Kamera 1
  const camWrap = document.querySelector('.cam-card-main .cam-wrap');
  if (camWrap) {
    $('cv1').width = camWrap.clientWidth;
    $('cv1').height = camWrap.clientHeight;
  }
}

/* ════════════════════ TELEMETRİ UI ════════════════════ */
function updateTelemUI() {
  const t = S.telem;

  // Kartlar
  set('tv-spd',  t.speed.toFixed(1));
  set('tv-bat',  Math.round(t.battery));
  set('tv-volt', t.voltage.toFixed(1));
  set('tv-curr', t.current.toFixed(1));
  set('tv-sig',  Math.round(t.signal));
  set('tv-tmp',  t.temp.toFixed(1));

  // Barlar
  width('tf-spd',  Math.min(t.speed / 5, 1) * 100);
  width('tf-bat',  t.battery);
  width('tf-volt', ((t.voltage - 18) / 11) * 100);
  width('tf-curr', Math.min(t.current / 60, 1) * 100);
  width('tf-sig',  Math.max(0, (t.signal + 100) / 40 * 100));
  width('tf-tmp',  Math.min(t.temp / 60, 1) * 100);

  // Batarya rengi
  const bf = $('tf-bat');
  if (bf) bf.className = `tc-fill ${t.battery < 20 ? 'orange' : 'green'}`;

  // IMU arc gauge
  updateArcNeedle('arc-roll',  'ndl-roll',  t.roll);
  updateArcNeedle('arc-pitch', 'ndl-pitch', t.pitch);
  set('iv-roll',  t.roll.toFixed(1) + '°');
  set('iv-pitch', t.pitch.toFixed(1) + '°');
  set('iv-yaw',   t.yaw.toFixed(1) + '°');

  // Pusula
  const needleEl = $('cmp-needle');
  if (needleEl) needleEl.style.transform = `translate(-50%, -100%) rotate(${t.yaw}deg)`;

  // GPS header
  set('gps-lat-h', t.lat.toFixed(5) + '° K');
  set('gps-lon-h', t.lon.toFixed(5) + '° D');
  set('gps-alt-h', Math.round(t.alt) + 'm');

  // Status bar
  set('sb-bat',   `🔋 ${Math.round(t.battery)}%`);
  set('sb-volt',  `⚡ ${t.voltage.toFixed(1)}V`);
  set('sb-speed', `🚗 ${t.speed.toFixed(1)} km/s`);
  set('sb-gps',   `📍 ${t.lat.toFixed(4)}, ${t.lon.toFixed(4)}`);
}

function updateArcNeedle(arcId, needleId, angle) {
  // arc: dasharray=107, middle=53. angle -90..+90 → dashoffset 0..107
  const clamped = Math.max(-90, Math.min(90, angle));
  const offset = 53 - (clamped / 90) * 53;
  const arc = $(arcId);
  if (arc) arc.style.strokeDashoffset = offset;

  // Needle: rotate around bottom center of 80x45 SVG
  const needle = $(needleId);
  if (needle) {
    const rad = (clamped / 90) * (Math.PI / 2);
    const len = 30;
    const bx = 40, by = 42;
    needle.setAttribute('x2', bx + Math.sin(rad) * len);
    needle.setAttribute('y2', by - Math.cos(rad) * len);
  }
}

function set(id, val) { const e = $(id); if (e) e.textContent = val; }
function width(id, pct) { const e = $(id); if (e) e.style.width = Math.max(0, Math.min(100, pct)) + '%'; }

/* ════════════════════ HARİTA ════════════════════ */
function drawMap() {
  const cv = $('map-cv');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  ctx.clearRect(0, 0, W, H);

  const { zoom: z, ox, oy } = S.map;
  ctx.save();
  ctx.translate(W / 2 + ox, H / 2 + oy);
  ctx.scale(z, z);

  // BG
  ctx.fillStyle = '#050810';
  ctx.fillRect(-W * 2, -H * 2, W * 4, H * 4);

  // Grid
  ctx.strokeStyle = 'rgba(245,158,11,0.06)';
  ctx.lineWidth = 0.5;
  for (let i = -30; i <= 30; i++) {
    ctx.beginPath(); ctx.moveTo(i * 40, -H); ctx.lineTo(i * 40, H); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-W, i * 40); ctx.lineTo(W, i * 40); ctx.stroke();
  }

  // Axes
  ctx.strokeStyle = 'rgba(245,158,11,0.12)';
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(-W, 0); ctx.lineTo(W, 0); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(0, -H); ctx.lineTo(0, H); ctx.stroke();

  // Demo parkur outline
  drawParkurPath(ctx);

  // Geçilen rota
  if (S.path.length > 1) {
    ctx.strokeStyle = 'rgba(16,185,129,0.55)';
    ctx.lineWidth = 2;
    ctx.setLineDash([]);
    ctx.beginPath();
    S.path.forEach((p, i) => {
      const mx = (p.lon - S.telem.lon) * 80000;
      const my = -(p.lat - S.telem.lat) * 80000;
      i === 0 ? ctx.moveTo(mx, my) : ctx.lineTo(mx, my);
    });
    ctx.stroke();
  }

  // Yol noktaları
  if (S.waypoints.length > 1) {
    ctx.strokeStyle = 'rgba(59,130,246,0.5)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([6, 3]);
    ctx.beginPath();
    S.waypoints.forEach((wp, i) => {
      i === 0 ? ctx.moveTo(wp.mx, wp.my) : ctx.lineTo(wp.mx, wp.my);
    });
    ctx.stroke();
    ctx.setLineDash([]);
  }
  S.waypoints.forEach((wp, i) => {
    const grd = ctx.createRadialGradient(wp.mx, wp.my, 0, wp.mx, wp.my, 12);
    grd.addColorStop(0, 'rgba(59,130,246,0.35)');
    grd.addColorStop(1, 'transparent');
    ctx.beginPath(); ctx.arc(wp.mx, wp.my, 12, 0, Math.PI * 2);
    ctx.fillStyle = grd; ctx.fill();
    ctx.beginPath(); ctx.arc(wp.mx, wp.my, 5, 0, Math.PI * 2);
    ctx.fillStyle = '#3b82f6'; ctx.fill();
    ctx.fillStyle = '#dde4f0'; ctx.font = 'bold 9px Exo 2'; ctx.textAlign = 'center';
    ctx.fillText(i + 1, wp.mx, wp.my - 9);
  });

  // Araç
  drawVehicle(ctx, 0, 0, S.telem.yaw);

  ctx.restore();
}

function drawParkurPath(ctx) {
  const pts = [
    [-280,200],[-220,150],[-140,80],[-60,30],[40,-20],
    [130,-60],[200,-30],[250,40],[240,130],[160,190],[60,220],[-40,240]
  ];
  ctx.strokeStyle = 'rgba(245,158,11,0.18)';
  ctx.lineWidth = 4;
  ctx.setLineDash([14, 6]);
  ctx.beginPath();
  pts.forEach(([x,y], i) => i === 0 ? ctx.moveTo(x,y) : ctx.lineTo(x,y));
  ctx.stroke();
  ctx.setLineDash([]);
  // Başlangıç/bitiş
  ctx.fillStyle = var_green_25;
  ctx.font = 'bold 10px Exo 2'; ctx.textAlign = 'center';
  ctx.fillText('START', pts[0][0], pts[0][1] - 10);
  ctx.fillStyle = '#ef4444';
  ctx.fillText('FİNİŞ', pts[pts.length-1][0], pts[pts.length-1][1] - 10);
}

const var_green_25 = '#10b981';

function drawVehicle(ctx, x, y, yawDeg) {
  const rad = (yawDeg - 90) * Math.PI / 180;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rad);

  // Glow
  const grd = ctx.createRadialGradient(0, 0, 0, 0, 0, 35);
  grd.addColorStop(0, 'rgba(245,158,11,0.25)');
  grd.addColorStop(1, 'transparent');
  ctx.beginPath(); ctx.arc(0, 0, 35, 0, Math.PI * 2);
  ctx.fillStyle = grd; ctx.fill();

  // Paletler
  ctx.fillStyle = '#3d2b0a';
  ctx.beginPath(); ctx.roundRect(-22, -18, 7, 36, 3); ctx.fill();
  ctx.beginPath(); ctx.roundRect(15, -18, 7, 36, 3); ctx.fill();

  // Gövde
  ctx.fillStyle = '#1a2510';
  ctx.strokeStyle = '#f59e0b';
  ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.roundRect(-14, -16, 28, 32, 4);
  ctx.fill(); ctx.stroke();

  // Ok (ön)
  ctx.fillStyle = '#f59e0b';
  ctx.beginPath();
  ctx.moveTo(0, -22); ctx.lineTo(8, -10); ctx.lineTo(-8, -10);
  ctx.closePath(); ctx.fill();

  // Taret
  ctx.save();
  ctx.rotate(S.taret.pan * Math.PI / 180);
  ctx.fillStyle = '#2a3520';
  ctx.strokeStyle = S.taret.locked ? '#10b981' : '#f59e0b';
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.arc(0, 0, 7, 0, Math.PI * 2);
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = S.taret.locked ? '#10b981' : '#f59e0b';
  ctx.fillRect(-1, -12, 2, 10);
  ctx.restore();

  ctx.restore();
}

// Harita etkileşim
const mapCv = $('map-cv');
mapCv.addEventListener('mousedown', e => {
  S.map.dragging = true;
  S.map.dragStart = { x: e.clientX - S.map.ox, y: e.clientY - S.map.oy };
});
mapCv.addEventListener('mousemove', e => {
  if (!S.map.dragging) return;
  S.map.ox = e.clientX - S.map.dragStart.x;
  S.map.oy = e.clientY - S.map.dragStart.y;
});
mapCv.addEventListener('mouseup', e => {
  if (!S.map.dragging) return;
  S.map.dragging = false;
  const moved = Math.abs(e.clientX - (S.map.dragStart.x + S.map.ox)) +
                Math.abs(e.clientY - (S.map.dragStart.y + S.map.oy));
  if (moved < 5) addWaypoint(e);
});
mapCv.addEventListener('mouseleave', () => { S.map.dragging = false; });
mapCv.addEventListener('wheel', e => {
  e.preventDefault();
  S.map.zoom = Math.max(0.3, Math.min(12, S.map.zoom * (e.deltaY > 0 ? 0.9 : 1.1)));
}, { passive: false });

function addWaypoint(e) {
  const r = mapCv.getBoundingClientRect();
  const mx = (e.clientX - r.left - mapCv.width / 2 - S.map.ox) / S.map.zoom;
  const my = (e.clientY - r.top - mapCv.height / 2 - S.map.oy) / S.map.zoom;
  const lat = S.telem.lat - my / 80000;
  const lon = S.telem.lon + mx / 80000;
  S.waypoints.push({ lat, lon, mx, my });
  addLog('info', `Yol noktası ${S.waypoints.length}: ${lat.toFixed(5)}°, ${lon.toFixed(5)}°`);
  toast('info', `Yol noktası ${S.waypoints.length} eklendi`);
}

window.mz = f => { S.map.zoom = Math.max(0.3, Math.min(12, S.map.zoom * f)); };
window.mr = ()  => { S.map.zoom = 1; S.map.ox = 0; S.map.oy = 0; };
window.clearWpts = () => { S.waypoints = []; addLog('warn', 'Yol noktaları temizlendi.'); };

/* ════════════════════ LiDAR ════════════════════ */
function drawLidar() {
  const cv = $('lidar-cv');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  const cx = W / 2, cy = H / 2, maxR = W / 2 - 4;

  ctx.clearRect(0, 0, W, H);

  // BG
  const bg = ctx.createRadialGradient(cx, cy, 0, cx, cy, maxR);
  bg.addColorStop(0, '#060d18');
  bg.addColorStop(1, '#030608');
  ctx.beginPath(); ctx.arc(cx, cy, maxR + 4, 0, Math.PI * 2);
  ctx.fillStyle = bg; ctx.fill();

  // Rings
  [0.25, 0.5, 0.75, 1].forEach(r => {
    ctx.beginPath(); ctx.arc(cx, cy, maxR * r, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(245,158,11,0.08)';
    ctx.lineWidth = 1; ctx.stroke();
  });

  // Çapraz çizgiler
  for (let i = 0; i < 8; i++) {
    const a = i * Math.PI / 4;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(a) * maxR, cy + Math.sin(a) * maxR);
    ctx.strokeStyle = 'rgba(245,158,11,0.05)';
    ctx.lineWidth = 0.5; ctx.stroke();
  }

  // LiDAR nokta bulutu
  ctx.beginPath();
  for (let a = 0; a < 360; a++) {
    const angle = (a - 90) * Math.PI / 180;
    const r = (1 - Math.min(S.lidar[a] / 5, 1)) * maxR;
    const px = cx + Math.cos(angle) * r;
    const py = cy + Math.sin(angle) * r;
    a === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
  }
  ctx.closePath();
  ctx.fillStyle = 'rgba(16,185,129,0.1)';
  ctx.fill();
  ctx.strokeStyle = 'rgba(16,185,129,0.8)';
  ctx.lineWidth = 1; ctx.stroke();

  // Tarama çizgisi
  const scanAngle = ((S.sim.t * 2) % 360 - 90) * Math.PI / 180;
  const scanGrd = ctx.createLinearGradient(cx, cy,
    cx + Math.cos(scanAngle) * maxR, cy + Math.sin(scanAngle) * maxR);
  scanGrd.addColorStop(0, 'rgba(16,185,129,0.6)');
  scanGrd.addColorStop(1, 'transparent');
  ctx.beginPath(); ctx.moveTo(cx, cy);
  ctx.lineTo(cx + Math.cos(scanAngle) * maxR, cy + Math.sin(scanAngle) * maxR);
  ctx.strokeStyle = scanGrd; ctx.lineWidth = 2; ctx.stroke();

  // Merkez
  ctx.beginPath(); ctx.arc(cx, cy, 4, 0, Math.PI * 2);
  ctx.fillStyle = '#f59e0b'; ctx.fill();
}

/* ════════════════════ KAMERA SİMÜLASYONU ════════════════════ */
const CAM_COLORS = [
  ['#0a1520', '#12201a'],  // cam1
  ['#0a1020', '#101520'],  // cam3
];

function drawCam(id, t) {
  const cv = $(id);
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  const ci = id === 'cv1' ? 0 : 1;

  // Zemin
  const sky = ctx.createLinearGradient(0, 0, 0, H * 0.55);
  sky.addColorStop(0, ci === 0 ? `hsl(${210 + Math.sin(t*0.0008)*8},35%,${7+ci}%)` : '#050c12');
  sky.addColorStop(1, ci === 0 ? '#0c1a14' : '#080f18');
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);

  const gnd = ctx.createLinearGradient(0, H*0.5, 0, H);
  gnd.addColorStop(0, '#12200d');
  gnd.addColorStop(1, '#080e05');
  ctx.fillStyle = gnd; ctx.fillRect(0, H * 0.5, W, H * 0.5);

  // Ufuk çizgisi
  ctx.strokeStyle = 'rgba(16,185,129,0.15)';
  ctx.lineWidth = 1; ctx.setLineDash([8,4]);
  ctx.beginPath(); ctx.moveTo(0, H*0.55); ctx.lineTo(W, H*0.55); ctx.stroke();
  ctx.setLineDash([]);

  // Arazi detayı
  for (let i = 0; i < 8; i++) {
    const bx = ((i * W / 7) + t * (ci === 0 ? 0.06 : 0.04)) % (W + 80) - 40;
    ctx.fillStyle = `rgba(20,38,15,${0.5 + i*0.03})`;
    ctx.beginPath();
    ctx.ellipse(bx, H*0.55 + 15, 50+i*8, 20+i*3, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Taş/kaya
  for (let i = 0; i < 5; i++) {
    const rx = ((i * 130 + t * 0.025) % W);
    ctx.fillStyle = '#1e1e14';
    ctx.beginPath();
    ctx.ellipse(rx, H*0.62 + i*10, 10+i*3, 5+i*2, 0.5, 0, Math.PI * 2);
    ctx.fill();
  }

  // Tarama çizgileri
  for (let y = 0; y < H; y += 3) {
    ctx.fillStyle = 'rgba(0,0,0,0.04)';
    ctx.fillRect(0, y, W, 1);
  }

  // Gürültü
  for (let i = 0; i < 20; i++) {
    ctx.fillStyle = `rgba(255,255,255,${Math.random() * 0.015})`;
    ctx.fillRect(Math.random() * W, Math.random() * H, 1, 1);
  }

  S.camFrames[ci]++;
}

function drawDetOverlay() {
  const overlay = $('det-overlay');
  const cv = $('cv1');
  if (!cv || !overlay) return;

  if (S.sim.det <= 0) {
    overlay.innerHTML = '';
    return;
  }

  const W = cv.clientWidth || cv.width;
  const H = cv.clientHeight || cv.height;
  const LABELS = ['Tabela 60cm', 'Trafik Konisi', 'Hedef', 'Engel'];
  const conf = (0.84 + Math.sin(S.sim.t * 0.01) * 0.1).toFixed(2);
  const cls = LABELS[Math.floor(S.sim.t / 150) % LABELS.length];

  const bw = 90, bh = 70;
  const bx = W * 0.28 + Math.sin(S.sim.t * 0.015) * 12;
  const by = H * 0.25 + Math.cos(S.sim.t * 0.012) * 10;

  overlay.innerHTML = `
    <div class="det-box" style="left:${bx}px;top:${by}px;width:${bw}px;height:${bh}px">
      <div class="det-box-label">${cls} ${conf}</div>
    </div>`;
}

function updateCamFps(now) {
  if (now - S.fpsTimer < 1000) return;
  S.fpsTimer = now;
  [0, 1].forEach((i) => {
    S.camFps[i] = S.camFrames[i];
    S.camFrames[i] = 0;
  });
  set('fps1', S.camFps[0]);
  set('fps3', S.camFps[1]);
}

/* ════════════════════ MOTORLAR & SBUS ════════════════════ */
function updateMotors() {
  const fwd = Math.max(0, S.joy.y < 0 ? -S.joy.y : 0);
  const turn = S.joy.x;
  const lSpeed = Math.max(0, Math.min(1, fwd + turn * 0.4));
  const rSpeed = Math.max(0, Math.min(1, fwd - turn * 0.4));

  const CIRC = 150.8;
  const lRpm = Math.round(lSpeed * 1200);
  const rRpm = Math.round(rSpeed * 1200);

  setCircle('mc-l', lSpeed);
  setCircle('mc-r', rSpeed);
  set('mrpm-l', lRpm);
  set('mrpm-r', rRpm);
  set('mA-l', (S.telem.current * 0.55).toFixed(1) + 'A');
  set('mA-r', (S.telem.current * 0.45).toFixed(1) + 'A');
}

function setCircle(id, pct) {
  const el = $(id);
  if (!el) return;
  const CIRC = 150.8;
  el.style.strokeDashoffset = CIRC - pct * CIRC;
}

function updateSbus() {
  S.sbus[0] = 992 + S.joy.y * 820;
  S.sbus[1] = 992 + S.joy.x * 820;
  S.sbus[4] = S.mode === 'auto' ? 1811 : S.mode === 'rc' ? 1000 : 500;

  for (let i = 0; i < 16; i++) {
    const val = Math.round(S.sbus[i] || 992);
    set(`scv-${i}`, val);
    const pct = ((val - 172) / (1811 - 172)) * 100;
    width(`scf-${i}`, pct);
  }
}

/* ════════════════════ GRAFİK ════════════════════ */
function updateChart() {
  const c = S.chart;
  c.spd.push(S.telem.speed);
  c.volt.push(S.telem.voltage);
  c.curr.push(S.telem.current);
  if (c.spd.length > c.max) { c.spd.shift(); c.volt.shift(); c.curr.shift(); }

  const cv = $('chart-cv');
  if (!cv) return;
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;

  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = '#0c1118';
  ctx.fillRect(0, 0, W, H);

  // Grid
  ctx.strokeStyle = 'rgba(255,255,255,0.04)';
  ctx.lineWidth = 0.5;
  for (let i = 1; i < 4; i++) {
    ctx.beginPath();
    ctx.moveTo(0, H / 4 * i); ctx.lineTo(W, H / 4 * i); ctx.stroke();
  }

  function line(data, color, scale) {
    if (data.length < 2) return;
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.shadowColor = color;
    ctx.shadowBlur = 4;
    ctx.beginPath();
    data.forEach((v, i) => {
      const x = (i / (c.max - 1)) * W;
      const y = H - Math.min(v / scale, 1) * H * 0.88 - 4;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  line(c.spd,  '#3b82f6', 5);
  line(c.volt.map(v => (v - 18) / 7), '#f59e0b', 1);
  line(c.curr, '#ef4444', 60);
}

/* ════════════════════ SİMÜLASYON ════════════════════ */
function simulate() {
  const t = S.sim.t;
  const tel = S.telem;

  if (S.estop) { tel.speed = 0; S.sim.t++; return; }

  // Hareket
  const jFwd  = -S.joy.y;
  const jTurn = S.joy.x;
  const baseSpeed = S.mode === 'auto'
    ? Math.abs(1.8 + Math.sin(t * 0.003) * 1.1 + Math.cos(t * 0.007) * 0.4)
    : Math.max(0, jFwd * 4.5);

  tel.speed = Math.max(0, baseSpeed + (Math.random() - 0.5) * 0.1);
  tel.current = 6 + tel.speed * 3.5 + Math.abs(Math.sin(t * 0.004)) * 8 + Math.random() * 1.5;
  tel.voltage = 24.0 - (100 - tel.battery) * 0.07 + Math.sin(t * 0.01) * 0.2;
  tel.signal  = -52 + Math.sin(t * 0.005) * 8 + (Math.random() - 0.5) * 4;
  tel.temp    = 26 + Math.sin(t * 0.001) * 6;
  tel.battery = Math.max(0, tel.battery - 0.0015);

  // IMU
  tel.roll  = Math.sin(t * 0.007) * 14 + Math.sin(t * 0.02) * 2;
  tel.pitch = Math.cos(t * 0.006) * 9 + Math.cos(t * 0.015) * 1.5;
  if (S.mode === 'auto') {
    tel.yaw = (tel.yaw + tel.speed * 0.4 + jTurn * 1.5) % 360;
  } else {
    tel.yaw = (tel.yaw + jTurn * 2.5) % 360;
    if (tel.yaw < 0) tel.yaw += 360;
  }

  // GPS
  const heading = tel.yaw * Math.PI / 180;
  const v = tel.speed * 0.0000022;
  tel.lat += Math.cos(heading) * v;
  tel.lon += Math.sin(heading) * v;

  if (t % 50 === 0 && S.path.length < 300) {
    S.path.push({ lat: tel.lat, lon: tel.lon });
  }

  // LiDAR
  for (let a = 0; a < 360; a++) {
    S.lidar[a] = Math.max(0.4,
      3.5 + Math.sin(a * 0.08 + t * 0.001) * 1.2 + Math.cos(a * 0.12) * 0.6
      + (Math.random() - 0.5) * 0.3);
    if (a >= 75 && a <= 95)  S.lidar[a] = 1.4 + Math.random() * 0.2;
    if (a >= 195 && a <= 215) S.lidar[a] = 2.1 + Math.random() * 0.3;
    if (a >= 285 && a <= 300) S.lidar[a] = 1.8 + Math.random() * 0.2;
  }

  // YOLOv8 tespit
  if (Math.random() < 0.006) S.sim.det = 60 + Math.random() * 90;
  if (S.sim.det > 0) S.sim.det--;

  // Taret kilitlenme
  S.taret.locked = S.sim.det > 40;
  const lockBadge = $('taret-lock-badge');
  const tdot = $('target-dot');
  if (lockBadge) {
    lockBadge.textContent = S.taret.locked ? '🔒 KİLİTLENDİ' : '🔓 KİLİTSİZ';
    lockBadge.className = `lock-badge ${S.taret.locked ? 'locked' : 'unlocked'}`;
  }
  if (tdot) {
    const px = 125 + Math.sin(t * 0.018) * (S.taret.locked ? 15 : 50);
    const py = 70 + Math.cos(t * 0.014) * (S.taret.locked ? 10 : 35);
    tdot.setAttribute('cx', px); tdot.setAttribute('cy', py);
    tdot.setAttribute('fill', S.taret.locked ? '#10b981' : '#ef4444');
  }

  // YOLO tag güncelle
  const ytag = $('yolo-tag');
  if (ytag) {
    ytag.textContent = S.sim.det > 0 ? 'YOLOv8 TESPİT!' : 'YOLOv8 AKTİF';
    ytag.style.background = S.sim.det > 0 ? 'rgba(16,185,129,0.2)' : '';
    ytag.style.color = S.sim.det > 0 ? '#10b981' : '';
    ytag.style.borderColor = S.sim.det > 0 ? 'rgba(16,185,129,0.4)' : '';
  }

  // Sistem sağlık
  const rpi = 22 + Math.sin(t * 0.005) * 16;
  const jet = 48 + Math.cos(t * 0.007) * 22;
  const stm = 12 + Math.sin(t * 0.003) * 8;
  $('sf-rpi').style.width = rpi + '%'; set('sp-rpi', Math.round(rpi) + '%');
  $('sf-jt').style.width  = jet + '%'; set('sp-jt',  Math.round(jet) + '%');
  $('sf-stm').style.width = stm + '%'; set('sp-stm', 'OK');
  $('sf-bms').style.width = tel.battery + '%'; set('sp-bms', Math.round(tel.battery) + '%');

  S.sim.t++;
}

/* ════════════════════ GÖREV ZAMANLAYICI ════════════════════ */
function updateMission() {
  if (!S.mission.running || S.mission.paused) return;
  const elapsed = Date.now() - S.mission.t0;
  const h = Math.floor(elapsed / 3600000);
  const m = Math.floor((elapsed % 3600000) / 60000);
  const sec = Math.floor((elapsed % 60000) / 1000);
  set('m-timer', [h,m,sec].map(v => String(v).padStart(2,'0')).join(':'));

  // Otomatik aşama ilerlemesi (her 15 sn)
  const newStage = Math.min(Math.floor(elapsed / 15000), 8);
  if (newStage !== S.mission.stage) {
    if (S.mission.stage >= 0) finishStage(S.mission.stage);
    activateStage(newStage);
    S.mission.stage = newStage;
  }
}

function activateStage(i) {
  $$('.stage-item').forEach(el => el.classList.remove('active'));
  const el = $(`stage-${i}`);
  if (el) {
    el.classList.add('active');
    set(`sb-${i}`, 'AKTİF');
    el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
  const algo = ALGOS.find(a => a.id === STAGES[i].algo.toLowerCase().replace(/[^a-z]/g,''));
  addLog('info', `Aşama ${i+1}: ${STAGES[i].name} başladı (${STAGES[i].algo})`);
  // Algoritma aktifleştir
  updateAlgoState(STAGES[i].algo, true);
}

function finishStage(i) {
  const el = $(`stage-${i}`);
  if (el) { el.classList.remove('active'); el.classList.add('done'); set(`sb-${i}`, '✓ TAMAM'); }
  if (!S.mission.done.includes(i)) S.mission.done.push(i);
  set('mc-stage', `${S.mission.done.length}/9`);
  addLog('success', `Aşama ${i+1}: ${STAGES[i].name} tamamlandı!`);
  toast('success', `✓ ${STAGES[i].name} tamamlandı`);
}

function updateAlgoState(algoName, on) {
  const map = { YOLOv8: 'yolo', EKF: 'ekf', 'KISS-ICP': 'kiss', TEB: 'teb', DWA: 'dwa', PID: 'pid' };
  const id = map[algoName] || algoName.toLowerCase();
  const dot = $(`ad-${id}`);
  const abm = $(`abm-${id}`);
  if (dot) dot.className = `algo-dot ${on ? 'on' : ''}`;
  if (abm) abm.className = `abm-pill ${on ? 'on' : 'off'}`;
}

/* ════════════════════ KONTROLLER (Public) ════════════════════ */
window.setMode = (mode) => {
  S.mode = mode;
  ['manual','auto','rc'].forEach(m => {
    const el = $(`mp-${m}`);
    if (el) el.classList.toggle('active', m === mode);
  });
  set('sb-mode', { manual: 'MANUEL MOD', auto: 'OTONOM MOD', rc: 'RC KONTROL MODU' }[mode]);
  addLog('info', `Sürüş modu değişti: ${mode.toUpperCase()}`);
  toast('info', `Mod: ${mode.toUpperCase()}`);

  // Otonom algoritmalar
  const autoAlgos = ['teb','dwa','pp','kiss'];
  autoAlgos.forEach(id => {
    const dot = $(`ad-${id}`);
    const abm = $(`abm-${id}`);
    if (dot) dot.className = `algo-dot ${mode === 'auto' ? 'on' : ''}`;
    if (abm) abm.className = `abm-pill ${mode === 'auto' ? 'on' : 'off'}`;
  });
};

window.toggleConn = () => {
  if (S.connected) {
    S.connected = false;
    $('btn-conn-dot')?.classList.remove('connected');
    $('status-dot-h')?.classList.remove('on');
    set('conn-txt', 'BAĞLAN');
    set('status-txt-h', 'BAĞLI DEĞİL');
    addLog('warn', 'Bağlantı kesildi.');
    toast('warn', 'Bağlantı kesildi');
  } else {
    const addr = $('inp-addr')?.value || '?';
    const port = $('inp-port')?.value || '?';
    addLog('info', `Bağlanıyor: ${addr}:${port}...`);
    set('conn-txt', 'BAĞLANIYOR...');
    setTimeout(() => {
      S.connected = true;
      $('btn-conn-dot')?.classList.add('connected');
      $('status-dot-h')?.classList.add('on');
      set('conn-txt', 'KES');
      set('status-txt-h', `${addr}:${port}`);
      addLog('success', `✅ Bağlandı: ${addr}:${port}`);
      addLog('info', 'Watchdog aktif. Sensörler hazır.');
      toast('success', `Araç bağlantısı kuruldu`);
    }, 1300);
  }
};

window.onPan = () => {
  const v = +$('sl-pan').value;
  set('sl-pan-v', v + '°');
  S.taret.pan = v;
};
window.onTilt = () => {
  const v = +$('sl-tilt').value;
  set('sl-tilt-v', v + '°');
  S.taret.tilt = v;
};
window.resetTaret = () => {
  $('sl-pan').value = 0; $('sl-tilt').value = 0;
  S.taret.pan = 0; S.taret.tilt = 0;
  set('sl-pan-v', '0°'); set('sl-tilt-v', '0°');
  addLog('info', 'Taret sıfırlandı.');
};

window.doFire = () => {
  S.mission.shots++;
  const hit = S.taret.locked;
  if (hit) S.mission.hits++;
  set('mc-hit', `${S.mission.hits}/${S.mission.shots}`);
  addLog(hit ? 'success' : 'warn', hit ? '🎯 İSABET! Hedef vuruldu.' : '⚠️ Iskaladı – Taret hizalama hatası.');
  toast(hit ? 'success' : 'warn', hit ? '🎯 İSABET!' : '⚠️ Iskaladı');
  const btn = $('fire-btn');
  if (btn) {
    btn.style.background = hit ? '#10b981' : '#ef4444';
    btn.style.color = '#fff';
    setTimeout(() => { btn.style.background = ''; btn.style.color = ''; }, 400);
  }
};

window.mStart = () => {
  if (S.mission.running) return;
  S.mission.running = true; S.mission.paused = false;
  S.mission.t0 = Date.now();
  S.mission.done = []; S.mission.stage = -1;
  S.mission.shots = 0; S.mission.hits = 0; S.mission.penalty = 0;
  $('mb-start').disabled = true;
  $('mb-pause').disabled = false;
  $('mb-abort').disabled = false;
  set('mc-penalty', '0');
  $$('.stage-item').forEach(el => { el.classList.remove('active','done'); });
  STAGES.forEach((_,i) => set(`sb-${i}`, 'BEKL.'));
  addLog('success', '▶ GÖREV BAŞLADI!');
  toast('success', '▶ Görev başlatıldı');
  activateStage(0); S.mission.stage = 0;
};

window.mPause = () => {
  S.mission.paused = !S.mission.paused;
  $('mb-pause').textContent = S.mission.paused ? '▶ DEVAM' : '⏸ DURDUR';
  addLog('warn', S.mission.paused ? '⏸ Görev duraklatıldı.' : '▶ Görev devam ediyor.');
  toast('warn', S.mission.paused ? 'Duraklatıldı' : 'Devam ediyor');
};

window.mAbort = () => {
  S.mission.running = false; S.mission.paused = false;
  $('mb-start').disabled = false;
  $('mb-pause').disabled = true;
  $('mb-abort').disabled = true;
  $('mb-pause').textContent = '⏸ DURDUR';
  $$('.stage-item').forEach(el => { el.classList.remove('active','done'); });
  STAGES.forEach((_,i) => set(`sb-${i}`, 'BEKL.'));
  addLog('error', '⛔ Görev iptal edildi!');
  toast('error', '⛔ Görev iptal edildi');
};

window.applyPID = () => {
  const vals = ['pkp','pki','pkd','hkp','hki','hkd'].map(id => $(`${id}`)?.value);
  addLog('info', `PID güncellendi → Hız[${vals[0]},${vals[1]},${vals[2]}] Yön[${vals[3]},${vals[4]},${vals[5]}]`);
  toast('success', 'PID değerleri uygulandı');
};

window.triggerEstop = () => {
  S.estop = true;
  $('estop-overlay').style.display = 'flex';
  $('status-dot-h')?.classList.add('err');
  set('status-txt-h', 'ACİL DURDURMA');
  addLog('error', '🛑 ACİL DURDURMA! Tüm motorlar durduruldu.');
  toast('error', '🛑 Acil durdurma aktif!');
};

window.resumeSystem = () => {
  S.estop = false;
  $('estop-overlay').style.display = 'none';
  $('status-dot-h')?.classList.remove('err');
  $('status-dot-h')?.classList.toggle('on', S.connected);
  set('status-txt-h', S.connected ? 'BAĞLI' : 'BAĞLI DEĞİL');
  addLog('info', 'Sistem yeniden başlatıldı.');
  toast('info', 'Sistem yeniden başlatıldı');
};

/* ════════════════════ JOYSTİCK ════════════════════ */
function initJoystick() {
  const pad = $('joy-pad');
  const knob = $('joy-knob');
  const R = 37;

  function setPos(cx, cy) {
    const d = Math.sqrt(cx*cx + cy*cy);
    if (d > R) { const n = R/d; cx *= n; cy *= n; }
    S.joy.x = cx / R;
    S.joy.y = cy / R;
    const pw = pad.offsetWidth / 2, ph = pad.offsetHeight / 2;
    knob.style.left = (pw + cx) + 'px';
    knob.style.top  = (ph + cy) + 'px';
    knob.style.transform = 'translate(-50%, -50%)';
    set('jv-fwd', `İ/G: ${Math.round(-S.joy.y * 100)}`);
    set('jv-lr',  `S/S: ${Math.round(S.joy.x * 100)}`);
  }

  function center(e) {
    const r = pad.getBoundingClientRect();
    const src = e.touches ? e.touches[0] : e;
    return { cx: src.clientX - r.left - r.width/2, cy: src.clientY - r.top - r.height/2 };
  }

  pad.addEventListener('mousedown', e => { S.joy.active = true; setPos(...Object.values(center(e))); });
  pad.addEventListener('touchstart', e => { e.preventDefault(); S.joy.active = true; setPos(...Object.values(center(e))); }, { passive: false });
  document.addEventListener('mousemove', e => { if (S.joy.active) setPos(...Object.values(center(e))); });
  document.addEventListener('touchmove', e => { if (S.joy.active) { e.preventDefault(); setPos(...Object.values(center(e))); } }, { passive: false });
  const release = () => { if (!S.joy.active) return; S.joy.active = false; setPos(0, 0); };
  document.addEventListener('mouseup', release);
  document.addEventListener('touchend', release);
}

/* ════════════════════ LOG ════════════════════ */
function addLog(type, msg) {
  const list = $('log-list');
  if (!list) return;
  const n = new Date();
  const time = [n.getHours(), n.getMinutes(), n.getSeconds()].map(v => String(v).padStart(2,'0')).join(':');
  const div = document.createElement('div');
  div.className = `log-item ${type}`;
  div.innerHTML = `<span class="log-time">${time}</span><span class="log-msg">${msg}</span>`;
  list.insertBefore(div, list.firstChild);
  while (list.children.length > 60) list.removeChild(list.lastChild);
}

window.clearLog = () => { const l = $('log-list'); if (l) l.innerHTML = ''; addLog('info','Günlük temizlendi.'); };

/* ════════════════════ TOAST ════════════════════ */
function toast(type, msg) {
  const c = $('toast-container');
  if (!c) return;
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  c.appendChild(el);
  setTimeout(() => el.remove(), 3000);
}

/* ════════════════════ KİLAVYE KISAYOLLARI ════════════════════ */
document.addEventListener('keydown', e => {
  if (e.ctrlKey && e.code === 'KeyE') { e.preventDefault(); triggerEstop(); }
  if (e.code === 'Escape' && S.estop) resumeSystem();
  if (e.code === 'Digit1' && !e.ctrlKey) setMode('manual');
  if (e.code === 'Digit2' && !e.ctrlKey) setMode('auto');
  if (e.code === 'Digit3' && !e.ctrlKey) setMode('rc');
  if (e.code === 'KeyF' && !e.ctrlKey) doFire();
});

/* ════════════════════ ANA DÖNGÜ ════════════════════ */
let frame = 0;
function loop(now) {
  frame++;

  simulate();
  updateTelemUI();
  drawMap();
  drawLidar();

  drawCam('cv1', S.sim.t);
  if (frame % 2 === 0) drawCam('cv3', S.sim.t);

  if (frame % 3 === 0) drawDetOverlay();
  if (frame % 5 === 0) { updateChart(); updateMotors(); updateSbus(); }

  updateCamFps(now);
  updateMission();

  requestAnimationFrame(loop);
}

/* Başlat */
window.addEventListener('load', init);
