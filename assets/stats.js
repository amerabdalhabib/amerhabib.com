/* Site statistics for amerhabib.com and its apps, and amer.news. See lib/stats.js for what is kept.
 * <script src="https://amerhabib.com/assets/stats.js" defer></script>
 * Optional: siteStats.track(type, item, { title, source, value }), siteStats.allow(id, isNew), siteStats.forget().
 * Before this file has loaded, calls can be queued: (window.statsQueue ||= []).push(['track', 'signup']).
 * To leave a device out of the numbers, open any of the sites with ?stats=off (and ?stats=on to undo it). */
(function () {
  var OFF = 'site_stats_off', ENDPOINT = 'https://amerhabib.com/api/stats/collect';
  var HOSTS = /^((www\.)?amer\.news|((www|invoice|family)\.)?amerhabib\.com)$/;
  var params = new URLSearchParams(location.search), off = false;
  try {
    if (params.get('stats') === 'off') localStorage.setItem(OFF, '1');
    if (params.get('stats') === 'on') localStorage.removeItem(OFF);
    off = !!localStorage.getItem(OFF);
  } catch (e) {}
  var none = function () {};
  if (window.siteStats) return;
  if (off || navigator.webdriver || !HOSTS.test(location.hostname)) {
    window.siteStats = { track: none, allow: none, forget: none };
    return;
  }

  var id = '', isNew = false, page = null, tickAt = performance.now(), activeAt = tickAt, timer = 0, beats = 0, errors = 0;
  function randomId() {
    return Array.from(crypto.getRandomValues(new Uint8Array(12)), function (b) { return b.toString(16).padStart(2, '0'); }).join('');
  }
  function start(first) {
    page = { pv: randomId(), path: location.pathname, engaged: 0, depth: 0, lcp: null, cls: null, inp: null, ttfb: null, queue: [], sent: '' };
    if (first) {
      var nav = performance.getEntriesByType('navigation')[0];
      if (nav && nav.responseStart > 0) page.ttfb = nav.responseStart;
    }
    send({ view: {
      ref: first ? document.referrer : '',
      us: params.get('utm_source') || '', um: params.get('utm_medium') || '', uc: params.get('utm_campaign') || '',
      w: innerWidth, s: screen.width + 'x' + screen.height, l: navigator.language || '',
      th: document.documentElement.getAttribute('data-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
    } });
  }
  function send(more) {
    clearTimeout(timer);
    var p = page, now = performance.now(), up = { e: Math.round(p.engaged), d: p.depth };
    if (p.ttfb !== null) up.tt = Math.round(p.ttfb);
    if (p.lcp !== null) up.lcp = Math.round(p.lcp);
    if (p.inp !== null) up.inp = Math.round(p.inp);
    if (p.cls !== null) up.cls = Math.round(p.cls * 1e4) / 1e4;
    var state = JSON.stringify(up);
    if (!more && !p.queue.length && state === p.sent) return;
    p.sent = state;
    var body = Object.assign({ pv: p.pv, p: p.path, up: up }, more);
    if (id) { body.id = id; if (isNew) body.nw = 1; }
    body.ev = p.queue.splice(0, 25).map(function (e) { return { t: e.t, i: e.i, n: e.n, s: e.s, v: e.v, a: Math.round(now - e.at) }; });
    var data = JSON.stringify(body);
    // Both survive leaving the page. text/plain keeps it a simple request.
    if (!(navigator.sendBeacon && navigator.sendBeacon(ENDPOINT, data))) {
      fetch(ENDPOINT, { method: 'POST', mode: 'no-cors', body: data, keepalive: true }).catch(none);
    }
  }
  var api = window.siteStats = {
    track: function (type, item, more) {
      more = more || {};
      page.queue.push({ t: type, i: item || '', n: more.title, s: more.source, v: more.value, at: performance.now() });
      clearTimeout(timer);
      if (page.queue.length >= 20) send(); else timer = setTimeout(send, 1500);
    },
    // Only after the reader agreed: count this browser with its own id.
    allow: function (visitor, fresh) {
      if (id || !visitor) return;
      id = visitor; isNew = !!fresh;
      if (page) send({ join: 1 });
    },
    forget: function () { id = ''; isNew = false; }
  };

  function observe(type, fn, options) {
    try { new PerformanceObserver(function (l) { l.getEntries().forEach(fn); }).observe(Object.assign({ type: type, buffered: true }, options)); } catch (e) {}
  }
  // Consent given before this file loaded has to be known before the first view is sent.
  var early = window.statsQueue || [];
  window.statsQueue = { push: function (c) { api[c[0]].apply(api, c.slice(1)); } };
  early.filter(function (c) { return c[0] === 'allow'; }).forEach(window.statsQueue.push);
  start(true);
  early.filter(function (c) { return c[0] !== 'allow'; }).forEach(window.statsQueue.push);

  var firstPage = page, burst = 0, from = 0, last = 0;
  observe('largest-contentful-paint', function (e) { firstPage.lcp = e.startTime; });
  // Layout shift: the worst burst (gaps under 1 second, at most 5 seconds long).
  observe('layout-shift', function (e) {
    if (e.hadRecentInput) return;
    if (burst && e.startTime - last < 1000 && e.startTime - from < 5000) burst += e.value;
    else { burst = e.value; from = e.startTime; }
    last = e.startTime;
    firstPage.cls = Math.max(firstPage.cls || 0, burst);
  });
  observe('event', function (e) { if (e.interactionId) page.inp = Math.max(page.inp || 0, e.duration); }, { durationThreshold: 40 });

  // Time counts only while the page is visible and something happened in the last 30 seconds.
  ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart'].forEach(function (n) {
    addEventListener(n, function () { activeAt = performance.now(); }, { passive: true });
  });
  setInterval(function () {
    var now = performance.now(), step = Math.min(now - tickAt, 2000), h = document.documentElement.scrollHeight;
    tickAt = now;
    if (page.path !== location.pathname) { send(); start(false); } // single-page apps
    if (document.hidden || now - activeAt > 30000) return;
    page.engaged += step;
    if (h) page.depth = Math.max(page.depth, Math.min(100, Math.round((scrollY + innerHeight) / h * 100)));
    if (++beats % 60 === 0) send();
  }, 1000);
  document.addEventListener('visibilitychange', function () { if (document.hidden) send(); });
  addEventListener('pagehide', function () { send(); });
  addEventListener('error', function (e) {
    if (e.message && e.filename && errors++ < 3) api.track('error', e.filename.split('/').pop().split('?')[0] + ':' + (e.lineno || 0));
  });

  // Links that leave amerhabib.com, and downloads. The apps and amer.news track their own.
  if (/^(www\.)?amerhabib\.com$/.test(location.hostname) && location.pathname.indexOf('/apps/') !== 0) {
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || !/^https?:$/.test(a.protocol)) return;
      if (a.hostname !== location.hostname) api.track('outbound', a.hostname + a.pathname.replace(/\/$/, ''));
      else if (a.hasAttribute('download') || /\.(pdf|epub|zip|docx?)$/i.test(a.pathname)) api.track('download', a.pathname);
    }, true);
  }
})();
