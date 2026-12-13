/**
 * CV Tailor backend: Google Apps Script web app bound to a Google Sheet.
 * Built by Tanmay Narnaware (https://tanmayportfolio.me). MIT licence.
 *
 * What it does
 *  - Verifies "Sign in with Google" ID tokens (audience = your OAuth client ID).
 *  - Stores every user, profile and CV in this spreadsheet (tabs: Users, Profiles, CVs, Usage, Log).
 *  - Optional: runs AI calls on the OWNER's key for users you switch on (Users tab, column ownerKey = TRUE),
 *    with a daily cap per user. By default users bring their own key and the backend never sees it.
 *
 * Setup (once): see backend/README.md. In short: Extensions → Apps Script in the Sheet, paste this file,
 * run setup(), set Script Properties, Deploy → Web app (Execute as: Me, Who has access: Anyone).
 *
 * Script Properties
 *  GOOGLE_CLIENT_ID   required  OAuth 2.0 Web client ID (…apps.googleusercontent.com)
 *  ALLOWED_ORIGINS    optional  informational only (Apps Script can't read the Origin header)
 *  ADMIN_EMAILS       optional  comma list; admins get ownerKey automatically
 *  AI_PROVIDER        optional  anthropic | openai | gemini  (owner key)
 *  AI_MODEL           optional  model id, e.g. claude-sonnet-5-5, gpt-6.2-sol, gemini-flash-latest
 *  AI_KEY             optional  the owner's API key (never sent to the browser)
 *  DAILY_CAP          optional  owner-key AI calls per user per day (default 40)
 */

const SHEETS = {
  Users:    ['email', 'name', 'picture', 'createdAt', 'lastLogin', 'ownerKey', 'dailyCap', 'status', 'cvCount'],
  Profiles: ['email', 'updatedAt', 'name', 'headline', 'phone', 'location', 'template', 'data…'],
  CVs:      ['id', 'email', 'createdAt', 'updatedAt', 'title', 'company', 'role', 'template', 'ats', 'data…'],
  Usage:    ['date', 'email', 'calls'],
  Log:      ['time', 'email', 'action', 'detail']
};
const CHUNK = 45000;           // a cell holds 50,000 characters; long JSON is split across columns
const DATA_COL = { Profiles: 8, CVs: 10 };   // 1-based column where the JSON starts

/* ---------------- entry points ---------------- */
function doGet() {
  return json_({ ok: true, app: 'cv-tailor-backend', time: new Date().toISOString() });
}

function doPost(e) {
  let req = {};
  try { req = JSON.parse(e.postData && e.postData.contents || '{}'); } catch (err) { return json_({ ok: false, error: 'bad_json' }); }
  try {
    const user = auth_(req.idToken);
    const out = route_(req.action, req, user);
    return json_(Object.assign({ ok: true }, out));
  } catch (err) {
    const code = err && err.code || 'server_error';
    if (code === 'server_error') log_('', 'error', String(err && err.stack || err).slice(0, 500));
    return json_({ ok: false, error: code, message: String(err && err.message || '') });
  }
}

function route_(action, req, user) {
  switch (action) {
    case 'me':            return me_(user);
    case 'saveProfile':   return saveProfile_(user, req.profile);
    case 'listCVs':       return { cvs: listCVs_(user) };
    case 'getCV':         return { cv: getCV_(user, req.id) };
    case 'saveCV':        return saveCV_(user, req.id, req.record);
    case 'patchCV':       return patchCV_(user, req.id, req.patch);
    case 'deleteCV':      return deleteCV_(user, req.id);
    case 'ai':            return ai_(user, req.prompt, req.json);
    case 'deleteMyData':  return deleteMyData_(user);
    default: throw err_('unknown_action');
  }
}

/* ---------------- auth: Google ID token ---------------- */
function auth_(idToken) {
  if (!idToken) throw err_('not_signed_in');
  const cache = CacheService.getScriptCache();
  const key = 'tok_' + sha_(idToken);
  const hit = cache.get(key);
  if (hit) return JSON.parse(hit);
  const res = UrlFetchApp.fetch('https://oauth2.googleapis.com/tokeninfo?id_token=' + encodeURIComponent(idToken), { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) throw err_('bad_token');
  const t = JSON.parse(res.getContentText());
  const cid = prop_('GOOGLE_CLIENT_ID');
  if (!cid || t.aud !== cid) throw err_('bad_audience');
  if (!/^(https:\/\/)?accounts\.google\.com$/.test(t.iss)) throw err_('bad_issuer');
  if (String(t.email_verified) !== 'true') throw err_('email_not_verified');
  const left = Number(t.exp) - Math.floor(Date.now() / 1000);
  if (left <= 0) throw err_('token_expired');
  const user = { email: String(t.email).toLowerCase(), name: t.name || '', picture: t.picture || '' };
  cache.put(key, JSON.stringify(user), Math.min(left, 3000));
  return user;
}

/* ---------------- users and profiles ---------------- */
function me_(user) {
  const sh = sheet_('Users');
  const row = findRow_(sh, 1, user.email);
  const now = new Date();
  const admin = admins_().indexOf(user.email) >= 0;
  let rec;
  withLock_(() => {
    if (row) {
      sh.getRange(row, 2, 1, 4).setValues([[user.name, user.picture, sh.getRange(row, 4).getValue(), now]]);
      rec = sh.getRange(row, 1, 1, SHEETS.Users.length).getValues()[0];
    } else {
      rec = [user.email, user.name, user.picture, now, now, admin, '', 'active', 0];
      append_(sh, rec);
      log_(user.email, 'signup', '');
    }
  });
  if (rec[7] === 'blocked') throw err_('blocked');
  const p = readProfile_(user.email);
  const ownerKey = admin || rec[5] === true || String(rec[5]).toUpperCase() === 'TRUE';
  return {
    user: { email: user.email, name: user.name, picture: user.picture, admin: admin },
    profile: p,
    ownerKey: ownerKey && !!prop_('AI_KEY'),
    ownerProvider: ownerKey ? (prop_('AI_PROVIDER') || 'anthropic') : '',
    cap: capFor_(rec), used: usedToday_(user.email)
  };
}

function readProfile_(email) {
  const sh = sheet_('Profiles'); const row = findRow_(sh, 1, email);
  if (!row) return null;
  const s = readData_(sh, row, DATA_COL.Profiles);
  try { return s ? JSON.parse(s) : null; } catch (e) { return null; }
}

function saveProfile_(user, profile) {
  if (!profile || typeof profile !== 'object') throw err_('bad_profile');
  const s = JSON.stringify(profile);
  if (s.length > CHUNK * 40) throw err_('too_large');
  const pe = profile.person || {}, d = profile.design || {};
  const sh = sheet_('Profiles');
  withLock_(() => {
    let row = findRow_(sh, 1, user.email);
    if (!row) row = append_(sh, [user.email]);
    sh.getRange(row, 1, 1, DATA_COL.Profiles - 1).setValues([[user.email, new Date(), pe.name || '', pe.headline || '', pe.phone || '', pe.location || '', d.template || '']]);
    writeData_(sh, row, DATA_COL.Profiles, s);
  });
  return { saved: true };
}

/* ---------------- CVs ---------------- */
function listCVs_(user) {
  const sh = sheet_('CVs'); const n = sh.getLastRow() - 1;
  if (n < 1) return [];
  const v = sh.getRange(2, 1, n, DATA_COL.CVs - 1).getValues();
  return v.filter(r => r[1] === user.email).map(r => ({
    id: r[0], createdAt: +new Date(r[2]), updatedAt: +new Date(r[3]), title: r[4], company: r[5], role: r[6], tpl: r[7], tplName: r[7], ats: r[8] === '' ? null : r[8]
  })).sort((a, b) => b.updatedAt - a.updatedAt);
}

function getCV_(user, id) {
  const sh = sheet_('CVs'); const row = ownRow_(sh, user, id);
  if (!row) return null;
  const s = readData_(sh, row, DATA_COL.CVs);
  return s ? Object.assign(JSON.parse(s), { id: id }) : null;
}

function saveCV_(user, id, rec) {
  if (!id || !/^cv_[a-z0-9]+$/i.test(id)) throw err_('bad_id');
  if (!rec || typeof rec !== 'object') throw err_('bad_record');
  const s = JSON.stringify(rec);
  if (s.length > CHUNK * 40) throw err_('too_large');
  const sh = sheet_('CVs');
  let isNew = false;
  withLock_(() => {
    let row = findRow_(sh, 1, id);
    if (row && sh.getRange(row, 2).getValue() !== user.email) throw err_('forbidden');
    if (!row) { row = append_(sh, [id]); isNew = true; }
    sh.getRange(row, 1, 1, DATA_COL.CVs - 1).setValues([[id, user.email, new Date(rec.createdAt || Date.now()), new Date(rec.updatedAt || Date.now()),
      String(rec.title || '').slice(0, 200), String(rec.company || '').slice(0, 200), String(rec.role || '').slice(0, 200), rec.tplName || rec.tpl || '', rec.ats == null ? '' : rec.ats]]);
    writeData_(sh, row, DATA_COL.CVs, s);
    if (isNew) bumpCvCount_(user.email, 1);
  });
  if (isNew) log_(user.email, 'cv_created', [rec.company, rec.role].filter(String).join(' · '));
  return { saved: true, id: id };
}

function patchCV_(user, id, patch) {
  const cv = getCV_(user, id); if (!cv) throw err_('not_found');
  delete cv.id;
  ['title', 'updatedAt'].forEach(k => { if (patch && patch[k] != null) cv[k] = patch[k]; });
  return saveCV_(user, id, cv);
}

function deleteCV_(user, id) {
  const sh = sheet_('CVs');
  withLock_(() => { const row = ownRow_(sh, user, id); if (row) { sh.deleteRow(row); bumpCvCount_(user.email, -1); } });
  return { deleted: true };
}

function deleteMyData_(user) {
  withLock_(() => {
    ['CVs', 'Profiles', 'Usage'].forEach(name => {
      const sh = sheet_(name), col = name === 'CVs' ? 2 : name === 'Usage' ? 2 : 1;
      const n = sh.getLastRow(); if (n < 2) return;
      const v = sh.getRange(2, col, n - 1, 1).getValues();
      for (let i = v.length - 1; i >= 0; i--) if (v[i][0] === user.email) sh.deleteRow(i + 2);
    });
    const us = sheet_('Users'), r = findRow_(us, 1, user.email); if (r) us.deleteRow(r);
  });
  log_(user.email, 'deleted_all_data', '');
  return { deleted: true };
}

/* ---------------- optional AI on the owner's key ---------------- */
function ai_(user, prompt, wantJson) {
  if (!prompt) throw err_('no_prompt');
  const us = sheet_('Users'), row = findRow_(us, 1, user.email);
  const rec = row ? us.getRange(row, 1, 1, SHEETS.Users.length).getValues()[0] : null;
  const admin = admins_().indexOf(user.email) >= 0;
  const allowed = admin || (rec && (rec[5] === true || String(rec[5]).toUpperCase() === 'TRUE'));
  if (!allowed || !prop_('AI_KEY')) throw err_('owner_key_off');
  const cap = capFor_(rec), used = usedToday_(user.email);
  if (used >= cap) throw err_('daily_cap');
  bumpUsage_(user.email);
  const text = callModel_(String(prompt) + (wantJson ? '\n\nReply with the JSON value only: no prose, no code fences.' : ''));
  return { text: text };
}

function callModel_(prompt) {
  const prov = (prop_('AI_PROVIDER') || 'anthropic').toLowerCase(), key = prop_('AI_KEY');
  const model = prop_('AI_MODEL') || ({ anthropic: 'claude-sonnet-5-5', openai: 'gpt-6.2-sol', gemini: 'gemini-flash-latest' })[prov];
  let res, body;
  if (prov === 'anthropic') {
    res = UrlFetchApp.fetch('https://api.anthropic.com/v1/messages', { method: 'post', muteHttpExceptions: true, contentType: 'application/json',
      headers: { 'x-api-key': key, 'anthropic-version': '2023-06-01' },
      payload: JSON.stringify({ model: model, max_tokens: 16000, messages: [{ role: 'user', content: prompt }] }) });
    body = JSON.parse(res.getContentText() || '{}');
    check_(res, body);
    return (body.content || []).filter(c => c.type === 'text').map(c => c.text).join('');
  }
  if (prov === 'gemini') {
    res = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) + ':generateContent', { method: 'post', muteHttpExceptions: true, contentType: 'application/json',
      headers: { 'x-goog-api-key': key },
      payload: JSON.stringify({ contents: [{ role: 'user', parts: [{ text: prompt }] }], generationConfig: { maxOutputTokens: 16000 } }) });
    body = JSON.parse(res.getContentText() || '{}');
    check_(res, body);
    return ((((body.candidates || [])[0] || {}).content || {}).parts || []).map(p => p.text || '').join('');
  }
  res = UrlFetchApp.fetch('https://api.openai.com/v1/chat/completions', { method: 'post', muteHttpExceptions: true, contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + key },
    payload: JSON.stringify({ model: model, messages: [{ role: 'user', content: prompt }] }) });
  body = JSON.parse(res.getContentText() || '{}');
  check_(res, body);
  return (((body.choices || [])[0] || {}).message || {}).content || '';
}
function check_(res, body) {
  const c = res.getResponseCode(); if (c === 200) return;
  const msg = (body.error && (body.error.message || body.error)) || '';
  throw err_(c === 401 || c === 403 ? 'owner_key_rejected' : c === 429 ? 'rate_limited' : 'upstream_error', String(msg).slice(0, 200));
}
function capFor_(rec) { const n = rec && Number(rec[6]); return n > 0 ? n : Number(prop_('DAILY_CAP') || 40); }
function today_() { return Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyy-MM-dd'); }
function usedToday_(email) {
  const sh = sheet_('Usage'), n = sh.getLastRow(); if (n < 2) return 0;
  const d = today_(), v = sh.getRange(2, 1, n - 1, 3).getValues();
  for (const r of v) if (fmtDate_(r[0]) === d && r[1] === email) return Number(r[2]) || 0;
  return 0;
}
function bumpUsage_(email) {
  withLock_(() => {
    const sh = sheet_('Usage'), n = sh.getLastRow(), d = today_();
    if (n >= 2) { const v = sh.getRange(2, 1, n - 1, 3).getValues();
      for (let i = 0; i < v.length; i++) if (fmtDate_(v[i][0]) === d && v[i][1] === email) { sh.getRange(i + 2, 3).setValue((Number(v[i][2]) || 0) + 1); return; } }
    append_(sh, [d, email, 1]);
  });
}
function fmtDate_(v) { return v instanceof Date ? Utilities.formatDate(v, Session.getScriptTimeZone(), 'yyyy-MM-dd') : String(v); }

/* ---------------- helpers ---------------- */
function setup() {
  const ss = SpreadsheetApp.getActive();
  Object.keys(SHEETS).forEach(name => {
    let sh = ss.getSheetByName(name);
    if (!sh) sh = ss.insertSheet(name);
    if (sh.getLastRow() === 0) { sh.appendRow(SHEETS[name]); sh.setFrozenRows(1); sh.getRange(1, 1, 1, SHEETS[name].length).setFontWeight('bold'); }
  });
  const def = ss.getSheetByName('Sheet1'); if (def && def.getLastRow() === 0 && ss.getSheets().length > 1) ss.deleteSheet(def);
  return 'Sheets ready. Now set GOOGLE_CLIENT_ID (and optionally AI_PROVIDER, AI_MODEL, AI_KEY, DAILY_CAP, ADMIN_EMAILS) in Project Settings → Script Properties, then Deploy → New deployment → Web app.';
}
/* append after the last row with something in column A (formatting or validation further down doesn't count) */
function append_(sh, values) {
  const n = sh.getLastRow(); let last = 1;
  if (n > 1) { const a = sh.getRange(2, 1, n - 1, 1).getValues(); for (let i = a.length - 1; i >= 0; i--) if (a[i][0] !== '' && a[i][0] !== null) { last = i + 2; break; } }
  const row = last + 1;
  if (sh.getMaxRows() < row) sh.insertRowsAfter(sh.getMaxRows(), row - sh.getMaxRows());
  sh.getRange(row, 1, 1, values.length).setValues([values]);
  return row;
}
/* one-off tidy-up: removes checkbox validation and moves rows written far down back under the header */
function repair() {
  Object.keys(SHEETS).forEach(name => {
    const sh = sheet_(name), n = sh.getLastRow(), w = Math.max(sh.getLastColumn(), 1);
    if (n < 2) return;
    const v = sh.getRange(2, 1, n - 1, w).getValues().filter(r => r[0] !== '' && r[0] !== null);
    sh.getRange(2, 1, n - 1, w).clearDataValidations().clearContent();
    if (v.length) sh.getRange(2, 1, v.length, w).setValues(v);
  });
  return 'Repaired';
}
function sheet_(name) { const sh = SpreadsheetApp.getActive().getSheetByName(name); if (!sh) throw err_('run_setup_first'); return sh; }
function findRow_(sh, col, value) {
  const n = sh.getLastRow(); if (n < 2) return 0;
  const f = sh.getRange(2, col, n - 1, 1).createTextFinder(String(value)).matchEntireCell(true).findNext();
  return f ? f.getRow() : 0;
}
function ownRow_(sh, user, id) { const row = findRow_(sh, 1, id); if (!row) return 0; if (sh.getRange(row, 2).getValue() !== user.email) throw err_('forbidden'); return row; }
function readData_(sh, row, col) {
  const w = sh.getLastColumn(); if (w < col) return '';
  return sh.getRange(row, col, 1, w - col + 1).getValues()[0].map(String).join('');
}
function writeData_(sh, row, col, s) {
  const parts = []; for (let i = 0; i < s.length; i += CHUNK) parts.push("'" + s.slice(i, i + CHUNK));
  const w = Math.max(sh.getLastColumn() - col + 1, parts.length);
  while (parts.length < w) parts.push('');
  if (sh.getMaxColumns() < col + w - 1) sh.insertColumnsAfter(sh.getMaxColumns(), col + w - 1 - sh.getMaxColumns());
  sh.getRange(row, col, 1, w).setValues([parts]);
}
function bumpCvCount_(email, d) { const us = sheet_('Users'), r = findRow_(us, 1, email); if (r) { const c = us.getRange(r, 9); c.setValue(Math.max(0, (Number(c.getValue()) || 0) + d)); } }
function admins_() { return String(prop_('ADMIN_EMAILS') || '').toLowerCase().split(/[\s,]+/).filter(String); }
function prop_(k) { return PropertiesService.getScriptProperties().getProperty(k); }
function sha_(s) { return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, s).map(b => ((b + 256) % 256).toString(16).padStart(2, '0')).join(''); }
function withLock_(fn) { const l = LockService.getScriptLock(); l.waitLock(20000); try { return fn(); } finally { l.releaseLock(); } }
function log_(email, action, detail) { try { append_(sheet_('Log'), [new Date(), email, action, detail]); } catch (e) {} }
function err_(code, message) { const e = new Error(message || code); e.code = code; return e; }
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
