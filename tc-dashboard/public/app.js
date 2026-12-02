'use strict';
const $ = (s) => document.querySelector(s);
const form = $('#req-form');
const images = []; // {name, data}
let currentId = null;
let pollTimer = null;

const STATUS_TEXT = {
  draft: 'Nháp', sent: 'Chờ gen', running: 'Kiro đang gen…', cases_written: 'Kiro đã ghi cases.json',
  done: 'Xong', failed: 'Lỗi',
};

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmtTime(iso) { return iso ? new Date(iso).toLocaleString('vi-VN') : '-'; }
function msg(text, kind = '') { const el = $('#form-msg'); el.textContent = text; el.className = `msg ${kind}`; }
async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}
function badge(status) { return `<span class="badge ${esc(status)}">${esc(STATUS_TEXT[status] || status)}</span>`; }
function valBadge(code) {
  if (code === null || code === undefined) return '<span class="muted">-</span>';
  return code === 0 ? '<span class="badge pass">PASS</span>' : `<span class="badge fail">exit ${esc(code)}</span>`;
}

// ---------- ảnh ----------
function addFiles(files) {
  [...files].forEach((f) => {
    if (images.length >= 20) { msg('Tối đa 20 file.', 'err'); return; }
    if (f.size > 15 * 1024 * 1024) { msg(`${f.name}: file quá 15 MB, bỏ qua.`, 'err'); return; }
    const reader = new FileReader();
    reader.onload = () => {
      let data = reader.result;
      if (data.startsWith('data:;base64,')) data = data.replace('data:;', 'data:application/octet-stream;');
      images.push({ name: f.name || `paste-${Date.now()}.png`, data, isImage: f.type.startsWith('image/') });
      renderThumbs();
    };
    reader.readAsDataURL(f);
  });
}
function fileIcon(name) {
  const ext = (name.split('.').pop() || '').toLowerCase();
  return { html: '🌐', htm: '🌐', pdf: '📕', xlsx: '📊', xls: '📊', csv: '📊', docx: '📄', doc: '📄', json: '🧾', txt: '📝', md: '📝' }[ext] || '📎';
}
function renderThumbs() {
  $('#thumbs').innerHTML = images.map((img, i) => img.isImage
    ? `<div class="thumb"><img src="${img.data}" alt=""><button type="button" data-i="${i}" title="Bỏ file">✕</button></div>`
    : `<div class="thumb file"><span>${fileIcon(img.name)}</span><small>${esc(img.name)}</small><button type="button" data-i="${i}" title="Bỏ file">✕</button></div>`).join('');
}
$('#thumbs').addEventListener('click', (e) => {
  const i = e.target.dataset.i; if (i === undefined) return;
  e.stopPropagation(); images.splice(Number(i), 1); renderThumbs();
});
const drop = $('#drop');
drop.addEventListener('click', (e) => { if (e.target === drop || e.target.tagName === 'P') $('#file').click(); });
$('#file').addEventListener('change', (e) => { addFiles(e.target.files); e.target.value = ''; });
drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); addFiles(e.dataTransfer.files); });
document.addEventListener('paste', (e) => {
  const files = [...(e.clipboardData?.items || [])].filter((it) => it.kind === 'file').map((it) => it.getAsFile()).filter(Boolean);
  if (files.length) { addFiles(files); msg(`Đã dán ${files.length} ảnh`, 'ok'); }
});

// ---------- gửi form ----------
async function submit(sendToKiro) {
  const fd = new FormData(form);
  const body = {
    ticket_url: fd.get('ticket_url'),
    confluence_urls: String(fd.get('confluence_urls') || '').split(/\s+/).filter(Boolean),
    description: fd.get('description'), name: fd.get('name'), tester: fd.get('tester'),
    envs: fd.getAll('env'), images, send_to_kiro: sendToKiro,
  };
  localStorage.setItem('tc_tester', body.tester || '');
  const btns = form.querySelectorAll('button'); btns.forEach((b) => (b.disabled = true));
  msg(sendToKiro ? 'Đang tạo request và mở chat Kiro…' : 'Đang lưu…');
  try {
    const r = await api('/api/requests', { method: 'POST', body: JSON.stringify(body) });
    if (sendToKiro && r.kiro && !r.kiro.ok) msg(`Đã lưu ${r.id}, nhưng chưa gen được: ${r.kiro.error}`, 'err');
    else if (sendToKiro) msg(`Kiro đang gen ${r.request?.ticket_key || ''} (thường 3-10 phút). Dashboard tự cập nhật và kêu bíp khi xong.`, 'ok');
    else msg(`Đã lưu ${r.id}.`, 'ok');
    form.reset(); form.tester.value = localStorage.getItem('tc_tester') || '';
    images.length = 0; renderThumbs();
    await loadList(); openDetail(r.id);
  } catch (e) { msg(e.message, 'err'); }
  finally { btns.forEach((b) => (b.disabled = false)); }
}
form.addEventListener('submit', (e) => { e.preventDefault(); submit(true); });
$('#btn-draft').addEventListener('click', () => { if (form.reportValidity()) submit(false); });

// ---------- báo khi gen xong ----------
const lastStatus = {};
const FINAL = new Set(['done', 'failed']);
function beep() {
  try {
    const ctx = new AudioContext(); const o = ctx.createOscillator(); const g = ctx.createGain();
    o.connect(g); g.connect(ctx.destination); o.frequency.value = 880; g.gain.value = 0.15;
    o.start(); o.stop(ctx.currentTime + 0.35);
  } catch { /* trình duyệt chặn âm thanh */ }
}
function notifyDone(it) {
  const ok = it.status === 'done' && it.validate_exit === 0;
  const text = ok ? `${it.ticket_key}: gen xong ${it.total ?? ''} TC, validate PASS` : `${it.ticket_key}: ${STATUS_TEXT[it.status] || it.status}`;
  document.title = `${ok ? '✅' : '⚠️'} ${it.ticket_key} — TC Dashboard`;
  beep();
  if ('Notification' in window && Notification.permission === 'granted') {
    const n = new Notification('TC Dashboard', { body: text }); n.onclick = () => { window.focus(); openDetail(it.id); };
  }
  msg(text, ok ? 'ok' : 'err');
}
function waitingInfo(it) {
  if (it.status === 'cases_written') return 'Đã có cases.json, bấm "Export + Validate" nếu chưa có file Excel.';
  if (it.status === 'running') {
    const mins = Math.floor((Date.now() - new Date(it.sent_at || it.created_at)) / 60000);
    const p = it.progress;
    return p ? `Bước ${p.step}/${p.total}: ${p.message} · ${mins} phút` : `Đang đọc ticket… ${mins} phút`;
  }
  if (it.status === 'sent') {
    const mins = Math.floor((Date.now() - new Date(it.sent_at || it.created_at)) / 60000);
    const p = it.progress;
    if (p) return `Bước ${p.step}/${p.total}: ${p.message} · ${mins} phút`;
    if (mins >= 1) return `Không có tiến trình gen đang chạy. Bấm "Gửi lại Kiro" ở phần chi tiết.`;
    if (mins >= 3) return `⚠️ ${mins} phút chưa thấy Kiro phản hồi. Kiểm tra cửa sổ chat Kiro, hoặc bấm "Copy prompt" rồi dán vào chat.`;
    return `Đang chờ Kiro… ${mins} phút`;
  }
  if (it.finished_at) return `Xong lúc ${fmtTime(it.finished_at)}`;
  return '';
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) document.title = 'TC Dashboard — PHARMACY'; });
if ('Notification' in window && Notification.permission === 'default') {
  document.addEventListener('click', () => Notification.requestPermission(), { once: true });
}

// ---------- danh sách ----------
async function loadList() {
  try {
    const { items } = await api('/api/requests');
    items.forEach((it) => {
      const prev = lastStatus[it.id];
      if (prev !== undefined && prev !== it.status && FINAL.has(it.status)) notifyDone(it);
      lastStatus[it.id] = it.status;
    });
    $('#list-body').innerHTML = items.length ? items.map((it) => `
      <tr data-id="${esc(it.id)}">
        <td><b>${esc(it.ticket_key)}</b><br><span class="muted">${esc(it.tester || '')}</span></td>
        <td>${badge(it.status)}<br><span class="muted small">${esc(waitingInfo(it))}</span></td>
        <td>${it.total ?? '-'}</td>
        <td>${valBadge(it.validate_exit)}</td>
        <td>${fmtTime(it.created_at)}</td>
        <td class="nowrap">${it.xlsx_exists ? `<a class="btn" href="/api/requests/${encodeURIComponent(it.id)}/download" onclick="event.stopPropagation()" title="Tải Excel">⬇️</a>` : ''}
          <button class="del" data-del="${esc(it.id)}" title="Xóa lần gen này">🗑️</button></td>
      </tr>`).join('') : '<tr><td colspan="6" class="muted">Chưa có</td></tr>';
  } catch (e) { $('#list-body').innerHTML = `<tr><td colspan="6" class="msg err">${esc(e.message)}</td></tr>`; }
}
$('#list-body').addEventListener('click', async (e) => {
  const del = e.target.closest('[data-del]');
  if (del) {
    e.stopPropagation();
    const id = del.dataset.del;
    if (!confirm(`Xóa lần gen ${id}?\n(File Excel trong reports/ vẫn giữ lại)`)) return;
    try {
      await api(`/api/requests/${encodeURIComponent(id)}`, { method: 'DELETE' });
      if (currentId === id) $('#d-close').click();
      loadList();
    } catch (err) { alert(err.message); }
    return;
  }
  const tr = e.target.closest('tr[data-id]'); if (tr) openDetail(tr.dataset.id);
});
$('#btn-refresh').addEventListener('click', loadList);

// ---------- chi tiết ----------
const COLS = [
  ['tc_id', 'TC_ID'], ['title', 'Title', 1], ['module', 'Module'], ['priority', 'Priority'], ['type', 'Type'],
  ['preconditions', 'Preconditions', 1], ['test_data', 'Test Data', 1], ['steps', 'Steps', 1], ['expected', 'Expected Result', 1],
  ['tags', 'Tags'], ['status_ci', 'Status CI'], ['status_uat', 'Status UAT'], ['auto', 'Auto (Y/N)'],
  ['bug_id', 'Bug ID'], ['tester', 'Tester'], ['notes', 'Notes', 1],
];
function cell(v) {
  if (Array.isArray(v)) return v.map((x, i) => (/^\d+\./.test(String(x)) ? x : `${i + 1}. ${x}`)).join('\n');
  return v ?? '';
}
async function openDetail(id) {
  currentId = id;
  $('#detail-card').classList.remove('hidden');
  await renderDetail();
  clearInterval(pollTimer);
  pollTimer = setInterval(() => renderDetail(true), 5000);
  $('#detail-card').scrollIntoView({ behavior: 'smooth' });
}
async function renderDetail(silent) {
  if (!currentId) return;
  let d;
  try { d = await api(`/api/requests/${encodeURIComponent(currentId)}`); }
  catch (e) { if (!silent) $('#d-meta').innerHTML = `<p class="msg err">${esc(e.message)}</p>`; return; }
  const s = d.summary; const r = d.request;
  $('#d-title').innerHTML = `${esc(s.ticket_key)} ${badge(s.status)} <span class="muted small">${esc(waitingInfo(s))}</span>`;
  $('#d-meta').innerHTML = `
    <div><b>Ticket:</b> <a href="${esc(r.ticket_url)}" target="_blank" rel="noopener">${esc(r.ticket_url)}</a></div>
    <div><b>Confluence:</b> ${r.confluence_urls.length ? r.confluence_urls.map((u) => /^https?:/.test(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener">link</a>` : esc(u)).join(', ') : '-'}</div>
    <div><b>Tester:</b> ${esc(r.tester || '-')} · <b>Env:</b> ${esc(r.envs.join(', '))}</div>
    <div><b>Tạo:</b> ${fmtTime(r.created_at)} · <b>Gửi Kiro:</b> ${fmtTime(r.sent_at)}</div>
    <div><b>Số TC:</b> ${s.total ?? '-'} · <b>Validate:</b> ${valBadge(s.validate_exit)}</div>
    <div><b>File:</b> ${esc(s.xlsx || '-')}</div>
    ${r.description ? `<div style="grid-column:1/-1"><b>Mô tả:</b> <span style="white-space:pre-wrap">${esc(r.description)}</span></div>` : ''}
    ${s.summary ? `<div style="grid-column:1/-1"><b>Kiro tóm tắt:</b> <span style="white-space:pre-wrap">${esc(s.summary)}</span></div>` : ''}`;
  $('#d-images').innerHTML = r.images.map((f) =>
    `<div class="thumb"><img src="/api/requests/${encodeURIComponent(r.id)}/images/${encodeURIComponent(f)}" alt="${esc(f)}"></div>`).join('')
    + (r.files || []).map((f) =>
      `<a class="thumb file" href="/api/requests/${encodeURIComponent(r.id)}/files/${encodeURIComponent(f)}" title="Tải ${esc(f)}"><span>${fileIcon(f)}</span><small>${esc(f)}</small></a>`).join('');
  $('#d-prompt').textContent = d.prompt;
  const dl = $('#d-download');
  if (s.xlsx_exists) { dl.href = `/api/requests/${encodeURIComponent(r.id)}/download`; dl.classList.remove('hidden'); } else dl.classList.add('hidden');
  const cases = d.cases?.cases || [];
  $('#d-cases').innerHTML = cases.length
    ? `<thead><tr>${COLS.map(([, h]) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${
      cases.map((c) => `<tr>${COLS.map(([k, , wide]) => `<td class="${wide ? 'wide' : ''}">${esc(cell(c[k]))}</td>`).join('')}</tr>`).join('')}</tbody>`
    : `<tbody><tr><td class="muted">${s.status === 'sent' ? 'Kiro đang gen… (tự cập nhật mỗi 5 giây)' : 'Chưa có test case.'}</td></tr></tbody>`;
}
$('#d-close').addEventListener('click', () => { $('#detail-card').classList.add('hidden'); clearInterval(pollTimer); currentId = null; });
$('#d-run').addEventListener('click', async (e) => {
  e.target.disabled = true;
  try { await api(`/api/requests/${encodeURIComponent(currentId)}/run`, { method: 'POST' }); showLog('Kiro CLI đang gen request này. Log: run.log trong folder request.'); }
  catch (err) { showLog(`Chưa gen được: ${err.message}`); }
  finally { e.target.disabled = false; renderDetail(true); }
});
$('#d-copy').addEventListener('click', async () => {
  const text = `Làm theo yêu cầu sau:\n\n${$('#d-prompt').textContent}`;
  try { await navigator.clipboard.writeText(text); showLog('Đã copy prompt. Dán vào chat Kiro để chạy.'); }
  catch { showLog(text); }
});
$('#d-export').addEventListener('click', async (e) => {
  e.target.disabled = true; showLog('Đang chạy export_testcases.py + validate_testcases.py…');
  try {
    const r = await api(`/api/requests/${encodeURIComponent(currentId)}/export`, { method: 'POST' });
    if (r.error) showLog(r.error);
    else showLog(`[export exit ${r.export.code}]\n${r.export.out}\n\n[validate exit ${r.validate.code}]\n${r.validate.out}`);
  } catch (err) { showLog(err.message); }
  finally { e.target.disabled = false; renderDetail(true); loadList(); }
});
function showLog(text) { const el = $('#d-log'); el.textContent = text; el.classList.remove('hidden'); }
$('#d-images').addEventListener('click', (e) => {
  if (e.target.tagName !== 'IMG') return;
  const lb = document.createElement('div'); lb.className = 'lightbox';
  lb.innerHTML = `<img src="${e.target.src}" alt="">`; lb.onclick = () => lb.remove(); document.body.appendChild(lb);
});

form.tester.value = localStorage.getItem('tc_tester') || 'khangld10';
loadList();
setInterval(loadList, 5000); // luôn theo dõi để báo khi gen xong, kể cả khi đóng chi tiết
