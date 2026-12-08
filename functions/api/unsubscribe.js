import { db, now, page, esc } from '../../lib/news.js';

const valid = t => /^[0-9a-f]{48}$/.test(t || '');

export async function onRequestGet({ request, env }) {
  const t = new URL(request.url).searchParams.get('t') || '';
  if (!valid(t)) return page('Unsubscribe', '<h1>That link isn’t valid</h1>', 400);
  const row = await (await db(env)).prepare('SELECT email, status FROM subscribers WHERE token = ?').bind(t).first();
  if (!row) return page('Unsubscribe', '<h1>That link isn’t valid</h1>', 404);
  if (row.status === 'unsubscribed') return page('Unsubscribed', `<h1>You’re unsubscribed</h1><p>${esc(row.email)} won’t get any more letters.</p><p><a href="/">amerhabib.com</a></p>`);
  return page('Unsubscribe', `<h1>Unsubscribe?</h1><p>Stop sending letters to <b>${esc(row.email)}</b>.</p><form method="post"><input type="hidden" name="t" value="${t}"><p><button type="submit">Unsubscribe</button></p></form><p class="m">Changed your mind? Just close this page.</p>`);
}

// Works for the page's button and for one-click unsubscribe from mail apps (RFC 8058).
export async function onRequestPost({ request, env }) {
  const url = new URL(request.url);
  let t = url.searchParams.get('t') || '';
  if (!valid(t)) { try { t = String((await request.formData()).get('t') || ''); } catch (_) {} }
  if (!valid(t)) return page('Unsubscribe', '<h1>That link isn’t valid</h1>', 400);
  const D = await db(env);
  const row = await D.prepare('SELECT email FROM subscribers WHERE token = ?').bind(t).first();
  if (!row) return page('Unsubscribe', '<h1>That link isn’t valid</h1>', 404);
  await D.prepare("UPDATE subscribers SET status = 'unsubscribed', unsubscribed_at = ? WHERE token = ?").bind(now(), t).run();
  return page('Unsubscribed', `<h1>You’re unsubscribed</h1><p>${esc(row.email)} won’t get any more letters. Sorry to see you go.</p><p><a href="/">amerhabib.com</a></p>`);
}
