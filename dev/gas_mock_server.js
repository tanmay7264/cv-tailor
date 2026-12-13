// Runs backend/Code.gs under Node with in-memory mocks of the Google services it uses, behind a tiny HTTP server.
// Usage: node dev/gas_mock_server.js PORT   (for tests only)
const fs = require('fs'), http = require('http'), vm = require('vm'), crypto = require('crypto'), path = require('path');
const PORT = +process.argv[2] || 8765, CLIENT_ID = 'test-client.apps.googleusercontent.com';
class Range { constructor(sh, r, c, h, w) { Object.assign(this, { sh, r, c, h, w }); }
  getValues() { const o = []; for (let i = 0; i < this.h; i++) { const row = []; for (let j = 0; j < this.w; j++) row.push(this.sh.get(this.r + i, this.c + j)); o.push(row); } return o; }
  setValues(v) { v.forEach((row, i) => row.forEach((x, j) => this.sh.set(this.r + i, this.c + j, x))); return this; }
  getValue() { return this.sh.get(this.r, this.c); } setValue(x) { this.sh.set(this.r, this.c, x); return this; }
  setFontWeight() { return this; } insertCheckboxes() { return this; }
  clearDataValidations() { return this; } clearContent() { for (let i = 0; i < this.h; i++) for (let j = 0; j < this.w; j++) { const row = this.sh.rows[this.r + i - 1]; if (row && row.length >= this.c + j) row[this.c + j - 1] = ''; } while (this.sh.rows.length && this.sh.rows[this.sh.rows.length - 1].every(x => x === '')) this.sh.rows.pop(); return this; }
  createTextFinder(t) { const self = this; return { matchEntireCell() { return this; }, findNext() {
    for (let i = 0; i < self.h; i++) for (let j = 0; j < self.w; j++) if (String(self.sh.get(self.r + i, self.c + j)) === t) return { getRow: () => self.r + i }; return null; } }; } }
class Sheet { constructor(name) { this.name = name; this.rows = []; this.maxCols = 26; }
  get(r, c) { const row = this.rows[r - 1] || []; const v = row[c - 1]; return v === undefined ? '' : v; }
  set(r, c, x) { while (this.rows.length < r) this.rows.push([]); const row = this.rows[r - 1]; while (row.length < c) row.push(''); row[c - 1] = (typeof x === 'string' && x[0] === "'") ? x.slice(1) : x; if (c > this.maxCols) throw new Error('column out of range ' + c); }
  getLastRow() { return this.rows.length; } getLastColumn() { return Math.max(0, ...this.rows.map(r => { let n = r.length; while (n && r[n - 1] === '') n--; return n; })); }
  getMaxRows() { return Math.max(1000, this.rows.length); } insertRowsAfter() {}
  getMaxColumns() { return this.maxCols; } insertColumnsAfter(a, n) { this.maxCols += n; }
  getRange(a, b, h, w) { if (typeof a === 'string') return new Range(this, 2, 6, 1, 1); return new Range(this, a, b, h || 1, w || 1); }
  appendRow(v) { this.rows.push([]); v.forEach((x, j) => this.set(this.rows.length, j + 1, x)); }
  deleteRow(r) { this.rows.splice(r - 1, 1); } setFrozenRows() {} }
const book = {}; const ss = { getSheetByName: n => book[n] || null, insertSheet: n => (book[n] = new Sheet(n)), getSheets: () => Object.values(book), deleteSheet: s => delete book[s.name] };
const props = { GOOGLE_CLIENT_ID: CLIENT_ID, ADMIN_EMAILS: 'owner@example.com', AI_KEY: 'owner-secret', AI_PROVIDER: 'anthropic', DAILY_CAP: '3' };
const cache = {};
const ctx = {
  SpreadsheetApp: { getActive: () => ss },
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null }) },
  CacheService: { getScriptCache: () => ({ get: k => cache[k] || null, put: (k, v) => { cache[k] = v; } }) },
  LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
  Session: { getScriptTimeZone: () => 'Asia/Kolkata' },
  Utilities: { DigestAlgorithm: { SHA_256: 'sha256' }, computeDigest: (a, s) => [...crypto.createHash('sha256').update(s).digest()].map(b => b > 127 ? b - 256 : b),
    formatDate: d => new Date(d.getTime() + 5.5 * 3600e3).toISOString().slice(0, 10) },
  ContentService: { MimeType: { JSON: 'json' }, createTextOutput: s => ({ setMimeType() { return this; }, s }) },
  UrlFetchApp: { fetch: (url, opt) => {
    if (url.startsWith('https://oauth2.googleapis.com/tokeninfo')) {
      const tok = decodeURIComponent(url.split('id_token=')[1]); let p;
      try { p = JSON.parse(Buffer.from(tok.split('.')[1], 'base64url').toString()); } catch (e) { return { getResponseCode: () => 400, getContentText: () => '{}' }; }
      if (tok.split('.')[2] !== 'valid-signature') return { getResponseCode: () => 400, getContentText: () => '{}' };
      return { getResponseCode: () => 200, getContentText: () => JSON.stringify(Object.assign({ iss: 'https://accounts.google.com', email_verified: 'true' }, p)) };
    }
    if (url.startsWith('https://api.anthropic.com')) { ctx.__aiCalls = (ctx.__aiCalls || 0) + 1;
      const h = opt.headers || {}; if (h['x-api-key'] !== 'owner-secret') return { getResponseCode: () => 401, getContentText: () => '{"error":{"message":"bad key"}}' };
      return { getResponseCode: () => 200, getContentText: () => JSON.stringify({ content: [{ type: 'text', text: '{"echo":"owner-key-ok"}' }] }) }; }
    throw new Error('unexpected fetch ' + url); } },
  console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'backend', 'Code.gs'), 'utf8'), ctx);
vm.runInContext('setup()', ctx);
// reproduce real Sheets: checkbox cells (FALSE) down to row 1000 in Users!F make getLastRow() = 1000
for (let r = 2; r <= 1000; r++) book.Users.set(r, 6, false);
http.createServer((req, res) => {
  const cors = { 'access-control-allow-origin': '*', 'content-type': 'application/json' };
  if (req.method === 'GET' && req.url.startsWith('/__dump')) { res.writeHead(200, cors); return res.end(JSON.stringify({ book: Object.fromEntries(Object.entries(book).map(([k, v]) => [k, v.rows])), aiCalls: ctx.__aiCalls || 0 })); }
  let b = ''; req.on('data', d => b += d); req.on('end', () => {
    let out; try { out = req.method === 'POST' ? ctx.doPost({ postData: { contents: b } }) : ctx.doGet(); } catch (e) { out = { s: JSON.stringify({ ok: false, error: 'crash', message: String(e.stack) }) }; }
    res.writeHead(200, cors); res.end(out.s); });
}).listen(PORT, () => console.log('gas mock on', PORT));
