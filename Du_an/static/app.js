const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
let sid = null, W = 0, H = 0, cropOn = false, rect = null, zoom = 1, filter = 'none';
let originalPreview = '', currentPreview = '', compareHeld = false;
const SL = $$('[data-k]'), imgs = [];

function toast(m, ok) {
  const t = $('#toast'); t.className = ok ? 'ok' : '';
  t.textContent = m === 'Failed to fetch' ? 'Mất kết nối với máy chủ. Hãy kiểm tra terminal còn chạy "python app.py" không, rồi tải lại trang (Ctrl+F5).' : m;
  t.hidden = false; setTimeout(() => t.hidden = true, 3500);
}
async function api(path, body) {
  const r = await fetch('/api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: sid, ...body }) });
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.error || 'Có lỗi xảy ra'); }
  return r;
}
const params = () => { const p = { filter }; SL.forEach(e => p[e.dataset.k] = +e.value); return p; };
const badge = e => e.previousElementSibling.querySelector('output').textContent = e.value;
function setFilter(f) { filter = f; $$('.chip').forEach(c => c.classList.toggle('on', c.dataset.f === f)); }

function show(d) {
  currentPreview = d.preview;
  if (!compareHeld) $('#img').src = d.preview;
  W = d.width; H = d.height;
  $('#rw').value = W; $('#rh').value = H;
  $('#info').textContent = `${W} × ${H} px`;
  if ($('#infoStatus')) $('#infoStatus').textContent = `${W} × ${H} px`;
  ['#undo', '#reset', '#save'].forEach(s => $(s).disabled = false); $('#undo').disabled = !d.can_undo; $('#redo').disabled = !d.can_redo;
  $('#state').textContent = d.can_undo ? 'Đã chỉnh sửa · Có thể hoàn tác' : 'Ảnh gốc · Sẵn sàng chỉnh sửa'; updOut();
  SL.forEach(e => { e.value = d.params[e.dataset.k] || 0; badge(e); }); setFilter(d.params.filter || 'none');
  const cur = imgs.find(x => x.id === sid);
  if (cur) { cur.thumb = d.preview; cur.current = d.preview; renderStrip(); }
  setCrop(false);
}
async function run(path, body) { try { show(await (await api(path, body)).json()); } catch (e) { toast(e.message); } }

async function upload(file) {
  if (!file) return;
  const fd = new FormData(); fd.append('file', file);
  try {
    const r = await fetch('/api/upload', { method: 'POST', body: fd }); const d = await r.json(); if (!r.ok) throw new Error(d.error);
    sid = d.id; originalPreview = d.preview; currentPreview = d.preview;
    imgs.push({ id: sid, thumb: d.preview, name: file.name, original: d.preview, current: d.preview }); $('#fname').textContent = file.name; $('#drop').hidden = true; $('#view').hidden = false; $('#status').hidden = false;
    $('#tools').classList.remove('disabled'); $('#presets').classList.remove('disabled'); zoom = 1; show(d);
  } catch (e) { toast(e.message); }
}
$('#file').onchange = async e => { const f = e.target.files[0]; e.target.value = ''; await upload(f); };
const ws = $('#workspace');
ws.ondragover = e => { e.preventDefault(); ws.classList.add('over'); };
ws.ondragleave = () => ws.classList.remove('over');
ws.ondrop = e => { e.preventDefault(); ws.classList.remove('over'); upload(e.dataTransfer.files[0]); };

// Tab
$$('#rail button').forEach(b => b.onclick = () => {
  $$('#rail button').forEach(x => x.classList.toggle('on', x === b));
  ['t1', 't2', 't3'].forEach(id => $('#' + id).hidden = id !== b.dataset.tab);
});

// Kích thước
$('#rw').oninput = () => { if ($('#lock').checked) $('#rh').value = Math.round($('#rw').value * H / W); };
$('#rh').oninput = () => { if ($('#lock').checked) $('#rw').value = Math.round($('#rh').value * W / H); };
$('#pct').onchange = e => { if (e.target.value) { $('#rw').value = Math.round(W * e.target.value / 100); $('#rh').value = Math.round(H * e.target.value / 100); } };
$('#doResize').onclick = () => run('op', { type: 'resize', width: $('#rw').value, height: $('#rh').value });

// Xoay / lật
$$('[data-rot]').forEach(b => b.onclick = () => run('op', { type: 'rotate', angle: +b.dataset.rot }));
$$('[data-flip]').forEach(b => b.onclick = () => run('op', { type: 'flip', dir: b.dataset.flip }));
$('#doRot').onclick = () => run('op', { type: 'rotate', angle: $('#angle').value });

// Điều chỉnh + bộ lọc (xem trước trực tiếp)
let timer, seq = 0;
function adjust() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    const my = ++seq;
    try {
      const d = await (await api('adjust', params())).json();
      if (my === seq) { currentPreview = d.preview; if (!compareHeld) $('#img').src = d.preview; }
    } catch (e) { toast(e.message); }
  }, 120);
}
SL.forEach(e => { e.oninput = () => { badge(e); adjust(); }; e.ondblclick = () => { e.value = 0; badge(e); adjust(); }; });
$$('.chip').forEach(c => c.onclick = () => { setFilter(c.dataset.f); adjust(); });

// Zoom
function applyZoom() {
  const i = $('#img'); i.style.width = i.style.maxWidth = i.style.maxHeight = '';
  if (zoom !== 1) { const w = i.getBoundingClientRect().width * zoom; i.style.maxWidth = i.style.maxHeight = 'none'; i.style.width = w + 'px'; }
  $('#zl').textContent = Math.round(zoom * 100) + '%';
}
$('#img').onload = applyZoom;
$('#zi').onclick = () => { zoom = Math.min(zoom * 1.25, 6); applyZoom(); };
$('#zo').onclick = () => { zoom = Math.max(zoom / 1.25, 0.25); applyZoom(); };
$('#zf').onclick = () => { zoom = 1; applyZoom(); };

// Cắt ảnh
function setCrop(on) {
  cropOn = on; rect = null; $('#crop').hidden = true; $('#doCrop').hidden = !on;
  $('#stage').classList.toggle('cropping', on); $('#cropMode').textContent = on ? '✖ Hủy chọn' : '✂ Chọn vùng cắt';
}
$('#cropMode').onclick = () => setCrop(!cropOn);
function drawRect() { const c = $('#crop'); c.hidden = !rect; if (rect) Object.assign(c.style, { left: rect.x + 'px', top: rect.y + 'px', width: rect.w + 'px', height: rect.h + 'px' }); }
const stage = $('#stage'); let drag = null;
const pos = e => { const b = $('#img').getBoundingClientRect(); return { x: Math.min(Math.max(e.clientX - b.left, 0), b.width), y: Math.min(Math.max(e.clientY - b.top, 0), b.height), bw: b.width, bh: b.height }; };
stage.onpointerdown = e => {
  if (!cropOn) return; const p = pos(e); stage.setPointerCapture(e.pointerId);
  const inside = rect && p.x >= rect.x && p.x <= rect.x + rect.w && p.y >= rect.y && p.y <= rect.y + rect.h;
  drag = inside ? { move: true, dx: p.x - rect.x, dy: p.y - rect.y } : { sx: p.x, sy: p.y };
  if (!inside) rect = { x: p.x, y: p.y, w: 0, h: 0 };
};
stage.onpointermove = e => {
  if (!drag) return; const p = pos(e);
  if (drag.move) { rect.x = Math.min(Math.max(p.x - drag.dx, 0), p.bw - rect.w); rect.y = Math.min(Math.max(p.y - drag.dy, 0), p.bh - rect.h); }
  else {
    let w = p.x - drag.sx, h = p.y - drag.sy; const r = +$('#ratio').value;
    if (r) h = Math.sign(h || 1) * Math.abs(w) / r;
    const ny = drag.sy + h;
    if (r && (ny < 0 || ny > p.bh)) { h = ny < 0 ? -drag.sy : p.bh - drag.sy; w = Math.sign(w || 1) * Math.abs(h) * r; }
    rect = { x: Math.min(drag.sx, drag.sx + w), y: Math.min(drag.sy, drag.sy + h), w: Math.abs(w), h: Math.abs(h) };
  }
  drawRect();
};
stage.onpointerup = () => { drag = null; };
$('#doCrop').onclick = () => {
  if (!rect || rect.w < 4 || rect.h < 4) return toast('Hãy kéo chuột để chọn vùng cần cắt.');
  const b = $('#img').getBoundingClientRect();
  run('op', { type: 'crop', x: rect.x / b.width, y: rect.y / b.height, w: rect.w / b.width, h: rect.h / b.height });
};

$('#undo').onclick = () => run('undo', {});
$('#reset').onclick = () => { if (confirm('Đặt lại về ảnh gốc? Mọi chỉnh sửa sẽ mất.')) run('reset', {}); };
$('#redo').onclick = () => run('redo', {});
document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z')) && sid && !$('#redo').disabled) { e.preventDefault(); run('redo', {}); } });
document.onkeydown = e => { if ((e.ctrlKey || e.metaKey) && e.key === 'z' && sid && !$('#undo').disabled) { e.preventDefault(); run('undo', {}); } };
function updOut() { $('#outinfo').textContent = `${$('#fmt').value.toUpperCase()} · ${$('#q').value}% · ${W} × ${H} px`; }
$('#q').oninput = e => { $('#qo').textContent = e.target.value; updOut(); };
$('#fmt').onchange = updOut;

// Lưu ảnh
$('#save').onclick = async () => {
  try {
    const r = await api('export', { format: $('#fmt').value, quality: +$('#q').value });
    const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob());
    a.download = (r.headers.get('Content-Disposition').match(/filename=\"?([^\";]+)/) || [])[1] || 'edited.png';
    a.click(); URL.revokeObjectURL(a.href); toast('Đã tải ảnh về máy', true);
  } catch (e) { toast(e.message); }
};
if ($('#savePanel')) $('#savePanel').onclick = () => $('#save').click();

// So sánh trước/sau: giữ nút để xem bản gốc, thả ra để quay lại bản chỉnh sửa.
const compareButton = $('#compare');
if (compareButton) {
  const showOriginal = e => {
    if (!sid || !originalPreview) return;
    e.preventDefault();
    compareHeld = true;
    $('#img').src = originalPreview;
    compareButton.classList.add('is-comparing');
    compareButton.textContent = '◉ Đang xem gốc';
  };
  const showEdited = () => {
    if (!compareHeld) return;
    compareHeld = false;
    $('#img').src = currentPreview || originalPreview;
    compareButton.classList.remove('is-comparing');
    compareButton.textContent = '◉ So sánh';
  };
  compareButton.addEventListener('pointerdown', showOriginal);
  window.addEventListener('pointerup', showEdited);
  compareButton.addEventListener('pointerleave', showEdited);
  compareButton.addEventListener('keydown', e => { if (e.key === ' ' || e.key === 'Enter') showOriginal(e); });
  compareButton.addEventListener('keyup', showEdited);
}

// Đổi tiêu đề bảng công cụ theo tab đang chọn.
const tabTitles = { t1: 'Biến đổi ảnh', t2: 'Điều chỉnh màu sắc', t3: 'Xuất ảnh' };
$$('#rail button').forEach(b => b.addEventListener('click', () => {
  const title = $('#panelTitle');
  if (title) title.textContent = tabTitles[b.dataset.tab] || 'Công cụ';
}));

// Dải ảnh thu nhỏ: chuyển qua lại giữa các ảnh đã mở
function renderStrip() {
  $$('#strip .th').forEach(x => x.remove());
  imgs.forEach(m => {
    const b = document.createElement('button'); b.className = 'th' + (m.id === sid ? ' on' : ''); b.title = m.name;
    b.style.backgroundImage = `url(${m.thumb})`;
    b.onclick = () => {
      sid = m.id; originalPreview = m.original; currentPreview = m.current || m.thumb;
      $('#fname').textContent = m.name; zoom = 1; run('state', {});
    };
    $('#strip').appendChild(b);
  });
}
