/* amerhabib.com reading site: theme, menu, search, forms, writing filters. No dependencies. */
(function () {
  // Anonymous visit statistics, no cookies (assets/stats.js). Loaded here so every generated page has it.
  var sj = document.createElement('script'); sj.src = '/assets/stats.js'; document.head.appendChild(sj);
  function track(type, item) { (window.statsQueue = window.statsQueue || []).push(['track', type, item]); }

  var root = document.documentElement, KEY = 'ah-theme2'; // same key as the desk, so the choice carries over
  var mq = matchMedia('(prefers-color-scheme: dark)');
  function saved() { try { return localStorage.getItem(KEY); } catch (_) { return null; } }
  function apply(m) {
    root.dataset.theme = m;
    var b = document.getElementById('theme');
    if (b) { b.setAttribute('aria-label', m === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'); b.title = b.getAttribute('aria-label'); }
    var meta = document.querySelector('meta[name=theme-color]'); if (meta) meta.content = m === 'dark' ? '#121211' : '#f6f5f1';
  }
  apply(root.dataset.theme || saved() || (mq.matches ? 'dark' : 'light'));
  mq.addEventListener && mq.addEventListener('change', function (e) { if (!saved()) apply(e.matches ? 'dark' : 'light'); });
  var tb = document.getElementById('theme');
  tb && tb.addEventListener('click', function () {
    var m = root.dataset.theme === 'dark' ? 'light' : 'dark'; apply(m);
    try { localStorage.setItem(KEY, m); } catch (_) {}
  });

  // phone menu
  var mb = document.getElementById('menu'), dr = document.getElementById('drawer');
  mb && mb.addEventListener('click', function () {
    var open = !dr.hasAttribute('data-open');
    open ? dr.setAttribute('data-open', '') : dr.removeAttribute('data-open');
    mb.setAttribute('aria-expanded', open);
  });

  function toast(t) {
    var d = document.createElement('div'); d.className = 'toast'; d.setAttribute('role', 'status'); d.textContent = t;
    document.body.appendChild(d); setTimeout(function () { d.remove(); }, 4200);
  }
  var qs = new URLSearchParams(location.search);
  if (qs.get('subscribed')) { toast('You’re subscribed. Thanks!'); history.replaceState(null, '', location.pathname + location.hash); }
  if (qs.get('unsubscribed')) { toast('You’re unsubscribed.'); history.replaceState(null, '', location.pathname + location.hash); }

  // email link: the address is kept as reversed char codes in the page and only assembled on click
  document.querySelectorAll('[data-em]').forEach(function (a) {
    var e = a.dataset.em.split(',').map(Number).reverse().map(function (n) { return String.fromCharCode(n); }).join('');
    if (!e) return; a.href = 'mailto:' + e; a.textContent = e;
  });

  // search: ⌘K / Ctrl+K or the search button; index is built with the pages
  var dlg = document.getElementById('search'), idx = null;
  function openSearch() {
    if (!dlg) return;
    dlg.showModal(); var inp = dlg.querySelector('input'); inp.value = ''; inp.focus(); render('');
    if (!idx) fetch('/assets/search.json').then(function (r) { return r.json(); }).then(function (j) { idx = j; render(inp.value); }).catch(function () {});
  }
  function render(q) {
    var ul = dlg.querySelector('ul'); ul.textContent = '';
    if (!idx) return;
    q = q.trim().toLowerCase();
    var hits = idx.filter(function (x) { return !q || (x.t + ' ' + x.k + ' ' + x.x).toLowerCase().indexOf(q) > -1; }).slice(0, 30);
    if (!hits.length) { var li = document.createElement('li'); li.className = 'empty'; li.style.padding = '12px'; li.textContent = 'Nothing found.'; ul.appendChild(li); }
    hits.forEach(function (x) {
      var li = document.createElement('li'), a = document.createElement('a'), s = document.createElement('small');
      a.href = x.u; a.textContent = x.t; s.textContent = x.k; a.appendChild(s); li.appendChild(a); ul.appendChild(li);
    });
  }
  document.querySelectorAll('[data-search]').forEach(function (b) { b.addEventListener('click', openSearch); });
  if (dlg) {
    dlg.querySelector('input').addEventListener('input', function (e) { render(e.target.value); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
  }
  addEventListener('keydown', function (e) { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openSearch(); } });

  // forms: subscribe + contact post JSON to the existing Pages Functions
  var t0 = Date.now();
  document.querySelectorAll('form[data-api]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var msg = f.querySelector('.msg'), btn = f.querySelector('[type=submit]'), data = { t: t0 };
      new FormData(f).forEach(function (v, k) { data[k] = v; });
      btn.disabled = true; msg.textContent = 'Sending…'; msg.style.color = '';
      fetch(f.dataset.api, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) })
        .then(function (r) { return r.json().then(function (j) { return [r.ok, j]; }); })
        .then(function (x) {
          if (x[0] && x[1].step === 'code') { return codeStep(f, data.email, x[1].message); }
          msg.textContent = x[1].message || (x[0] ? 'Done.' : 'Something went wrong.'); msg.style.color = x[0] ? 'var(--ok)' : 'var(--accent-text)'; if (x[0]) { track(/contact/.test(f.dataset.api) ? 'contact' : 'signup'); f.reset(); }
        })
        .catch(function () { msg.textContent = 'Couldn’t reach the server. Please try again.'; msg.style.color = 'var(--accent-text)'; })
        .then(function () { btn.disabled = false; });
    });
  });
  // sign-up step 2: the 6-digit code from the email (OTP). Replaces the email form in place.
  function codeStep(f, email, note) {
    var box = document.createElement('form');
    box.className = 'subform codeform'; box.noValidate = true;
    box.innerHTML = '<p class="code-note"></p>'
      + '<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]*" maxlength="6" placeholder="6-digit code" aria-label="6-digit code">'
      + '<button class="btn red" type="submit">Confirm</button>'
      + '<p class="msg" role="status" aria-live="polite"></p>'
      + '<p class="code-links"><button type="button" class="linkish" data-resend disabled>Send a new code (30s)</button> · <button type="button" class="linkish" data-change>Use a different email</button></p>';
    box.querySelector('.code-note').textContent = (note || 'We sent you a code.') + ' Check spam if it isn’t there in a minute.';
    f.hidden = true; f.parentNode.insertBefore(box, f.nextSibling);
    var inp = box.querySelector('input'), msg = box.querySelector('.msg'), rs = box.querySelector('[data-resend]'), wait = 30;
    inp.focus();
    var tick = setInterval(function () { wait--; if (wait <= 0) { clearInterval(tick); rs.disabled = false; rs.textContent = 'Send a new code'; } else rs.textContent = 'Send a new code (' + wait + 's)'; }, 1000);
    inp.addEventListener('input', function () { inp.value = inp.value.replace(/\D/g, '').slice(0, 6); if (inp.value.length === 6) box.requestSubmit(); });
    box.addEventListener('submit', function (e) {
      e.preventDefault(); if (inp.value.length !== 6) { msg.textContent = 'Enter all 6 digits.'; return; }
      msg.textContent = 'Checking…'; msg.style.color = '';
      fetch('/api/verify', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email: email, code: inp.value }) })
        .then(function (r) { return r.json().then(function (j) { return [r.ok, j]; }); })
        .then(function (x) {
          if (x[0]) { track('signup'); box.innerHTML = '<p class="msg" style="color:var(--ok)">✓ ' + (x[1].message || 'You’re subscribed.') + '</p>'; return; }
          msg.textContent = x[1].message || 'That didn’t work.'; msg.style.color = 'var(--accent-text)'; inp.select();
          if (x[1].expired) { rs.disabled = false; rs.textContent = 'Send a new code'; }
        })
        .catch(function () { msg.textContent = 'Couldn’t reach the server. Please try again.'; msg.style.color = 'var(--accent-text)'; });
    });
    rs.addEventListener('click', function () { box.remove(); f.hidden = false; f.requestSubmit(); });
    box.querySelector('[data-change]').addEventListener('click', function () { clearInterval(tick); box.remove(); f.hidden = false; f.querySelector('[type=email]').focus(); });
  }

  // contact topic chips fill the subject
  document.querySelectorAll('[data-topic]').forEach(function (c) {
    c.addEventListener('click', function () {
      document.querySelectorAll('[data-topic]').forEach(function (o) { o.setAttribute('aria-pressed', o === c); });
      var s = document.getElementById('c-subject'); if (s) s.value = c.dataset.topic;
    });
  });

  // writing: tag chips + text filter over the archive
  var arch = document.getElementById('archive');
  if (arch) {
    var tag = 'all', q = '', inp = document.getElementById('wq');
    function run() {
      var shown = 0;
      arch.querySelectorAll('li[data-tags]').forEach(function (li) {
        var ok = (tag === 'all' || li.dataset.tags.split('|').indexOf(tag) > -1) && (!q || li.dataset.q.indexOf(q) > -1);
        li.hidden = !ok; if (ok) shown++;
      });
      arch.querySelectorAll('.yr').forEach(function (y) { y.hidden = !y.querySelector('li:not([hidden])'); });
      document.getElementById('wempty').hidden = shown > 0;
    }
    document.querySelectorAll('[data-tag]').forEach(function (c) {
      c.addEventListener('click', function () {
        tag = c.dataset.tag; document.querySelectorAll('[data-tag]').forEach(function (o) { o.setAttribute('aria-pressed', o === c); }); run();
      });
    });
    inp && inp.addEventListener('input', function () { q = inp.value.trim().toLowerCase(); run(); });
    var h = decodeURIComponent(location.hash.slice(1));
    var pre = h && document.querySelector('[data-tag="' + h.replace(/"/g, '') + '"]'); if (pre) pre.click();
  }

  // article: reading progress + share
  var bar = document.querySelector('.progress'), art = document.querySelector('.prose');
  if (bar && art) {
    var upd = function () { var r = art.getBoundingClientRect(), h = r.height - innerHeight; bar.style.width = Math.max(0, Math.min(1, -r.top / (h > 0 ? h : 1))) * 100 + '%'; };
    addEventListener('scroll', upd, { passive: true }); upd();
  }
  document.querySelectorAll('[data-share]').forEach(function (b) {
    b.addEventListener('click', function () {
      var d = { title: document.title, url: location.href.split('#')[0] };
      if (navigator.share) navigator.share(d).catch(function () {});
      else navigator.clipboard.writeText(d.url).then(function () { toast('Link copied'); });
    });
  });
})();

// YouTube episodes: the player loads only when someone presses play; timestamps seek it
(function () {
  function load(box, t, play) {
    var f = box.querySelector('iframe');
    if (f) { f.contentWindow.postMessage(JSON.stringify({ event: 'command', func: 'seekTo', args: [t || 0, true] }), '*'); return; }
    f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + box.dataset.yt + '?enablejsapi=1&rel=0&playsinline=1' + (play !== false ? '&autoplay=1' : '') + (t ? '&start=' + t : '');
    f.title = 'YouTube video player';
    f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    f.allowFullscreen = true;
    box.innerHTML = '';
    box.appendChild(f);
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.yt button');
    if (b) { load(b.closest('.yt')); return; }
    var a = e.target.closest('a.ts');
    var box = document.querySelector('.ep-player .yt');
    if (a && box) {
      e.preventDefault();
      load(box, +a.dataset.t);
      box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  });
  var m = location.hash.match(/^#t=(\d+)$/), box = document.querySelector('.ep-player .yt');
  if (m && box) load(box, +m[1], false);
})();
