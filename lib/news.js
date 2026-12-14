// Shared helpers for the Cloudflare Pages Functions in /functions.
// Bindings (set in the Cloudflare dashboard → Pages project → Settings):
//   DB              D1 database
//   (Broadcast sends go through the n8n workflow 'Broadcast Sender', not Resend. RESEND_API_KEY is no longer used by the admin.)
//   FROM_EMAIL      e.g. "Amer Habib <letters@amerhabib.com>"
//   CONTACT_TO      where contact-form messages go, e.g. hello@amerhabib.com
//   ADMIN_EMAIL     the only address allowed into /admin (also gets test sends)
//   ACCESS_TEAM     Cloudflare Access team domain, e.g. amerhabib.cloudflareaccess.com
//   ACCESS_AUD      Access application audience tag for /admin
//   PRAYER_DB       (prayer app, /api/prayer-admin) D1 database `prayer`; the same Access application must also cover
//                   amerhabib.com/apps/prayer/admin* and amerhabib.com/api/prayer-admin/*

export const SITE = 'https://amerhabib.com';

export const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers } });

export const page = (title, body, status = 200) => new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title} · Amer Habib</title><meta name="robots" content="noindex"><style>:root{color-scheme:light dark}body{font:15px/1.6 "JetBrains Mono",ui-monospace,monospace;background:light-dark(#e9e8e3,#0d0e0e);color:light-dark(#141414,#dde3df);display:grid;place-items:center;min-height:100vh;margin:0;padding:20px}main{max-width:440px;background:light-dark(#fbfbf8,#181a1a);border:1px solid light-dark(#d6d4cc,#2c2f2f);border-radius:12px;padding:26px 28px}h1{font-size:18px;margin:0 0 8px}a,button{color:inherit}button{font:inherit;background:light-dark(#141414,#dde3df);color:light-dark(#fbfbf8,#181a1a);border:0;border-radius:8px;padding:8px 16px;cursor:pointer}p{margin:8px 0}.m{opacity:.7;font-size:13px}</style></head><body><main>${body}</main></body></html>`, { status, headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });

export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
export const validEmail = e => typeof e === 'string' && e.length <= 254 && /^[^@\s<>"']+@[^@\s<>"']+\.[^@\s<>"']{2,}$/.test(e);
export const token = () => [...crypto.getRandomValues(new Uint8Array(24))].map(b => b.toString(16).padStart(2, '0')).join('');
export const now = () => new Date().toISOString();

export async function sha(s) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 32);
}

let ready = false;
export async function db(env) {
  if (!env.DB) throw new Error('D1 binding DB is missing');
  if (!ready) {
    await env.DB.batch([
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS subscribers (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, status TEXT NOT NULL DEFAULT 'pending', token TEXT NOT NULL, source TEXT, created_at TEXT, confirmed_at TEXT, unsubscribed_at TEXT, ip TEXT)`),
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS hits (ip TEXT, kind TEXT, at INTEGER)`),
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS sends (issue TEXT, email TEXT COLLATE NOCASE, at TEXT, ok INTEGER, PRIMARY KEY (issue, email))`),
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, at TEXT, name TEXT, email TEXT, subject TEXT, body TEXT, ip TEXT)`),
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS broadcasts (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT (datetime('now')), subject TEXT NOT NULL, html TEXT NOT NULL, sources TEXT NOT NULL, is_test INTEGER NOT NULL DEFAULT 0, test_to TEXT, status TEXT NOT NULL DEFAULT 'queued', total INTEGER DEFAULT 0, sent INTEGER DEFAULT 0, failed INTEGER DEFAULT 0, via_json TEXT, error TEXT, started_at TEXT, finished_at TEXT, created_by TEXT)`),
      env.DB.prepare(`CREATE TABLE IF NOT EXISTS broadcast_log (id INTEGER PRIMARY KEY AUTOINCREMENT, broadcast_id INTEGER, ts TEXT DEFAULT (datetime('now')), email TEXT, source TEXT, provider TEXT, ok INTEGER, error TEXT)`),
    ]);
    ready = true;
  }
  return env.DB;
}

// at most `max` requests of `kind` per IP per hour
export async function limited(env, request, kind, max) {
  const D = await db(env);
  const ip = await sha((request.headers.get('cf-connecting-ip') || '') + kind);
  const hour = Date.now() - 3600e3;
  await D.prepare('DELETE FROM hits WHERE at < ?').bind(hour).run();
  const { n } = await D.prepare('SELECT COUNT(*) AS n FROM hits WHERE ip = ? AND kind = ? AND at >= ?').bind(ip, kind, hour).first();
  if (n >= max) return true;
  await D.prepare('INSERT INTO hits (ip, kind, at) VALUES (?, ?, ?)').bind(ip, kind, Date.now()).run();
  return false;
}

export async function resend(env, path, body) {
  if (env.RESEND_DRY === '1') { console.log('[dry-run] resend', path, JSON.stringify(body).slice(0, 300)); return { id: 'dry-run' }; }
  if (!env.RESEND_API_KEY) throw new Error('RESEND_API_KEY is not set');
  const r = await fetch('https://api.resend.com' + path, {
    method: 'POST',
    headers: { authorization: 'Bearer ' + env.RESEND_API_KEY, 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const err = new Error((data && (data.message || data.name)) || 'Resend error ' + r.status);
    err.status = r.status; err.data = data;
    throw err;
  }
  return data;
}

export const mailShell = (inner, footer = '') => `<!doctype html><html><body style="margin:0;background:#efeee9;padding:24px 12px;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#141414">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#fbfbf8;border:1px solid #dcdad2;border-radius:12px">
<tr><td style="padding:22px 28px 6px;font:600 13px ui-monospace,Menlo,monospace;color:#6b6b64"><a href="${SITE}" style="color:#141414;text-decoration:none">amerhabib.com</a></td></tr>
<tr><td style="padding:6px 28px 26px;font-size:16px;line-height:1.65">${inner}</td></tr>
</table>
<p style="max-width:600px;font-size:12px;line-height:1.5;color:#7a7a72;margin:14px auto 0">${footer}</p>
</td></tr></table></body></html>`;

// Cloudflare Access: verify the signed JWT and that it belongs to ADMIN_EMAIL
let jwks = null, jwksAt = 0;
const b64u = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(s.length / 4) * 4, '=')), c => c.charCodeAt(0));
export async function admin(request, env) {
  const jwt = request.headers.get('cf-access-jwt-assertion');
  if (!jwt || !env.ACCESS_TEAM || !env.ACCESS_AUD || !env.ADMIN_EMAIL) return null;
  try {
    const [h, p, sig] = jwt.split('.');
    const head = JSON.parse(new TextDecoder().decode(b64u(h)));
    const claims = JSON.parse(new TextDecoder().decode(b64u(p)));
    if (!jwks || Date.now() - jwksAt > 3600e3) {
      jwks = (await (await fetch(`https://${env.ACCESS_TEAM}/cdn-cgi/access/certs`)).json()).keys;
      jwksAt = Date.now();
    }
    const jwk = jwks.find(k => k.kid === head.kid);
    if (!jwk) return null;
    const key = await crypto.subtle.importKey('jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
    const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64u(sig), new TextEncoder().encode(h + '.' + p));
    const aud = [].concat(claims.aud || []);
    if (!ok || !aud.includes(env.ACCESS_AUD) || claims.exp * 1000 < Date.now()) return null;
    if (String(claims.email || '').toLowerCase() !== env.ADMIN_EMAIL.toLowerCase()) return null;
    return claims.email;
  } catch (_) { return null; }
}
