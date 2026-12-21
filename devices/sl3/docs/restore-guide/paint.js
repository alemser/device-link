// Recolours the owner's own SL-3 photos: inside each photo's mask (cabinet, control knob cover, deck),
// the original's light and shade are kept and its colour is replaced. The masks are made by
// devices/sl3/tools/paint_masks.py from the points and outlines in paint_masks.json. The platter,
// acrylic, keys, labels and tonearm bar keep their colour.
{
const PHOTOS = [
  ['frente', 'De frente'],
  ['tres-quartos', 'Três quartos'],
  ['lado-esquerdo', 'Lado esquerdo'],
  ['traseira', 'Traseira'],
  ['topo', 'De cima'],
];
const GALLERY_PHOTOS = ['frente', 'tres-quartos', 'lado-esquerdo'];
const PRESETS = [
  ['Original', 'a prata de fábrica, como está', null, 'metal'],
  ['Preto', 'como o SL-3K de fábrica', '#1c1d1f', 'satin'],
  ['Grafite', 'fosco', '#3b3e42', 'matte'],
  ['Titânio', 'metálico escuro', '#7d8186', 'metal'],
  ['Champanhe', 'metálico', '#cdb68a', 'metal'],
  ['Dourado anos 70', 'metálico', '#b8913f', 'metal'],
  ['Cobre', 'metálico', '#b06a45', 'metal'],
  ['Branco gelo', 'acetinado', '#eceeee', 'satin'],
  ['Marfim', 'acetinado', '#e8dfc8', 'satin'],
  ['Creme', 'fosco', '#e6d8b8', 'matte'],
  ['Azul-marinho', 'acetinado', '#1f2f4f', 'satin'],
  ['Azul-petróleo', 'acetinado', '#1d5560', 'satin'],
  ['Azul-céu', 'fosco', '#9cc3df', 'matte'],
  ['Verde inglês', 'brilhante', '#1f4a37', 'gloss'],
  ['Verde-oliva', 'fosco', '#6b6b3d', 'matte'],
  ['Verde-sálvia', 'fosco', '#a3b39a', 'matte'],
  ['Menta', 'fosco', '#b9e0cf', 'matte'],
  ['Vermelho', 'brilhante', '#b3202a', 'gloss'],
  ['Bordô', 'brilhante', '#5e1b26', 'gloss'],
  ['Laranja queimado', 'acetinado', '#c4571f', 'satin'],
  ['Terracota', 'fosco', '#b5654a', 'matte'],
  ['Mostarda', 'fosco', '#c99a2e', 'matte'],
  ['Amarelo', 'brilhante', '#e3b505', 'gloss'],
  ['Rosa antigo', 'fosco', '#d4a5a5', 'matte'],
  ['Lavanda', 'fosco', '#b5a8d4', 'matte'],
  ['Chocolate', 'acetinado', '#4a3326', 'satin'],
];
// gamma: how hard the shading is; spec: how much of the original's reflections stays; sheen: the
// little light any paint gives back whatever its colour, so that black keeps its shape.
const FINISH = {
  metal: { gamma: 1.15, spec: 0.45, sheen: 0.04 },
  satin: { gamma: 1.0, spec: 0.35, sheen: 0.035 },
  matte: { gamma: 0.9, spec: 0.18, sheen: 0.02 },
  gloss: { gamma: 1.05, spec: 0.55, sheen: 0.05 },
};

const $ = (i) => document.getElementById(i);
const toLin = new Float32Array(256);
for (let i = 0; i < 256; i++) { const c = i / 255; toLin[i] = c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }
const toSrgb = new Uint8ClampedArray(4096);
for (let i = 0; i < 4096; i++) { const c = i / 4095; toSrgb[i] = Math.round(255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055)); }
const hexLin = (hex) => [1, 3, 5].map((i) => toLin[parseInt(hex.slice(i, i + 2), 16)]);

function loadImage(src) {
  return new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = no; im.src = src; });
}

// One photo at one width, with what the recolouring needs, worked out once.
// The mask's red channel is how much of a pixel is paintable; its green channel is the surface group
// (0, 80, 160...): each group has its own reference, for a face lit by a different light.
async function prepare(name, width) {
  const [photo, mask] = await Promise.all([loadImage(`paint/${name}.jpg`), loadImage(`paint/mask-${name}.png`)]);
  const w = Math.min(width || photo.naturalWidth, photo.naturalWidth);
  const h = Math.round(photo.naturalHeight * w / photo.naturalWidth);
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const g = cv.getContext('2d', { willReadFrequently: true });
  g.drawImage(mask, 0, 0, w, h);
  const md = g.getImageData(0, 0, w, h).data;
  g.drawImage(photo, 0, 0, w, h);
  const img = g.getImageData(0, 0, w, h);
  const d = img.data, n = w * h;
  const alpha = new Float32Array(n), group = new Uint8Array(n), lums = [[], [], [], []];
  const lumOf = (i) => 0.2126 * toLin[d[i * 4]] + 0.7152 * toLin[d[i * 4 + 1]] + 0.0722 * toLin[d[i * 4 + 2]];
  for (let i = 0; i < n; i++) {
    alpha[i] = md[i * 4] / 255; group[i] = Math.min(3, Math.round(md[i * 4 + 1] / 80));
    if (alpha[i] > 0.9) lums[group[i]].push(lumOf(i));
  }
  // The reference of a group is the colour of its well-lit part (between the 70th and 95th percentile
  // of its brightness): what the factory silver looks like there. A pixel divided by it is the light
  // that falls on that pixel, shadows, acrylic tint and reflections included.
  const lo = [], hi = [], sum = lums.map(() => [0, 0, 0, 0]);
  lums.forEach((l, k) => { l.sort((x, y) => x - y); lo[k] = l[Math.floor(l.length * 0.7)] || 0; hi[k] = l[Math.floor(l.length * 0.95)] || 1; });
  for (let i = 0; i < n; i++) {
    if (alpha[i] <= 0.9) continue;
    const k = group[i], l = lumOf(i);
    if (l < lo[k] || l > hi[k]) continue;
    const s = sum[k]; s[0] += toLin[d[i * 4]]; s[1] += toLin[d[i * 4 + 1]]; s[2] += toLin[d[i * 4 + 2]]; s[3]++;
  }
  const ref = sum.map((s) => (s[3] ? [s[0] / s[3], s[1] / s[3], s[2] / s[3]] : [0.3, 0.3, 0.3]));
  return { w, h, img, alpha, group, ref };
}

// New colour times the light of each pixel; what is brighter than the lit silver is a reflection and
// stays on top, more of it on a glossy finish and on a dark colour.
function paint(p, hex, finish, out) {
  const src = p.img.data, dst = out.data, n = p.w * p.h;
  if (!hex) { dst.set(src); return; }
  const f = FINISH[finish] || FINISH.satin;
  const T = hexLin(hex);
  const mean = p.ref.map((r) => (r[0] + r[1] + r[2]) / 3);
  for (let i = 0; i < n; i++) {
    const j = i * 4, a = p.alpha[i];
    if (a <= 0.002) { dst[j] = src[j]; dst[j + 1] = src[j + 1]; dst[j + 2] = src[j + 2]; dst[j + 3] = 255; continue; }
    const k = p.group[i], R = p.ref[k];
    for (let c = 0; c < 3; c++) {
      const s = toLin[src[j + c]], r = s / R[c];
      const v = T[c] * Math.min(r, 1) ** f.gamma + f.sheen * Math.min(r, 1.5)
        + Math.max(r - 1, 0) * f.spec * mean[k] * (0.4 + 0.6 * (1 - T[c]));
      const o = s * (1 - a) + v * a;
      dst[j + c] = toSrgb[Math.max(0, Math.min(4095, Math.round(o * 4095)))];
    }
    dst[j + 3] = 255;
  }
}

const state = { photo: 'frente', name: 'Original', hex: null, finish: 'metal' };
try { Object.assign(state, JSON.parse(localStorage.getItem('sl3-paint-photo-v1') || '{}')); } catch (e) {}
if (!PHOTOS.some((x) => x[0] === state.photo)) state.photo = 'frente';
const cache = {};
let busy = Promise.resolve();

async function draw() {
  const cv = $('pv');
  const key = state.photo;
  cache[key] = cache[key] || prepare(key);
  const p = await cache[key];
  if (cv.width !== p.w) { cv.width = p.w; cv.height = p.h; }
  const g = cv.getContext('2d');
  const out = g.createImageData(p.w, p.h);
  paint(p, $('orig').dataset.down === '1' ? null : state.hex, state.finish, out);
  g.putImageData(out, 0, 0);
  $('pname').textContent = state.name;
  $('pnote').textContent = PRESETS.find((x) => x[0] === state.name)?.[1] || 'sua cor';
  $('c_body').value = state.hex || '#c4c7cb';
  $('finish').value = state.finish;
  for (const b of $('swatches').children) b.setAttribute('aria-pressed', String(b.dataset.name === state.name));
  for (const b of $('angles').children) b.setAttribute('aria-pressed', String(b.dataset.k === state.photo));
  try { localStorage.setItem('sl3-paint-photo-v1', JSON.stringify(state)); } catch (e) {}
}
const redraw = () => { busy = busy.then(draw).catch(() => { $('pwait').textContent = 'Não consegui abrir as fotos.'; }); };

$('swatches').innerHTML = PRESETS.map((p) =>
  `<button type="button" data-name="${p[0]}" title="${p[0]}" aria-label="${p[0]}" style="--a:${p[2] || '#c4c7cb'}"${p[2] ? '' : ' class="orig"'}></button>`).join('');
$('swatches').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  const p = PRESETS.find((x) => x[0] === b.dataset.name);
  Object.assign(state, { name: p[0], hex: p[2], finish: p[3] }); redraw();
});
$('angles').innerHTML = PHOTOS.map(([k, label]) =>
  `<button type="button" data-k="${k}"><img src="paint/${k}.jpg" alt="" loading="lazy"><span>${label}</span></button>`).join('');
$('angles').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  state.photo = b.dataset.k; redraw();
});
$('c_body').addEventListener('input', () => { Object.assign(state, { name: 'Sua cor', hex: $('c_body').value }); redraw(); });
$('finish').addEventListener('change', () => { state.finish = $('finish').value; redraw(); });
const hold = (down) => () => { $('orig').dataset.down = down ? '1' : ''; redraw(); };
$('orig').addEventListener('pointerdown', hold(true));
for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) $('orig').addEventListener(ev, hold(false));
$('orig').addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); hold(true)(); } });
$('orig').addEventListener('keyup', hold(false));
document.addEventListener('keydown', (e) => {
  if (!e.target.closest || e.target.closest('input,select,textarea')) return;
  const inView = $('pv').getBoundingClientRect(); if (inView.bottom < 0 || inView.top > innerHeight) return;
  const i = PHOTOS.findIndex((x) => x[0] === state.photo);
  if (e.key === 'ArrowRight') { state.photo = PHOTOS[(i + 1) % PHOTOS.length][0]; redraw(); }
  if (e.key === 'ArrowLeft') { state.photo = PHOTOS[(i + PHOTOS.length - 1) % PHOTOS.length][0]; redraw(); }
});
redraw();
busy.then(() => $('pwait')?.remove());

// The gallery: every colour on three of the photos, made once at a small size.
(async () => {
  const host = $('gallery'), bar = document.querySelector('#prog div');
  host.innerHTML = PRESETS.map((p, i) => `<div class="gcard"><div class="shots" id="g${i}"></div><div class="cap"><div><b>${p[0]}</b><br><span>${p[1]}</span></div><button type="button" data-i="${i}">Ver grande</button></div></div>`).join('');
  host.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-i]'); if (!b) return;
    const p = PRESETS[+b.dataset.i];
    Object.assign(state, { name: p[0], hex: p[2], finish: p[3] }); redraw();
    $('pv').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' });
  });
  let small;
  try { small = await Promise.all(GALLERY_PHOTOS.map((k) => prepare(k, 640))); } catch (e) { return; }
  const total = PRESETS.length * small.length;
  let done = 0;
  for (let i = 0; i < PRESETS.length; i++) {
    for (let s = 0; s < small.length; s++) {
      const p = small[s], cv = document.createElement('canvas');
      cv.width = p.w; cv.height = p.h;
      const g = cv.getContext('2d'), out = g.createImageData(p.w, p.h);
      paint(p, PRESETS[i][2], PRESETS[i][3], out);
      g.putImageData(out, 0, 0);
      cv.setAttribute('role', 'img');
      cv.setAttribute('aria-label', `${PRESETS[i][0]}: ${PHOTOS.find((x) => x[0] === GALLERY_PHOTOS[s])[1]}`);
      $('g' + i).appendChild(cv);
      bar.style.width = (100 * ++done / total) + '%';
      await new Promise((r) => setTimeout(r, 0));
    }
  }
  setTimeout(() => { $('prog').style.visibility = 'hidden'; }, 300);
})();
}
