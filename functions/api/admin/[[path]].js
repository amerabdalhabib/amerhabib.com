// Admin API for amerhabib.com/admin. Protected by Cloudflare Access; every call
// re-checks the Access token and that it belongs to ADMIN_EMAIL.
import { json, db, admin, now, esc, mailShell } from '../../../lib/news.js';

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
    try { out.broadcast = await D.prepare("SELECT (SELECT COUNT(*) FROM broadcasts WHERE status IN ('queued','sending')) AS active, (SELECT subject FROM broadcasts WHERE is_test = 0 ORDER BY id DESC LIMIT 1) AS last_subject, (SELECT status FROM broadcasts WHERE is_test = 0 ORDER BY id DESC LIMIT 1) AS last_status").first(); } catch (_) {}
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
  // ---------- Broadcast ----------
  // The dashboard only queues a job in D1. The n8n workflow "Broadcast Sender" picks it up within a minute,
  // sends it (Oracle amerhabib -> Oracle creo -> Brevo) and writes the results back to the same tables.
  // To add an app as an audience: add it to SOURCES here and to the "Build Recipients" node in n8n.
  if (path.startsWith('broadcast')) {
    const SOURCES = [
      { id: 'letters', name: 'Letters (blog and newsletter)', where: 'DB', from: 'amerhabib.com' },
      { id: 'prayer', name: 'Prayer reminders', where: 'PRAYER_DB', from: 'amerhabib.com/apps/prayer' },
    ];
    const count = async (db, q) => { try { return (await db.prepare(q).first()) || {}; } catch (_) { return null; } };

    if (m === 'GET' && path === 'broadcast/audiences') {
      const out = [];
      for (const s of SOURCES) {
        const dbx = env[s.where];
        const r = dbx ? await count(dbx, "SELECT SUM(status = 'active') AS active, SUM(status = 'pending') AS pending, SUM(status = 'unsubscribed') AS unsub, COUNT(*) AS total FROM subscribers") : null;
        out.push({ id: s.id, name: s.name, from: s.from, ready: !!r, active: r ? r.active || 0 : 0, pending: r ? r.pending || 0 : 0, unsub: r ? r.unsub || 0 : 0 });
      }
      return json({ audiences: out });
    }
    if (m === 'GET' && path === 'broadcast/history') {
      const rows = (await D.prepare('SELECT id, created_at, subject, sources, is_test, status, total, sent, failed, via_json, finished_at FROM broadcasts ORDER BY id DESC LIMIT 20').all()).results;
      return json({ rows });
    }
    if (m === 'GET' && path === 'broadcast/log') {
      const id = Number(new URL(request.url).searchParams.get('id'));
      const rows = (await D.prepare('SELECT email, source, provider, ok, error FROM broadcast_log WHERE broadcast_id = ? AND ok = 0 ORDER BY id LIMIT 200').bind(id).all()).results;
      return json({ rows });
    }
    if (m === 'GET' && path === 'broadcast/issues') {
      const r = await env.ASSETS.fetch(new URL('/newsletter/index.json', request.url));
      return json({ issues: r.ok ? await r.json() : [] });
    }
    if (m === 'GET' && path === 'broadcast/issue') {
      const slug = new URL(request.url).searchParams.get('slug') || '';
      if (!/^[a-z0-9-]{1,120}$/.test(slug)) return json({ message: 'Bad issue.' }, 400);
      const r = await env.ASSETS.fetch(new URL('/newsletter/' + slug + '.json', request.url));
      if (!r.ok) return json({ message: 'Issue not found. Sync the site first.' }, 404);
      const j = await r.json();
      return json({ subject: j.subject, html: j.html });
    }
    const render = (body) => {
      const link = t => t.replace(/(https?:\/\/[^\s<]+[^\s<.,;:!?)])/g, '<a href="$1" style="color:#141414">$1</a>');
      const inline = t => link(esc(t)).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      const paras = String(body).replace(/\r/g, '').split(/\n{2,}/).map(p => p.trim()).filter(Boolean);
      return mailShell(paras.map(p => '<p style="margin:0 0 16px">' + p.split('\n').map(inline).join('<br>') + '</p>').join(''), '{{FOOTER}}');
    };
    if (m === 'POST' && path === 'broadcast/preview') {
      const { body, html } = await request.json().catch(() => ({}));
      return json({ html: html || render(body || '') });
    }
    if (m === 'POST' && path === 'broadcast') {
      const b = await request.json().catch(() => ({}));
      const subject = String(b.subject || '').trim();
      const text = String(b.body || '');
      const html = b.html ? String(b.html) : render(text);
      const test = !!b.test;
      const ids = [...new Set([].concat(b.sources || []))].filter(x => SOURCES.some(s => s.id === x));
      if (!subject || subject.length > 200) return json({ message: 'Add a subject (200 characters at most).' }, 400);
      if (!b.html && !text.trim()) return json({ message: 'Write a message first.' }, 400);
      if (html.length > 400000) return json({ message: 'That message is too large.' }, 400);
      if (!test && !ids.length) return json({ message: 'Choose at least one audience.' }, 400);
      const busy = await D.prepare("SELECT id FROM broadcasts WHERE is_test = 0 AND status IN ('queued','sending') LIMIT 1").first();
      if (!test && busy) return json({ message: 'Another broadcast is still sending. Wait for it to finish.' }, 409);
      const r = await D.prepare('INSERT INTO broadcasts (subject, html, sources, is_test, test_to, created_by) VALUES (?, ?, ?, ?, ?, ?)')
        .bind((test ? '[Test] ' : '') + subject, html, JSON.stringify(ids), test ? 1 : 0, test ? env.ADMIN_EMAIL : null, who).run();
      return json({ ok: true, id: r.meta.last_row_id, message: test ? 'Test queued. It should arrive within a minute.' : 'Queued. Sending starts within a minute.' });
    }
    return json({ message: 'Not found.' }, 404);
  }
  return json({ message: 'Not found.' }, 404);
}
