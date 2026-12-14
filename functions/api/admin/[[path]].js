// Admin API for amerhabib.com/admin. Protected by Cloudflare Access; every call
// re-checks the Access token and that it belongs to ADMIN_EMAIL.
import { json, db, admin, resend, now, SITE, esc } from '../../../lib/news.js';

async function issue(env, request, slug) {
  if (!/^[a-z0-9-]{1,120}$/.test(slug || '')) return null;
  const r = await env.ASSETS.fetch(new URL('/newsletter/' + slug + '.json', request.url));
  return r.ok ? r.json() : null;
}

const personal = (iss, sub) => {
  const u = `${SITE}/api/unsubscribe?t=${sub.token}`;
  return {
    from: iss.from || undefined,
    to: [sub.email],
    subject: iss.subject,
    html: iss.html.replaceAll('{{UNSUBSCRIBE}}', u),
    text: (iss.text || '').replaceAll('{{UNSUBSCRIBE}}', u),
    headers: { 'List-Unsubscribe': `<${u}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
};

export async function onRequest({ request, env, params }) {
  const who = await admin(request, env);
  if (!who) return json({ message: 'Not allowed.' }, 403);
  const D = await db(env);
  const path = [].concat(params.path || []).join('/');
  const m = request.method;

  if (m === 'GET' && path === 'summary') {
    // One small object per app for the /admin hub. To add an app: add its numbers here and a card in /admin/index.html.
    const by = (await D.prepare('SELECT status, COUNT(*) AS n FROM subscribers GROUP BY status').all()).results;
    const n = k => (by.find(x => x.status === k) || {}).n || 0;
    const { n: msgs } = await D.prepare('SELECT COUNT(*) AS n FROM messages').first();
    const out = { who, letters: { active: n('active'), pending: n('pending'), unsubscribed: n('unsubscribed'), messages: msgs } };
    if (env.PRAYER_DB) {
      try {
        const P = env.PRAYER_DB;
        const ps = (await P.prepare('SELECT status, COUNT(*) AS n FROM subscribers GROUP BY status').all()).results;
        const pn = k => (ps.find(x => x.status === k) || {}).n || 0;
        const v = await P.prepare("SELECT COUNT(DISTINCT vid) AS u FROM visits WHERE event = 'view' AND ts >= datetime('now', '-7 days')").first();
        const sd = await P.prepare("SELECT COUNT(*) AS n, COALESCE(SUM(1 - ok), 0) AS failed FROM sends WHERE ts >= datetime('now', '-1 day')").first();
        out.prayer = { active: pn('active'), pending: pn('pending'), visitors7d: v.u || 0, sent24h: sd.n || 0, failed24h: sd.failed || 0 };
      } catch (e) { out.prayer = { error: true }; }
    }
    return json(out);
  }
  if (m === 'GET' && path === 'stats') {
    const by = (await D.prepare('SELECT status, COUNT(*) AS n FROM subscribers GROUP BY status').all()).results;
    const recent = (await D.prepare('SELECT email, status, source, created_at, confirmed_at FROM subscribers ORDER BY id DESC LIMIT 100').all()).results;
    const messages = (await D.prepare('SELECT at, name, email, subject, body FROM messages ORDER BY id DESC LIMIT 30').all()).results;
    return json({ who, by, recent, messages });
  }
  if (m === 'GET' && path === 'issues') {
    const r = await env.ASSETS.fetch(new URL('/newsletter/index.json', request.url));
    const list = r.ok ? await r.json() : [];
    const sent = (await D.prepare('SELECT issue, COUNT(*) AS n FROM sends WHERE ok = 1 GROUP BY issue').all()).results;
    const { n: active } = await D.prepare("SELECT COUNT(*) AS n FROM subscribers WHERE status = 'active'").first();
    return json({ issues: list.map(i => ({ ...i, sent: (sent.find(s => s.issue === i.slug) || {}).n || 0 })), active });
  }
  if (m === 'GET' && path === 'subscribers.csv') {
    const rows = (await D.prepare('SELECT email, status, source, created_at, confirmed_at, unsubscribed_at FROM subscribers ORDER BY id').all()).results;
    const q = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';
    const csv = 'email,status,source,created_at,confirmed_at,unsubscribed_at\n' + rows.map(r => [r.email, r.status, r.source, r.created_at, r.confirmed_at, r.unsubscribed_at].map(q).join(',')).join('\n');
    return new Response(csv, { headers: { 'content-type': 'text/csv; charset=utf-8', 'content-disposition': 'attachment; filename="subscribers.csv"', 'cache-control': 'no-store' } });
  }
  if (m === 'POST' && path === 'remove') {
    const { email } = await request.json().catch(() => ({}));
    await D.prepare("UPDATE subscribers SET status = 'unsubscribed', unsubscribed_at = ? WHERE email = ?").bind(now(), String(email || '')).run();
    return json({ ok: true });
  }
  if (m === 'POST' && path === 'send') {
    const { slug, test } = await request.json().catch(() => ({}));
    const iss = await issue(env, request, slug);
    if (!iss) return json({ message: 'Issue not found. Sync the site first.' }, 404);
    iss.from = env.FROM_EMAIL;
    if (test) {
      await resend(env, '/emails', personal({ ...iss, subject: '[Test] ' + iss.subject }, { email: env.ADMIN_EMAIL, token: 'test' }));
      return json({ ok: true, message: 'Test sent to ' + env.ADMIN_EMAIL });
    }
    // up to 100 per call (Resend batch limit); the admin page keeps calling until done
    const batch = (await D.prepare(`SELECT email, token FROM subscribers WHERE status = 'active' AND email NOT IN (SELECT email FROM sends WHERE issue = ? AND ok = 1) ORDER BY id LIMIT 100`).bind(slug).all()).results;
    if (!batch.length) return json({ ok: true, done: true, sent: 0 });
    try {
      await resend(env, '/emails/batch', batch.map(s => personal(iss, s)));
    } catch (e) {
      const quota = e.status === 429;
      return json({ message: quota ? 'Resend’s sending limit was reached. The rest will go out when you press Send again after it resets.' : 'Sending failed: ' + e.message, quota }, quota ? 429 : 502);
    }
    const at = now();
    await D.batch(batch.map(s => D.prepare('INSERT OR REPLACE INTO sends (issue, email, at, ok) VALUES (?, ?, ?, 1)').bind(slug, s.email, at)));
    return json({ ok: true, done: batch.length < 100, sent: batch.length });
  }
  return json({ message: 'Not found.' }, 404);
}
