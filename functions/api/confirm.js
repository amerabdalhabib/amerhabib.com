import { db, now, page } from '../../lib/news.js';

export async function onRequestGet({ request, env }) {
  const t = new URL(request.url).searchParams.get('t') || '';
  if (!/^[0-9a-f]{48}$/.test(t)) return page('Link not valid', '<h1>That link isn’t valid</h1><p>Try subscribing again from <a href="/">amerhabib.com</a>.</p>', 400);
  const D = await db(env);
  const row = await D.prepare('SELECT status FROM subscribers WHERE token = ?').bind(t).first();
  if (!row) return page('Link not valid', '<h1>That link isn’t valid</h1><p>Try subscribing again from <a href="/">amerhabib.com</a>.</p>', 404);
  if (row.status !== 'active') await D.prepare("UPDATE subscribers SET status = 'active', confirmed_at = ?, unsubscribed_at = NULL WHERE token = ?").bind(now(), t).run();
  return Response.redirect(new URL('/?subscribed=1', request.url).toString(), 303);
}
