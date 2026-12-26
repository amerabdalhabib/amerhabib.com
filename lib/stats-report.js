// Reads the statistics in STATS_DB for the admin (/api/admin/stats, /api/admin/stats/live, the hub).
import { SITES } from './stats.js';

const DAY = 864e5;
const RANGES = [1, 7, 30, 90, 365];
const names = Object.keys(SITES);

// tz = the browser's offset from UTC in minutes (as minutes to add), so days start at the reader's midnight.
function slice(params) {
  const site = names.includes(params.get('site')) ? params.get('site') : 'all';
  const days = RANGES.includes(Number(params.get('days'))) ? Number(params.get('days')) : 7;
  const tz = Math.max(-840, Math.min(840, Math.round(Number(params.get('tz')) || 0))) * 60000;
  const now = Date.now();
  const midnight = Math.floor((now + tz) / DAY) * DAY - tz;
  const from = midnight - (days - 1) * DAY;
  return { site, days, tz, now, from, prevFrom: from - days * DAY, prevTo: now - days * DAY };
}
const list = site => (site === 'all' ? names : [site]).map(n => `'${n}'`).join(',');

export async function report(env, params) {
  const S = env.STATS_DB, r = slice(params);
  const V = `FROM views WHERE site IN (${list(r.site)}) AND ts >= ?1 AND ts < ?2`;
  const E = `FROM events WHERE site IN (${list(r.site)}) AND ts >= ?1 AND ts < ?2`;
  const cur = [r.from, r.now + 1], prev = [r.prevFrom, r.prevTo];
  const step = r.days === 1 ? 36e5 : DAY;
  const q = (sql, b = cur) => S.prepare(sql).bind(...b);
  const totals = `SELECT COUNT(*) AS views, COUNT(DISTINCT vid) AS visitors, COUNT(DISTINCT sid) AS visits, COALESCE(SUM(engaged), 0) AS engaged,
    AVG(scroll) AS scroll, COUNT(DISTINCT CASE WHEN known = 1 THEN vid END) AS known, COUNT(DISTINCT CASE WHEN is_new = 1 THEN vid END) AS fresh ${V}`;
  const engaged = `SELECT COUNT(*) AS n FROM (SELECT sid ${V} GROUP BY sid HAVING COUNT(*) > 1 OR SUM(engaged) >= 10000)`;
  const series = `SELECT CAST((ts - ?1) / ${step} AS INTEGER) AS b, COUNT(DISTINCT vid) AS visitors, COUNT(*) AS views ${V} GROUP BY b ORDER BY b`;
  const types = `SELECT type, COUNT(*) AS n ${E} GROUP BY type`;
  const by = (col, limit = 12, extra = '') => q(`SELECT ${col} AS k${extra}, COUNT(DISTINCT vid) AS n, COUNT(*) AS views ${V} AND ${col.split(' ')[0]} IS NOT NULL GROUP BY k ORDER BY n DESC, views DESC LIMIT ${limit}`);
  const p75 = c => `(SELECT ${c} ${V} AND ${c} IS NOT NULL ORDER BY ${c} LIMIT 1 OFFSET (SELECT CAST(COUNT(*) * 0.75 AS INTEGER) ${V} AND ${c} IS NOT NULL))`;

  const keys = [], jobs = [];
  const add = (k, job) => { keys.push(k); jobs.push(job); };
  add('totals', q(totals)); add('totalsPrev', q(totals, prev));
  add('engaged', q(engaged)); add('engagedPrev', q(engaged, prev));
  add('series', q(series)); add('seriesPrev', q(series, prev));
  add('heat', S.prepare(`SELECT CAST(strftime('%w', (ts + ?3) / 1000, 'unixepoch') AS INTEGER) AS d, CAST(strftime('%H', (ts + ?3) / 1000, 'unixepoch') AS INTEGER) AS h, COUNT(DISTINCT sid) AS n ${V} GROUP BY d, h`).bind(...cur, r.tz));
  add('channels', by('channel')); add('refs', by('ref', 15)); add('campaigns', by("utm_source || COALESCE(' / ' || utm_campaign, '')", 10));
  add('countries', by('country', 15)); add('cities', by("city || ', ' || COALESCE(country, '')", 15));
  add('devices', by('device')); add('browsers', by('browser')); add('systems', by('os')); add('langs', by('lang')); add('networks', by('network', 10));
  add('paths', q(`SELECT ${r.site === 'all' ? "site || ' ' || path" : 'path'} AS k, COUNT(DISTINCT vid) AS n, COUNT(*) AS views, AVG(engaged) AS engaged, SUM(entry) AS entries ${V} GROUP BY k ORDER BY views DESC LIMIT 25`));
  add('scroll', q(`SELECT SUM(scroll >= 25) AS a, SUM(scroll >= 50) AS b, SUM(scroll >= 75) AS c, SUM(scroll >= 95) AS d, COUNT(*) AS n ${V}`));
  add('speed', q(`SELECT ${p75('ttfb')} AS ttfb, ${p75('lcp')} AS lcp, ${p75('inp')} AS inp, ${p75('cls')} AS cls`));
  add('types', q(types)); add('typesPrev', q(types, prev));
  add('stories', q(`SELECT item, MAX(title) AS title, MAX(source) AS source, SUM(type = 'open') AS opens, SUM(type = 'share') AS shares, SUM(type = 'save') AS saves ${E} AND type IN ('open','share','save') AND item IS NOT NULL GROUP BY item ORDER BY opens DESC, shares DESC LIMIT 25`));
  add('sources', q(`SELECT source AS k, COUNT(*) AS n ${E} AND type = 'open' AND source IS NOT NULL GROUP BY k ORDER BY n DESC LIMIT 20`));
  add('items', q(`SELECT type, item AS k, COUNT(*) AS n ${E} AND type IN ('search','filter','outbound','download','error','tab','layout') AND item IS NOT NULL GROUP BY type, k ORDER BY n DESC LIMIT 100`));
  add('shares', q(`SELECT value AS k, COUNT(*) AS n ${E} AND type = 'share' GROUP BY k ORDER BY n DESC`));
  add('bySite', q(`SELECT site AS k, COUNT(DISTINCT vid) AS n, COUNT(*) AS views ${V} GROUP BY site ORDER BY n DESC`));
  const news = r.site === 'amernews';
  if (news) {
    add('clicks', q('SELECT medium AS k, COUNT(*) AS n FROM clicks WHERE ts >= ?1 AND ts < ?2 GROUP BY medium'));
    add('clicksPrev', q('SELECT medium AS k, COUNT(*) AS n FROM clicks WHERE ts >= ?1 AND ts < ?2 GROUP BY medium', prev));
    add('links', q('SELECT code AS item, MAX(title) AS title, MAX(source) AS source, COUNT(*) AS n FROM clicks WHERE ts >= ?1 AND ts < ?2 GROUP BY code ORDER BY n DESC LIMIT 15'));
  }
  const out = {};
  (await S.batch(jobs)).forEach((x, i) => { out[keys[i]] = x.results; });
  for (const k of ['totals', 'totalsPrev', 'engaged', 'engagedPrev', 'scroll', 'speed']) out[k] = out[k][0];
  if (news && env.NEWS_DB) out.newsletter = await newsletter(env.NEWS_DB, r).catch(() => null);
  return { site: r.site, days: r.days, from: r.from, now: r.now, step, buckets: r.days === 1 ? 24 : r.days, sites: SITES, ...out };
}

// The digest is sent and counted by the amernewsletter Worker. Dates there are UTC text; opens are Dhaka days.
async function newsletter(N, r) {
  const at = ms => new Date(ms).toISOString().slice(0, 19).replace('T', ' ');
  const [subs, fresh, sends] = await N.batch([
    N.prepare('SELECT status AS k, COUNT(*) AS n FROM subscribers GROUP BY status'),
    N.prepare('SELECT COUNT(*) AS n FROM subscribers WHERE confirmed_at >= ?').bind(at(r.from)),
    N.prepare("SELECT ok, COUNT(*) AS n FROM sends WHERE kind IN ('daily','weekly') AND at >= ? GROUP BY ok").bind(at(r.from)),
  ]);
  // Apple Mail loads pictures in advance, so those opens don't mean the mail was read.
  const opens = await N.prepare("SELECT SUM(CASE WHEN client <> 'apple-mpp' THEN n ELSE 0 END) AS n, SUM(CASE WHEN client = 'apple-mpp' THEN n ELSE 0 END) AS apple FROM opens WHERE day >= ?")
    .bind(new Date(r.from + 6 * 36e5).toISOString().slice(0, 10)).first().catch(() => null);
  return { subscribers: subs.results, fresh: fresh.results[0].n, sends: sends.results, opens };
}

export async function live(env, params) {
  const S = env.STATS_DB, { site, now } = slice(params), where = `site IN (${list(site)})`;
  const [on, pages, places, minutes, views, events] = await S.batch([
    S.prepare(`SELECT COUNT(DISTINCT vid) AS n FROM views WHERE ${where} AND ts > ?1 AND seen > ?2`).bind(now - DAY / 4, now - 3e5),
    S.prepare(`SELECT site, path, COUNT(DISTINCT vid) AS n FROM views WHERE ${where} AND ts > ?1 AND seen > ?2 GROUP BY site, path ORDER BY n DESC LIMIT 8`).bind(now - DAY / 4, now - 3e5),
    S.prepare(`SELECT country AS k, COUNT(DISTINCT vid) AS n FROM views WHERE ${where} AND ts > ?1 AND seen > ?2 GROUP BY k ORDER BY n DESC LIMIT 8`).bind(now - DAY / 4, now - 3e5),
    S.prepare(`SELECT CAST((ts - ?1) / 60000 AS INTEGER) AS b, COUNT(*) AS n FROM views WHERE ${where} AND ts > ?1 GROUP BY b`).bind(now - 18e5),
    S.prepare(`SELECT ts, site, path, channel, ref, country, city, device, browser FROM views WHERE ${where} AND ts > ?1 ORDER BY ts DESC LIMIT 25`).bind(now - DAY),
    S.prepare(`SELECT ts, site, type, item, title, source FROM events WHERE ${where} AND ts > ?1 ORDER BY ts DESC LIMIT 25`).bind(now - DAY),
  ]);
  const feed = [...views.results.map(v => ({ ...v, type: 'view' })), ...events.results].sort((a, b) => b.ts - a.ts).slice(0, 30);
  return { now, on: on.results[0].n, pages: pages.results, places: places.results, minutes: minutes.results, feed };
}

// For the hub: visitors per app per day over two weeks, plus who is on right now.
export async function overview(env, params) {
  const S = env.STATS_DB, { tz, now } = slice(params);
  const from = Math.floor((now + tz) / DAY) * DAY - tz - 13 * DAY, all = list('all');
  const [days, on] = await S.batch([
    S.prepare(`SELECT site, CAST((ts - ?1) / ${DAY} AS INTEGER) AS b, COUNT(DISTINCT vid) AS n, COUNT(*) AS views FROM views WHERE site IN (${all}) AND ts >= ?1 GROUP BY site, b`).bind(from),
    S.prepare(`SELECT site, COUNT(DISTINCT vid) AS n FROM views WHERE site IN (${all}) AND ts > ?1 AND seen > ?2 GROUP BY site`).bind(now - DAY / 4, now - 3e5),
  ]);
  const sites = {};
  for (const n of names) sites[n] = { name: SITES[n], days: Array(14).fill(0), views: Array(14).fill(0), live: 0 };
  for (const x of days.results) if (x.b >= 0 && x.b < 14) { sites[x.site].days[x.b] = x.n; sites[x.site].views[x.b] = x.views; }
  for (const x of on.results) sites[x.site].live = x.n;
  return { from, sites };
}
