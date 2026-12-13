// Admin API for the prayer reminders app (amerhabib.com/apps/prayer/admin).
// Protected by Cloudflare Access, the same application as /admin: every call re-checks the Access
// token and that it belongs to ADMIN_EMAIL. Data lives in the D1 database `prayer`, bound here as PRAYER_DB.
// Optional: PRAYER_FROM (defaults to "Prayer Reminders <noreply@amerhabib.com>") for messages sent from the dashboard.
import { json, admin, resend, esc, SITE } from '../../../lib/news.js';

const UNSUB = 'https://n8n.creo.com.bd/webhook/prayer/unsubscribe';
const THEMES = ['light', 'dark', 'auto'];
const STATUSES = ['active', 'pending', 'unsubscribed'];
const clean = (s, n) => String(s == null ? '' : s).trim().slice(0, n);
const validEmail = e => /^[^\s@<>"']+@[^\s@<>"']+\.[^\s@<>"']{2,}$/.test(e) && e.length <= 254;
const validTz = tz => { try { new Intl.DateTimeFormat('en', { timeZone: tz }); return !!tz; } catch (_) { return false; } };
const tok = () => [...crypto.getRandomValues(new Uint8Array(15))].map(b => b.toString(16).padStart(2, '0')).join('');
const q = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';

// Validate the editable fields of a subscriber. `partial` lets an update send only what changed.
function fields(b, partial) {
  const o = {};
  const bad = m => { throw Object.assign(new Error(m), { status: 400 }); };
  if (!partial || 'email' in b) { o.email = clean(b.email, 254).toLowerCase(); if (!validEmail(o.email)) bad('Enter a valid email address.'); }
  if (!partial || 'name' in b) o.name = clean(b.name, 80);
  if (!partial || 'label' in b) o.label = clean(b.label, 120) || 'Your location';
  if (!partial || 'lat' in b || 'lng' in b) {
    const lat = Number(b.lat), lng = Number(b.lng);
    if (!isFinite(lat) || !isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) bad('Latitude/longitude look wrong.');
    o.lat = Math.round(lat * 1e5) / 1e5; o.lng = Math.round(lng * 1e5) / 1e5;
  }
  if (!partial || 'tz' in b) { o.tz = clean(b.tz, 64); if (!validTz(o.tz)) bad('Unknown time zone (use e.g. Asia/Dhaka).'); }
  if (!partial || 'theme' in b) { if (!THEMES.includes(b.theme)) bad('Unknown email style.'); o.theme = b.theme; }
  if (!partial || 'lang' in b) o.lang = b.lang === 'bn' ? 'bn' : 'en';
  if (!partial || 'status' in b) { o.status = b.status || 'active'; if (!STATUSES.includes(o.status)) bad('Unknown status.'); }
  return o;
}

function mail(sub, subject, text) {
  const un = `${UNSUB}?t=${sub.token}`;
  const body = esc(text).replace(/\n/g, '<br>');
  const SANS = "Inter,'Helvetica Neue',Arial,sans-serif";
  const html = `<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><title>${esc(subject)}</title>
<style>:root{color-scheme:light dark;supported-color-schemes:light dark}@media (prefers-color-scheme:dark){.page{background:#0a0c0b!important}.card{background:#171b19!important;border-color:#262b29!important}.ink{color:#ecebe5!important}.muted{color:#9aa19b!important}.accent{color:#5fc3a5!important}.rule{border-color:#262b29!important}.headrule{border-color:#5fc3a5!important}.link{color:#5fc3a5!important}}</style></head>
<body class="page" style="margin:0;padding:0;background:#efeee9;font-family:${SANS};color:#14171a;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="page" style="background:#efeee9;"><tr><td align="center" style="padding:28px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="card" style="max-width:560px;background:#ffffff;border:1px solid #e6e4dc;">
<tr><td style="padding:26px 36px 0;font-family:${SANS};font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#0f5c4d;font-weight:bold;" class="accent">A message for you</td></tr>
<tr><td class="headrule" style="padding:12px 36px 24px;border-bottom:2px solid #0f5c4d;"><h1 class="ink" style="margin:0;font-family:${SANS};font-size:28px;line-height:34px;font-weight:normal;letter-spacing:-0.5px;color:#14171a;">${esc(subject)}</h1></td></tr>
<tr><td class="muted" style="padding:22px 36px 28px;font-family:${SANS};font-size:15px;line-height:24px;color:#4c524d;">${sub.name ? 'Assalamu alaikum, ' + esc(sub.name) + '.<br><br>' : ''}${body}</td></tr>
<tr><td align="center" class="muted rule" style="padding:16px 36px;border-top:1px solid #e6e4dc;font-family:${SANS};font-size:12px;line-height:18px;color:#5f655f;"><a href="${SITE}/apps/prayer/?t=${sub.token}" class="link" style="color:#0f5c4d;text-decoration:none;">Change location or style</a> · <a href="${un}" class="link" style="color:#0f5c4d;text-decoration:none;">Unsubscribe</a><br>
<a href="${SITE}" class="muted" style="display:inline-block;margin-top:10px;color:#5f655f;text-decoration:none;font-size:11px;"><img src="${SITE}/assets/icons/logo.png" width="16" height="16" alt="" style="vertical-align:middle;border:0;border-radius:4px;background:#f4f2ec;margin-right:6px;"><span style="vertical-align:middle;">Created by Amer Habib</span></a></td></tr>
</table></td></tr></table></body></html>`;
  return { from: undefined, to: [sub.email], subject, html, text: `${text}\n\nUnsubscribe: ${un}`, headers: { 'List-Unsubscribe': `<${un}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' } };
}

export async function onRequest({ request, env, params }) {
  const who = await admin(request, env);
  if (!who) return json({ message: 'Not allowed.' }, 403);
  if (!env.PRAYER_DB) return json({ message: 'The PRAYER_DB binding is missing. Add the D1 database "prayer" to this Pages project as PRAYER_DB.' }, 500);
  const D = env.PRAYER_DB;
  const m = request.method;
  const url = new URL(request.url);
  const path = [].concat(params.path || []).join('/');
  if (m !== 'GET' && request.headers.get('origin') !== SITE) return json({ message: 'Bad origin.' }, 403);
  const body = m === 'POST' ? await request.json().catch(() => ({})) : {};

  try {
    if (m === 'GET' && path === 'stats') {
      const days = Math.min(365, Math.max(1, parseInt(url.searchParams.get('days'), 10) || 30));
      const since = `datetime('now', '-${days} days')`;
      const r = await D.batch([
        D.prepare(`SELECT date(ts) AS d, COUNT(*) AS views, COUNT(DISTINCT vid) AS visitors FROM visits WHERE event = 'view' AND ts >= ${since} GROUP BY d ORDER BY d`),
        D.prepare(`SELECT event, COUNT(*) AS n, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} GROUP BY event`),
        D.prepare(`SELECT label, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} AND label IS NOT NULL GROUP BY label ORDER BY u DESC LIMIT 15`),
        D.prepare(`SELECT country, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} AND country IS NOT NULL GROUP BY country ORDER BY u DESC LIMIT 15`),
        D.prepare(`SELECT ref, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} AND ref IS NOT NULL GROUP BY ref ORDER BY u DESC LIMIT 10`),
        D.prepare(`SELECT lang, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} GROUP BY lang`),
        D.prepare(`SELECT device, COUNT(DISTINCT vid) AS u FROM visits WHERE ts >= ${since} GROUP BY device`),
        D.prepare(`SELECT ts, event, label, lang, device, country, ip FROM visits ORDER BY id DESC LIMIT 50`),
        D.prepare(`SELECT kind, COUNT(*) AS n, COALESCE(SUM(ok), 0) AS ok FROM sends WHERE ts >= ${since} GROUP BY kind`),
        D.prepare(`SELECT date(ts) AS d, COUNT(*) AS n, COALESCE(SUM(ok), 0) AS ok FROM sends WHERE ts >= ${since} GROUP BY d ORDER BY d`),
        D.prepare(`SELECT ts, email, kind, error, ref FROM sends WHERE ok = 0 ORDER BY id DESC LIMIT 30`),
        D.prepare(`SELECT ts, email, kind, ok, ref FROM sends ORDER BY id DESC LIMIT 30`),
        D.prepare(`SELECT status, COUNT(*) AS n FROM subscribers GROUP BY status`),
      ]);
      const [daily, events, places, countries, referrers, langs, devices, recent, sendKinds, sendDaily, failures, sends, counts] = r.map(x => x.results);
      return json({ ok: true, who, days, daily, events, places, countries, referrers, langs, devices, recent, sendKinds, sendDaily, failures, sends, counts });
    }

    if (m === 'GET' && path === 'subscribers') {
      const rows = (await D.prepare('SELECT id, email, name, label, lat, lng, tz, theme, lang, status, source, signup_ip, signup_country, created_at, updated_at FROM subscribers ORDER BY id DESC').all()).results;
      return json({ ok: true, subscribers: rows });
    }

    if (m === 'GET' && path === 'export.csv') {
      const status = url.searchParams.get('status');
      const emailsOnly = url.searchParams.get('only') === 'emails';
      const rows = (await D.prepare(`SELECT email, name, label, tz, theme, lang, status, source, signup_ip, signup_country, created_at FROM subscribers ${STATUSES.includes(status) ? 'WHERE status = ?' : ''} ORDER BY id`).bind(...(STATUSES.includes(status) ? [status] : [])).all()).results;
      const cols = emailsOnly ? ['email'] : ['email', 'name', 'label', 'tz', 'theme', 'lang', 'status', 'source', 'signup_ip', 'signup_country', 'created_at'];
      const csv = cols.join(',') + '\n' + rows.map(x => cols.map(c => q(x[c])).join(',')).join('\n');
      return new Response(csv, { headers: { 'content-type': 'text/csv; charset=utf-8', 'content-disposition': `attachment; filename="prayer-${emailsOnly ? 'emails' : 'subscribers'}${STATUSES.includes(status) ? '-' + status : ''}.csv"`, 'cache-control': 'no-store' } });
    }

    if (m === 'POST' && path === 'subscriber/add') {
      const f = fields(body, false);
      if (await D.prepare('SELECT 1 FROM subscribers WHERE email = ?').bind(f.email).first()) return json({ message: 'That email is already on the list.' }, 409);
      await D.prepare(`INSERT INTO subscribers (email, name, lat, lng, tz, label, theme, lang, status, token, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'admin')`)
        .bind(f.email, f.name, f.lat, f.lng, f.tz, f.label, f.theme, f.lang, f.status, tok()).run();
      return json({ ok: true });
    }

    if (m === 'POST' && path === 'subscriber/update') {
      const id = parseInt(body.id, 10);
      if (!id) return json({ message: 'Missing id.' }, 400);
      const f = fields(body, true);
      const keys = Object.keys(f);
      if (!keys.length) return json({ message: 'Nothing to change.' }, 400);
      if (f.email && await D.prepare('SELECT 1 FROM subscribers WHERE email = ? AND id != ?').bind(f.email, id).first()) return json({ message: 'Another subscriber already uses that email.' }, 409);
      await D.prepare(`UPDATE subscribers SET ${keys.map(k => k + ' = ?').join(', ')}, updated_at = datetime('now') WHERE id = ?`).bind(...keys.map(k => f[k]), id).run();
      return json({ ok: true });
    }

    if (m === 'POST' && path === 'subscriber/delete') {
      const ids = [].concat(body.ids || body.id || []).map(n => parseInt(n, 10)).filter(Boolean).slice(0, 200);
      if (!ids.length) return json({ message: 'Nothing selected.' }, 400);
      await D.batch(ids.map(id => D.prepare('DELETE FROM subscribers WHERE id = ?').bind(id)));
      return json({ ok: true, deleted: ids.length });
    }

    if (m === 'POST' && path === 'send') {
      const subject = clean(body.subject, 150), text = clean(body.message, 5000);
      if (!subject || !text) return json({ message: 'Write a subject and a message first.' }, 400);
      const from = env.PRAYER_FROM || 'Prayer Reminders <noreply@amerhabib.com>';
      if (body.test) {
        await resend(env, '/emails', { ...mail({ email: env.ADMIN_EMAIL, name: 'test', token: 'test' }, '[Test] ' + subject, text), from });
        return json({ ok: true, message: 'Test sent to ' + env.ADMIN_EMAIL });
      }
      const ids = [].concat(body.ids || []).map(n => parseInt(n, 10)).filter(Boolean);
      const rows = body.audience === 'ids' && ids.length
        ? (await D.prepare(`SELECT email, name, token FROM subscribers WHERE status = 'active' AND id IN (${ids.map(() => '?').join(',')})`).bind(...ids).all()).results
        : (await D.prepare(`SELECT email, name, token FROM subscribers WHERE status = 'active'`).all()).results;
      if (!rows.length) return json({ message: 'No active subscribers to send to.' }, 400);
      let sent = 0, failed = 0, firstError = '';
      for (let i = 0; i < rows.length; i += 100) {
        const chunk = rows.slice(i, i + 100);
        let ok = 1, err = null;
        try { await resend(env, '/emails/batch', chunk.map(s => ({ ...mail(s, subject, text), from }))); }
        catch (e) { ok = 0; err = String(e.message || e).slice(0, 300); firstError = firstError || err; }
        ok ? sent += chunk.length : failed += chunk.length;
        await D.batch(chunk.map(s => D.prepare(`INSERT INTO sends (email, kind, ok, error, ref) VALUES (?, 'message', ?, ?, ?)`).bind(s.email, ok, err, subject.slice(0, 120))));
      }
      return json({ ok: failed === 0, sent, failed, message: failed ? `${failed} not sent: ${firstError}` : `Sent to ${sent} subscriber${sent === 1 ? '' : 's'}.` }, failed && !sent ? 502 : 200);
    }

    return json({ message: 'Not found.' }, 404);
  } catch (e) {
    return json({ message: e.message || 'Something went wrong.' }, e.status || 500);
  }
}
