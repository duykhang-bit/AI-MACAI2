// TC Dashboard: form nhập ticket/Confluence/mô tả/ảnh -> gửi Kiro gen test case theo AGENTS.md.
// Chạy: node tc-dashboard/server.js  ->  http://localhost:5173
// Không cần npm install. Chỉ nghe trên 127.0.0.1.
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawn, execFile } = require('child_process');

const PORT = Number(process.env.TC_DASHBOARD_PORT || 5173);
const HOST = '127.0.0.1';
const APP_DIR = __dirname;
const WORKSPACE = path.resolve(APP_DIR, '..');
const REQ_DIR = path.join(APP_DIR, 'requests');
const PUBLIC_DIR = path.join(APP_DIR, 'public');
const REPORTS_DIR = path.join(WORKSPACE, 'reports');
const KIRO_DIR = process.env.KIRO_HOME || path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Kiro');
const KIRO_EXE = path.join(KIRO_DIR, 'Kiro.exe');
const KIRO_CLI = path.join(KIRO_DIR, 'resources', 'app', 'out', 'cli.js');
const PY = process.env.TC_PYTHON || 'py';

const MAX_BODY = 40 * 1024 * 1024; // 40 MB (ảnh base64)
const IMG_EXT = new Set(['.png', '.jpg', '.jpeg', '.gif', '.webp']);
const ID_RE = /^[A-Za-z0-9_-]{1,80}$/;
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp',
  '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
};

fs.mkdirSync(REQ_DIR, { recursive: true });

// ---------- helpers ----------
function send(res, code, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(code, { 'Content-Type': MIME['.json'], 'Cache-Control': 'no-store' });
  res.end(body);
}
function readJson(file, fallback = null) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')); } catch { return fallback; }
}
function writeJson(file, obj) { fs.writeFileSync(file, JSON.stringify(obj, null, 2), 'utf8'); }
function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0; const chunks = [];
    req.on('data', (c) => {
      size += c.length;
      if (size > MAX_BODY) { reject(Object.assign(new Error('Body quá lớn (tối đa 40 MB)'), { status: 413 })); req.destroy(); return; }
      chunks.push(c);
    });
    req.on('end', () => {
      try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}')); }
      catch { reject(Object.assign(new Error('JSON không hợp lệ'), { status: 400 })); }
    });
    req.on('error', reject);
  });
}
function rel(p) { return path.relative(WORKSPACE, p).split(path.sep).join('/'); }
function reqPath(id, ...parts) {
  if (!ID_RE.test(id)) throw Object.assign(new Error('id không hợp lệ'), { status: 400 });
  const p = path.join(REQ_DIR, id, ...parts);
  if (!p.startsWith(path.join(REQ_DIR, id))) throw Object.assign(new Error('path không hợp lệ'), { status: 400 });
  return p;
}
function safeName(name, i, fallbackExt) {
  let ext = path.extname(name || '').toLowerCase();
  if (!/^\.[a-z0-9]{1,10}$/.test(ext)) ext = fallbackExt || '.bin';
  const base = path.basename(name || `file-${i}`, path.extname(name || '')).replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 60) || `file-${i}`;
  return `${String(i + 1).padStart(2, '0')}-${base}${ext}`;
}
function parseTicketKey(text) {
  const m = String(text || '').match(/\b([A-Z][A-Z0-9]+-\d+)\b/);
  return m ? m[1] : '';
}
function isHttpUrl(s) { try { const u = new URL(s); return u.protocol === 'https:' || u.protocol === 'http:'; } catch { return false; } }
function slug(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D')
    .replace(/[^A-Za-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 40);
}

// ---------- prompt cho Kiro ----------
function buildPrompt(id, r) {
  const dir = `tc-dashboard/requests/${id}`;
  const xlsx = `reports/TC_${r.ticket_key}${r.name_slug ? '_' + r.name_slug : ''}.xlsx`;
  const conf = r.confluence_urls.length ? r.confluence_urls.map((u) => `  - ${u}`).join('\n') : '  - (không có)';
  const imgs = r.images.length ? r.images.map((f) => `  - ${dir}/images/${f}`).join('\n') : '  - (không có)';
  const files = (r.files || []).length ? r.files.map((f) => `  - ${dir}/files/${f}`).join('\n') : '  - (không có)';
  return `# Yêu cầu gen test case từ TC Dashboard — ${r.ticket_key}

Gen test case theo đúng chuẩn trong \`AGENTS.md\` (mục Tester, 16 cột), quy trình "viết test case từ ticket".

## Input
- Ticket: ${r.ticket_url} (key: ${r.ticket_key})
- Confluence:
${conf}
- Tester: ${r.tester || '-'}
- Môi trường: ${r.envs.join(', ')}
- Mô tả / yêu cầu thêm của tester:
${r.description ? r.description.split('\n').map((l) => '  > ' + l).join('\n') : '  > (không có)'}
- Ảnh đính kèm (xem trực tiếp file):
${imgs}
- File đính kèm khác (HTML wireframe, PDF, Excel, text...; đọc nội dung file, HTML thì đọc như mockup màn hình):
${files}

## Việc cần làm
0. Sau MỖI bước dưới đây, ghi đè file \`${dir}/progress.json\` để dashboard hiển thị tiến độ:
   \`{"step": <1-5>, "total": 5, "message": "<đang làm gì, vd: Đã đọc ticket + 3 sub-task>", "at": "<ISO time>"}\`
1. Đọc ticket qua MCP \`ai-context-engine-company\` (\`jira_get_issue\`, chain_id PHARMACY): description, comment, attachment, toàn bộ sub-task/story liên quan. Đọc các page Confluence ở trên bằng \`get_confluence_page\` nếu có.
2. Viết test case bám theo Rule / AC / API contract của ticket, mô tả và ảnh ở trên. Coverage tối thiểu 1 \`#happy-path\` + 2 \`#negative\`, áp dụng BVA/EP/Decision Table khi phù hợp. Giá trị chưa chốt ghi \`[NEEDS CLARIFICATION: ...]\`.
3. Ghi file \`${dir}/cases.json\` đúng format trong docstring của \`reports/export_testcases.py\`. meta: project = "${r.ticket_key} - <tên ticket>", jira = "${r.ticket_key}", tester = "${r.tester || '-'}", envs = ${JSON.stringify(r.envs)}, release = fix version của ticket. Mọi case: Status CI/UAT = Norun, Bug ID = "-", Notes có "chain_id: PHARMACY | Jira: ${r.ticket_key}".
4. Chạy \`py reports/export_testcases.py ${dir}/cases.json -o ${xlsx}\` rồi \`py reports/validate_testcases.py ${xlsx}\`. Validate fail thì sửa cases.json và chạy lại tới khi exit 0.
5. Ghi \`${dir}/result.json\`:
   \`{"status": "done" | "failed", "xlsx": "${xlsx}", "validate_exit": <0|1|2>, "total": <số case>, "summary": "<tóm tắt ngắn, nêu điểm cần BA làm rõ>", "finished_at": "<ISO time>"}\`

## Giới hạn
- Chỉ gen test case. Không chạy test, không log bug, không đổi status Jira trừ khi phần mô tả ở trên yêu cầu rõ.
- Không bịa nội dung ticket: chỉ dựa vào ticket, Confluence, mô tả và ảnh.
`;
}

// ---------- trạng thái ----------
function requestSummary(id) {
  const r = readJson(reqPath(id, 'request.json'));
  if (!r) return null;
  const result = readJson(reqPath(id, 'result.json'));
  const cases = readJson(reqPath(id, 'cases.json'));
  const progress = readJson(reqPath(id, 'progress.json'));
  let status = r.status || 'draft';
  if (running.has(id)) status = 'running';
  if (status === 'running') { /* đang chạy, giữ nguyên */ }
  else if (result && result.status) status = result.status;
  else if (cases && r.last_export?.validate_exit === 0) status = 'done';
  else if (cases && (status === 'sent' || status === 'draft')) status = 'cases_written';
  const xlsx = (result && result.xlsx) || r.last_export?.xlsx || '';
  return {
    id, ticket_key: r.ticket_key, ticket_url: r.ticket_url, tester: r.tester, created_at: r.created_at,
    sent_at: r.sent_at || null, status, total: cases?.cases?.length ?? result?.total ?? null,
    validate_exit: r.last_export?.validate_exit ?? result?.validate_exit ?? null,
    xlsx, xlsx_exists: !!xlsx && fs.existsSync(path.join(WORKSPACE, xlsx)),
    summary: result?.summary || '', progress: progress || null,
    finished_at: result?.finished_at || r.last_export?.at || null,
  };
}

// Kiro CLI chạy headless: kiro-cli chat --no-interactive (https://kiro.dev/docs/cli/headless/)
function findKiroCli() {
  const cands = [process.env.KIRO_CLI_BIN, 'C:\\Program Files\\Kiro-Cli\\kiro-cli.exe',
    path.join(process.env.LOCALAPPDATA || '', 'Kiro-Cli', 'kiro-cli.exe'),
    path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Kiro-Cli', 'kiro-cli.exe')].filter(Boolean);
  for (const c of cands) if (fs.existsSync(c)) return c;
  for (const d of String(process.env.PATH || '').split(path.delimiter)) {
    const p = path.join(d, 'kiro-cli.exe');
    if (d && fs.existsSync(p)) return p;
  }
  return null;
}
// Tool được tự duyệt khi chạy không có người bấm Allow. Mặc định: đọc/ghi file, shell, MCP công ty.
const KIRO_TRUST = process.env.KIRO_CLI_TRUST || 'read,write,shell,@ai-context-engine-company';
const running = new Map(); // id -> child

function runKiro(id) {
  const dir = reqPath(id);
  const r = readJson(path.join(dir, 'request.json'));
  const bin = findKiroCli();
  if (!bin) {
    return Promise.resolve({ ok: false, error: 'Chưa cài Kiro CLI (kiro-cli.exe), nên chưa tự gen được. Cài bằng: irm https://cli.kiro.dev/install.ps1 | iex, rồi chạy "kiro-cli login" một lần.' });
  }
  if (running.has(id)) return Promise.resolve({ ok: true, already: true });
  for (const f of ['result.json', 'progress.json']) { try { fs.unlinkSync(path.join(dir, f)); } catch { /* chưa có */ } }
  const prompt = `${fs.readFileSync(path.join(dir, 'prompt.md'), 'utf8')}\n\nẢnh và file đính kèm nằm trong ${rel(dir)}/images và ${rel(dir)}/files, đọc trực tiếp bằng tool đọc file. Làm đủ các bước rồi dừng.`;
  const args = ['chat', '--no-interactive', `--trust-tools=${KIRO_TRUST}`];
  const log = fs.openSync(path.join(dir, 'run.log'), 'w');
  return new Promise((resolve) => {
    const child = spawn(bin, args, { cwd: WORKSPACE, stdio: ['pipe', log, log], windowsHide: true });
    child.on('error', (e) => { fs.closeSync(log); resolve({ ok: false, error: e.message }); });
    child.on('spawn', () => {
      running.set(id, child);
      child.stdin.end(prompt, 'utf8'); // prompt qua stdin, tránh giới hạn độ dài dòng lệnh
      resolve({ ok: true });
    });
    child.on('exit', (code) => {
      running.delete(id);
      try { fs.closeSync(log); } catch { /* đã đóng */ }
      const cur = readJson(path.join(dir, 'request.json')) || r;
      cur.kiro_exit = code; cur.kiro_finished_at = new Date().toISOString();
      writeJson(path.join(dir, 'request.json'), cur);
      if (!fs.existsSync(path.join(dir, 'result.json'))) {
        writeJson(path.join(dir, 'result.json'), {
          status: 'failed', validate_exit: null, finished_at: cur.kiro_finished_at,
          summary: `Kiro CLI dừng (exit ${code}) mà chưa ghi result.json. Xem ${rel(dir)}/run.log.`,
        });
      }
    });
  });
}

function runPy(args) {
  return new Promise((resolve) => {
    execFile(PY, args, { cwd: WORKSPACE, timeout: 120000, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, stdout, stderr) => {
      resolve({ code: err ? (typeof err.code === 'number' ? err.code : 2) : 0, out: `${stdout || ''}${stderr || ''}`.trim() });
    });
  });
}

async function exportAndValidate(id) {
  const dir = reqPath(id);
  const r = readJson(path.join(dir, 'request.json'));
  const casesFile = path.join(dir, 'cases.json');
  if (!fs.existsSync(casesFile)) return { ok: false, error: 'Chưa có cases.json (Kiro chưa gen xong).' };
  const result = readJson(path.join(dir, 'result.json')) || {};
  const xlsx = result.xlsx || `reports/TC_${r.ticket_key}${r.name_slug ? '_' + r.name_slug : ''}.xlsx`;
  const exp = await runPy(['reports/export_testcases.py', rel(casesFile), '-o', xlsx]);
  const val = exp.code === 0 ? await runPy(['reports/validate_testcases.py', xlsx]) : { code: 2, out: 'Bỏ qua validate vì export lỗi.' };
  r.last_export = { xlsx, export_exit: exp.code, validate_exit: val.code, at: new Date().toISOString() };
  writeJson(path.join(dir, 'request.json'), r);
  return { ok: exp.code === 0 && val.code === 0, xlsx, export: exp, validate: val };
}

// ---------- routes ----------
async function handleApi(req, res, url) {
  const parts = url.pathname.split('/').filter(Boolean); // ['api','requests',id,action,...]
  if (parts[1] !== 'requests') return send(res, 404, { error: 'not found' });

  if (parts.length === 2 && req.method === 'GET') {
    const ids = fs.readdirSync(REQ_DIR, { withFileTypes: true }).filter((d) => d.isDirectory() && ID_RE.test(d.name) && !d.name.startsWith('_')).map((d) => d.name);
    const list = ids.map(requestSummary).filter(Boolean).sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
    return send(res, 200, { items: list });
  }

  if (parts.length === 2 && req.method === 'POST') {
    const b = await readBody(req);
    const ticket_url = String(b.ticket_url || '').trim();
    const ticket_key = parseTicketKey(ticket_url);
    if (!ticket_key) return send(res, 400, { error: 'Không đọc được mã ticket (vd NTSALES-6681) từ link/mã đã nhập.' });
    const confluence_urls = (Array.isArray(b.confluence_urls) ? b.confluence_urls : String(b.confluence_urls || '').split(/\s+/))
      .map((s) => String(s).trim()).filter(Boolean);
    const badConf = confluence_urls.filter((u) => !isHttpUrl(u) && !/^\d+$/.test(u));
    if (badConf.length) return send(res, 400, { error: `Link Confluence không hợp lệ: ${badConf.join(', ')}` });
    const envs = (Array.isArray(b.envs) && b.envs.length ? b.envs : ['CI', 'UAT']).filter((e) => ['CI', 'UAT'].includes(e));
    const images = Array.isArray(b.images) ? b.images : [];
    if (images.length > 20) return send(res, 400, { error: 'Tối đa 20 file.' });

    const id = `${new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)}_${ticket_key}`;
    const dir = reqPath(id);
    fs.mkdirSync(path.join(dir, 'images'), { recursive: true });
    const saved = []; const savedFiles = [];
    images.forEach((img, i) => {
      const m = String(img.data || '').match(/^data:([^;,]*)(;[^,]*)?;base64,(.*)$/s);
      if (!m) return;
      const buf = Buffer.from(m[3], 'base64');
      const im = m[1].match(/^image\/(png|jpe?g|gif|webp)$/);
      if (im) {
        const name = safeName(img.name, i, `.${im[1] === 'jpeg' ? 'jpg' : im[1]}`);
        fs.writeFileSync(path.join(dir, 'images', name), buf);
        saved.push(name);
      } else {
        fs.mkdirSync(path.join(dir, 'files'), { recursive: true });
        const name = safeName(img.name, i, '.bin');
        fs.writeFileSync(path.join(dir, 'files', name), buf);
        savedFiles.push(name);
      }
    });
    const r = {
      id, ticket_url: isHttpUrl(ticket_url) ? ticket_url : `https://reqs.frt.vn/browse/${ticket_key}`, ticket_key,
      confluence_urls, description: String(b.description || '').slice(0, 20000), tester: String(b.tester || '').trim().slice(0, 60),
      envs: envs.length ? envs : ['CI', 'UAT'], name_slug: slug(b.name || ''), images: saved, files: savedFiles,
      status: 'draft', created_at: new Date().toISOString(),
    };
    writeJson(path.join(dir, 'request.json'), r);
    fs.writeFileSync(path.join(dir, 'prompt.md'), buildPrompt(id, r), 'utf8');

    let kiro = null;
    if (b.send_to_kiro !== false) {
      kiro = await runKiro(id);
      if (kiro.ok) { r.status = 'sent'; r.sent_at = new Date().toISOString(); writeJson(path.join(dir, 'request.json'), r); }
    }
    return send(res, 201, { id, kiro, request: requestSummary(id) });
  }

  const id = parts[2];
  reqPath(id); // validate id
  if (!fs.existsSync(reqPath(id, 'request.json'))) return send(res, 404, { error: 'Không tìm thấy request' });
  const action = parts[3];

  if (!action && req.method === 'GET') {
    return send(res, 200, {
      summary: requestSummary(id), request: readJson(reqPath(id, 'request.json')),
      prompt: fs.readFileSync(reqPath(id, 'prompt.md'), 'utf8'),
      cases: readJson(reqPath(id, 'cases.json')), result: readJson(reqPath(id, 'result.json')),
    });
  }
  if (action === 'run' && req.method === 'POST') {
    const kiro = await runKiro(id);
    if (kiro.ok) {
      const r = readJson(reqPath(id, 'request.json'));
      r.status = 'sent'; r.sent_at = new Date().toISOString();
      writeJson(reqPath(id, 'request.json'), r);
    }
    return send(res, kiro.ok ? 200 : 500, kiro);
  }
  if (action === 'export' && req.method === 'POST') {
    return send(res, 200, await exportAndValidate(id));
  }
  if (action === 'download' && req.method === 'GET') {
    const s = requestSummary(id);
    const file = s.xlsx && path.resolve(WORKSPACE, s.xlsx);
    if (!file || !file.startsWith(REPORTS_DIR + path.sep) || !fs.existsSync(file)) return send(res, 404, { error: 'Chưa có file xlsx' });
    res.writeHead(200, {
      'Content-Type': MIME['.xlsx'],
      'Content-Disposition': `attachment; filename="${path.basename(file)}"`,
    });
    return fs.createReadStream(file).pipe(res);
  }
  if (!action && req.method === 'DELETE') {
    // xóa mềm: chuyển sang requests/_deleted/, không xóa file thật
    const trash = path.join(REQ_DIR, '_deleted');
    fs.mkdirSync(trash, { recursive: true });
    fs.renameSync(reqPath(id), path.join(trash, `${id}_${Date.now()}`));
    return send(res, 200, { ok: true });
  }
  if (action === 'files' && req.method === 'GET' && parts[4]) {
    const name = path.basename(decodeURIComponent(parts[4]));
    const file = reqPath(id, 'files', name);
    if (!fs.existsSync(file)) return send(res, 404, { error: 'not found' });
    // luôn tải về, không render (tránh chạy HTML/JS lạ trên origin localhost)
    res.writeHead(200, { 'Content-Type': 'application/octet-stream', 'Content-Disposition': `attachment; filename="${name}"`, 'X-Content-Type-Options': 'nosniff' });
    return fs.createReadStream(file).pipe(res);
  }
  if (action === 'images' && req.method === 'GET' && parts[4]) {
    const name = path.basename(parts[4]);
    const file = reqPath(id, 'images', name);
    if (!IMG_EXT.has(path.extname(name).toLowerCase()) || !fs.existsSync(file)) return send(res, 404, { error: 'not found' });
    res.writeHead(200, { 'Content-Type': MIME[path.extname(name).toLowerCase()] });
    return fs.createReadStream(file).pipe(res);
  }
  return send(res, 404, { error: 'not found' });
}

function serveStatic(req, res, url) {
  const p = url.pathname === '/' ? '/index.html' : url.pathname;
  const file = path.join(PUBLIC_DIR, path.normalize(p).replace(/^([/\\])+/, ''));
  if (!file.startsWith(PUBLIC_DIR) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.writeHead(404); return res.end('Not found');
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  try {
    if (url.pathname.startsWith('/api/')) {
      // chặn request cross-site từ trang web khác gọi vào localhost
      const origin = req.headers.origin;
      if (req.method !== 'GET' && origin && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) {
        return send(res, 403, { error: 'forbidden origin' });
      }
      return await handleApi(req, res, url);
    }
    return serveStatic(req, res, url);
  } catch (e) {
    return send(res, e.status || 500, { error: e.message });
  }
});

server.listen(PORT, HOST, () => {
  console.log(`TC Dashboard: http://localhost:${PORT}`);
  console.log(`Workspace: ${WORKSPACE}`);
  console.log(`Kiro CLI: ${findKiroCli() || 'CHƯA CÀI (irm https://cli.kiro.dev/install.ps1 | iex)'}`);
});
