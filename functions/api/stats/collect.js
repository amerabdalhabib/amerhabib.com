// POST /api/stats/collect: page views and events from every app (see lib/stats.js).
// The page sends text/plain with sendBeacon, so there is no CORS preflight and nothing to read back.
import { siteFor, isBot, store } from '../../../lib/stats.js';

const reply = status => new Response(null, { status, headers: { 'cache-control': 'no-store' } });

export async function onRequestPost({ request, env, waitUntil }) {
  if (!env.STATS_DB) return reply(204);
  const origin = request.headers.get('origin') || '';
  if (!siteFor(origin, '/')) return reply(403);
  const ua = request.headers.get('user-agent') || '';
  if (isBot(ua) || request.cf?.verifiedBotCategory) return reply(204);
  const text = await request.text();
  if (text.length > 12000) return reply(413);
  let body;
  try { body = JSON.parse(text); } catch (_) { return reply(400); }
  if (!body || typeof body !== 'object' || !/^[a-z0-9]{16,32}$/.test(body.pv || '')) return reply(400);
  const site = siteFor(origin, String(body.p || '/'));
  if (!site) return reply(204);
  const from = { ua, ip: request.headers.get('cf-connecting-ip') || '', cf: request.cf || {} };
  // Answer straight away: the reader never waits for the database.
  waitUntil(store(env.STATS_DB, site, body, from).catch(e => console.error('stats: ' + (e && e.message))));
  return reply(204);
}

export const onRequest = () => new Response('Method not allowed', { status: 405, headers: { allow: 'POST' } });
