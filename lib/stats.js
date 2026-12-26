// Site statistics shared by every app, in place of Google Analytics.
//
// Pages load /assets/stats.js, which sends small beacons to /api/stats/collect. The server adds
// what Cloudflare knows about the request (country, city, network), names the device and the
// channel, and stores it in D1 (docs/stats-schema.sql). No cookies. IP addresses and user agents
// are never stored.
//
// Visitors: normally a visitor is a hash of site + IP + user agent with a random salt that changes
// every day and is then deleted, so nobody can be followed from one day to the next or between
// apps. On amer.news, readers who press "Allow" send a random id kept in their browser instead;
// that is what makes new and returning readers countable.

const DAILY_ROWS = 25000;        // the account shares 100,000 free D1 writes a day with the newsletter and other apps
const HOURLY_VIEWS = 200;        // per visitor
const VISIT_GAP = 30 * 60000;
const DAY = 864e5;
const KEEP = 425 * DAY;          // 14 months
const TYPES = new Set(['open', 'share', 'save', 'unsave', 'search', 'filter', 'tab', 'layout', 'more', 'refresh',
  'newsletter', 'signup', 'signup_error', 'contact', 'consent', 'outbound', 'download', 'error']);
const BOT = /bot\b|bot\/|crawl|spider|slurp|preview|headless|lighthouse|pagespeed|facebookexternalhit|python|curl|wget|axios|node-fetch|go-http|phantom|puppeteer|playwright|monitor|uptime/i;

export const SITES = {
  amernews: 'AmerNews', site: 'amerhabib.com', prayer: 'Prayer times', chalan: 'Chalan invoices', family: 'Family tree',
};
export function siteFor(origin, path) {
  switch (origin) {
    case 'https://amer.news': case 'https://www.amer.news': return 'amernews';
    case 'https://invoice.amerhabib.com': return 'chalan';
    case 'https://family.amerhabib.com': return 'family';
    case 'https://amerhabib.com': case 'https://www.amerhabib.com':
      return /^\/(apps\/[^/]+\/)?admin(\/|$)/.test(path) ? null : path.startsWith('/apps/prayer') ? 'prayer' : 'site';
    default: return null;
  }
}
export const isBot = ua => !ua || BOT.test(ua);

// Apps where an address can hold a private code (/t/<tree id>, invite links): mask those parts.
export function cleanPath(site, path) {
  const p = (text(path, 200) || '/').split(/[?#]/)[0].replace(/\/index\.html$/, '/');
  if (site === 'amernews' || site === 'site') return p;
  return p.split('/').map(s => /^[a-z]{1,20}$/.test(s) || !s ? s : ':id').join('/');
}

export async function store(D, site, b, from, now = Date.now()) {
  const events = (Array.isArray(b.ev) ? b.ev : []).slice(0, 25).filter(e => e && TYPES.has(e.t));
  const { n } = await D.prepare('INSERT INTO budget (day, n) VALUES (?1, ?2) ON CONFLICT(day) DO UPDATE SET n = n + ?2 RETURNING n')
    .bind(day(now), 1 + events.length).first();
  if (n > DAILY_ROWS) return;
  if (n === 1 + events.length) await tidy(D, now); // first beacon of the day

  const known = site === 'amernews' && /^[a-z0-9]{16,32}$/.test(b.id || '') ? 1 : 0;
  const vid = known ? 'k' + await sha('visitor:' + b.id) : 'a' + await sha([await saltFor(D, now), site, from.ip, from.ua].join('|'));
  const jobs = [];

  if (b.view && typeof b.view === 'object') {
    const v = b.view, cf = from.cf;
    const last = await D.prepare('SELECT sid, seen, (SELECT COUNT(*) FROM views WHERE vid = ?1 AND ts > ?3) AS recent FROM views WHERE vid = ?1 AND ts > ?2 ORDER BY ts DESC LIMIT 1')
      .bind(vid, now - DAY, now - 36e5).first();
    if (last && last.recent >= HOURLY_VIEWS) return;
    const same = last && now - last.seen < VISIT_GAP;
    const ref = refHost(v.ref, site);
    const u = { s: text(v.us, 60).toLowerCase(), m: text(v.um, 60).toLowerCase(), c: text(v.uc, 80) };
    const d = agent(from.ua, Number(v.w) || 0);
    jobs.push(D.prepare(`INSERT INTO views (pv, site, ts, seen, vid, sid, known, is_new, entry, path, channel, ref, utm_source, utm_medium, utm_campaign,
        country, region, city, network, device, browser, os, screen, lang, theme)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(pv) DO NOTHING`).bind(
      b.pv, site, now, now, vid, same ? last.sid : b.pv, known, known ? (b.nw ? 1 : 0) : null, same ? 0 : 1,
      cleanPath(site, b.p), channel(ref, u), ref, u.s || null, u.m || null, u.c || null,
      cf.country || null, text(cf.region, 80) || null, text(cf.city, 80) || null, text(cf.asOrganization, 80) || null,
      d.device, d.browser, d.os, /^\d{2,5}x\d{2,5}$/.test(v.s || '') ? v.s : null, text(v.l, 12) || null,
      v.th === 'dark' ? 'dark' : v.th === 'light' ? 'light' : null));
  }

  if (b.up && typeof b.up === 'object') {
    const p = b.up;
    jobs.push(D.prepare(`UPDATE views SET seen = MAX(seen, ?), engaged = MAX(engaged, ?), scroll = MAX(scroll, ?),
        ttfb = COALESCE(?, ttfb), lcp = COALESCE(?, lcp), inp = COALESCE(?, inp), cls = COALESCE(?, cls) WHERE pv = ? AND site = ? AND ts > ?`)
      .bind(now, num(p.e, 0, DAY) ?? 0, num(p.d, 0, 100) ?? 0, num(p.tt, 0, 12e4), num(p.lcp, 0, 12e4), num(p.inp, 0, 6e4),
        num(p.cls, 0, 100, 4), b.pv, site, now - 2 * DAY));
  }
  // Agreed part-way through a page: move this page to the visitor's own id.
  if (known && b.join) jobs.push(D.prepare('UPDATE views SET vid = ?, known = 1, is_new = ? WHERE pv = ? AND known = 0').bind(vid, b.nw ? 1 : 0, b.pv));

  for (const e of events) {
    const at = now - (num(e.a, 0, 36e5) ?? 0); // the page says how long ago it happened
    // What someone typed can be personal: search words are kept only for readers who agreed.
    const item = e.t === 'search' && !known ? null : text(e.i, 160) || null;
    jobs.push(D.prepare('INSERT INTO events (site, ts, pv, vid, type, item, title, source, value) VALUES (?,?,?,?,?,?,?,?,?)')
      .bind(site, at, b.pv, vid, e.t, item, text(e.n, 300) || null, text(e.s, 60) || null, num(e.v, -1e9, 1e9, 2)));
  }
  if (jobs.length) await D.batch(jobs);
}

function tidy(D, now) {
  return D.batch([
    D.prepare('DELETE FROM salts WHERE day < ?').bind(day(now - DAY)),
    D.prepare('DELETE FROM budget WHERE day < ?').bind(day(now - 30 * DAY)),
    D.prepare('DELETE FROM views WHERE ts < ?').bind(now - KEEP),
    D.prepare('DELETE FROM events WHERE ts < ?').bind(now - KEEP),
    D.prepare('DELETE FROM clicks WHERE ts < ?').bind(now - KEEP),
  ]);
}

let salt = { day: '', value: '' };
async function saltFor(D, now) {
  const d = day(now);
  if (salt.day !== d) {
    await D.prepare('INSERT INTO salts (day, salt) VALUES (?, ?) ON CONFLICT(day) DO NOTHING').bind(d, hex(crypto.getRandomValues(new Uint8Array(24)))).run();
    salt = { day: d, value: (await D.prepare('SELECT salt FROM salts WHERE day = ?').bind(d).first()).salt };
  }
  return salt.value;
}

const day = ms => new Date(ms).toISOString().slice(0, 10);
const hex = bytes => [...bytes].map(b => b.toString(16).padStart(2, '0')).join('');
const text = (v, max) => typeof v === 'string' ? v.replace(/[\u0000-\u001f]+/g, ' ').trim().slice(0, max) : '';
function num(v, min, max, dp = 0) {
  if (typeof v !== 'number' || !Number.isFinite(v)) return null;
  const k = 10 ** dp;
  return Math.round(Math.min(max, Math.max(min, v)) * k) / k;
}
const sha = async s => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))).slice(0, 12));

const OWN = { amernews: 'amer.news', site: 'amerhabib.com', prayer: 'amerhabib.com', chalan: 'invoice.amerhabib.com', family: 'family.amerhabib.com' };
function refHost(value, site) {
  if (typeof value !== 'string' || !value) return null;
  try {
    const u = new URL(value);
    const h = u.hostname.replace(/^(www|m|l|lm|out|amp)\./, '').toLowerCase();
    return !h || h === OWN[site] ? null : h.slice(0, 100);
  } catch (_) { return null; }
}
const SEARCH = /(^|\.)(google|bing|duckduckgo|yahoo|ecosia|yandex|baidu|startpage|qwant|kagi)\.|^search\.brave\.com$|googlequicksearchbox/;
const SOCIAL = /(^|\.)(facebook|instagram|twitter|linkedin|reddit|pinterest|tiktok|youtube|threads|tumblr|quora)\.(com|net)$|^(x\.com|t\.co|lnkd\.in|bsky\.app|fb\.me)$|mastodon/;
const CHAT = /whatsapp|^wa\.me$|telegram|^t\.me$|messenger|discord|slack|viber/;
const AI = /chatgpt\.com|openai\.com|perplexity\.ai|claude\.ai|gemini\.google|copilot\.microsoft|deepseek|grok\.com|meta\.ai/;
const MAIL = /^mail\.|\.mail\.|android\.gm$|outlook\.|proton\.me$/;
export function channel(ref, u) {
  const r = ref || '';
  if (/^(e-?mail|newsletter)$/.test(u.m) || /newsletter/.test(u.s)) return 'Email';
  if (/^(cpc|ppc|paid|ads?|display)$/.test(u.m)) return 'Ads';
  if (AI.test(r)) return 'AI assistants';
  if (MAIL.test(r)) return 'Email';
  if (CHAT.test(r) || CHAT.test(u.s)) return 'Messaging';
  if (SEARCH.test(r)) return 'Search';
  if (SOCIAL.test(r) || /^social/.test(u.m)) return 'Social';
  if (u.s) return 'Campaign';
  return ref ? 'Other sites' : 'Direct';
}

export function agent(ua, width) {
  const ipad = /iPad/.test(ua) || (/Macintosh/.test(ua) && /Mobile\//.test(ua));
  const device = ipad || (/Android/.test(ua) && !/Mobile/.test(ua)) || /Tablet/.test(ua) ? 'Tablet'
    : /Mobi|iPhone|iPod/.test(ua) || (width && width < 600) ? 'Phone' : 'Computer';
  const os = ipad || /iPhone|iPod/.test(ua) ? 'iOS' : /Android/.test(ua) ? 'Android' : /Windows/.test(ua) ? 'Windows'
    : /CrOS/.test(ua) ? 'ChromeOS' : /Mac OS X|Macintosh/.test(ua) ? 'macOS' : /Linux/.test(ua) ? 'Linux' : 'Other';
  const browser = /FBAN|FBAV|FB_IAB/.test(ua) ? 'Facebook app' : /Instagram/.test(ua) ? 'Instagram app' : /Edg/.test(ua) ? 'Edge'
    : /OPR|Opera/.test(ua) ? 'Opera' : /SamsungBrowser/.test(ua) ? 'Samsung Internet' : /UCBrowser/.test(ua) ? 'UC Browser'
    : /Firefox|FxiOS/.test(ua) ? 'Firefox' : /Chrome|CriOS|Chromium/.test(ua) ? 'Chrome' : /Safari/.test(ua) ? 'Safari' : 'Other';
  return { device, os, browser };
}
