/* amerhabib.com public site: theme, language, menu, search, forms, reading progress. No dependencies. */
(function () {
  'use strict';
  var root = document.documentElement;
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
    set: function (k, v) { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (_) {} }
  };
  var isBn = function () { return root.lang === 'bn'; };
  var L = function (en, bn) { return isBn() ? bn : en; };

  /* toast */
  var toastEl;
  function toast(msg) {
    if (!toastEl) { toastEl = document.createElement('div'); toastEl.className = 'toast'; toastEl.setAttribute('role', 'status'); document.body.appendChild(toastEl); }
    toastEl.textContent = msg; toastEl.classList.add('on');
    clearTimeout(toast.t); toast.t = setTimeout(function () { toastEl.classList.remove('on'); }, 2200);
  }

  /* ---------- theme: same key as the desk, so a choice carries over ---------- */
  var KEY = 'ah-theme2';
  var mq = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  function device() { return mq && mq.matches ? 'dark' : 'light'; }
  function applyTheme() {
    var s = store.get(KEY), m = s === 'light' || s === 'dark' ? s : device();
    root.setAttribute('data-theme', m);
    $$('.theme-btn').forEach(function (b) {
      b.setAttribute('aria-label', m === 'dark' ? L('Switch to light mode', 'লাইট মোডে যান') : L('Switch to dark mode', 'ডার্ক মোডে যান'));
      b.title = b.getAttribute('aria-label');
    });
    $$('.theme-seg button').forEach(function (b) { b.setAttribute('aria-pressed', String((s || 'device') === b.dataset.mode)); });
  }
  if (mq) {
    var onDev = function () { if (!store.get(KEY)) applyTheme(); };
    mq.addEventListener ? mq.addEventListener('change', onDev) : mq.addListener(onDev);
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.theme-btn');
    if (b) { store.set(KEY, root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'); applyTheme(); return; }
    var s = e.target.closest('.theme-seg button');
    if (s) { store.set(KEY, s.dataset.mode === 'device' ? null : s.dataset.mode); applyTheme(); }
  });

  /* ---------- language: English / Bangla, written copy (no machine translation) ---------- */
  function applyLang(lang) {
    root.lang = lang === 'bn' ? 'bn' : 'en';
    $$('[data-bn]').forEach(function (el) {
      if (el.dataset.en == null) el.dataset.en = el.textContent;
      el.textContent = isBn() ? el.dataset.bn : el.dataset.en;
    });
    $$('[data-bn-ph]').forEach(function (el) {
      if (el.dataset.enPh == null) el.dataset.enPh = el.getAttribute('placeholder') || '';
      el.setAttribute('placeholder', isBn() ? el.dataset.bnPh : el.dataset.enPh);
    });
    $$('[data-bn-label]').forEach(function (el) {
      if (el.dataset.enLabel == null) el.dataset.enLabel = el.getAttribute('aria-label') || '';
      el.setAttribute('aria-label', isBn() ? el.dataset.bnLabel : el.dataset.enLabel);
    });
    $$('.lang').forEach(function (b) {
      b.textContent = isBn() ? 'EN' : 'বাংলা';
      b.setAttribute('lang', isBn() ? 'en' : 'bn');
      b.setAttribute('aria-label', isBn() ? 'Switch to English' : 'বাংলায় দেখুন');
    });
    applyTheme();
    if (window.__ahArchive) window.__ahArchive();
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.lang');
    if (!b) return;
    var next = isBn() ? 'en' : 'bn';
    store.set('ah-lang', next === 'bn' ? 'bn' : null);
    applyLang(next);
  });

  /* ---------- phone menu ---------- */
  var drawer = $('#drawer'), menuBtn = $('.menu-btn');
  function setMenu(open) {
    if (!drawer) return;
    drawer.classList.toggle('open', open);
    drawer.setAttribute('aria-hidden', String(!open));
    if ('inert' in drawer) drawer.inert = !open;
    $$('.menu-btn').forEach(function (b) { b.setAttribute('aria-expanded', String(open)); });
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) { var f = $('nav a', drawer); f && f.focus(); } else if (menuBtn) menuBtn.focus();
  }
  if (drawer && 'inert' in drawer) drawer.inert = true;
  document.addEventListener('click', function (e) {
    if (e.target.closest('.menu-btn')) { setMenu(true); return; }
    if (e.target.closest('.menu-close')) { setMenu(false); return; }
    if (drawer && drawer.classList.contains('open') && e.target.closest('#drawer a[href]')) setMenu(false);
  });

  /* ---------- search ---------- */
  var dlg, idx, sel = -1;
  function loadIdx() {
    if (idx) return Promise.resolve(idx);
    return fetch('/assets/site/search.json').then(function (r) { return r.json(); }).then(function (j) { idx = j; return j; }).catch(function () { idx = []; return idx; });
  }
  function norm(s) { return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function render(q) {
    var ul = $('ul', dlg), words = norm(q).split(/\s+/).filter(Boolean);
    var hits = (idx || []).map(function (it) {
      var t = norm(it.t), all = t + ' ' + norm(it.k) + ' ' + norm(it.x);
      if (!words.every(function (w) { return all.indexOf(w) > -1; })) return null;
      var s = words.reduce(function (n, w) { return n + (t.indexOf(w) > -1 ? 3 : 1); }, 0);
      return { it: it, s: s };
    }).filter(Boolean).sort(function (a, b) { return b.s - a.s; }).slice(0, 20);
    if (!words.length) hits = (idx || []).filter(function (it) { return it.p; }).map(function (it) { return { it: it }; });
    sel = -1;
    ul.innerHTML = '';
    if (!hits.length) { ul.innerHTML = '<li class="none">' + L('Nothing found. Try another word.', 'কিছু পাওয়া যায়নি। অন্য শব্দে খুঁজুন।') + '</li>'; return; }
    hits.forEach(function (h) {
      var li = document.createElement('li'), a = document.createElement('a'), b = document.createElement('b'), sm = document.createElement('small');
      a.href = h.it.u; b.textContent = h.it.t; sm.textContent = h.it.k;
      a.appendChild(b); a.appendChild(sm); li.appendChild(a); ul.appendChild(li);
    });
  }
  function openSearch() {
    dlg = dlg || $('#search');
    if (!dlg) return;
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
    var inp = $('input', dlg); inp.value = ''; inp.focus();
    loadIdx().then(function () { render(''); });
  }
  document.addEventListener('click', function (e) {
    if (e.target.closest('.search-btn')) { setMenu(false); openSearch(); return; }
    if (dlg && e.target === dlg) dlg.close();
    if (e.target.closest('.sclose')) dlg.close();
  });
  document.addEventListener('keydown', function (e) {
    var tag = (e.target.tagName || '').toLowerCase();
    if ((e.key === '/' && tag !== 'input' && tag !== 'textarea') || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k')) { e.preventDefault(); openSearch(); return; }
    if (e.key === 'Escape' && drawer && drawer.classList.contains('open')) setMenu(false);
    if (!dlg || !dlg.open) return;
    var links = $$('li a', dlg);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      sel = Math.max(0, Math.min(links.length - 1, sel + (e.key === 'ArrowDown' ? 1 : -1)));
      links.forEach(function (a, i) { a.classList.toggle('on', i === sel); });
      links[sel] && links[sel].scrollIntoView({ block: 'nearest' });
    } else if (e.key === 'Enter' && e.target.matches('#search input')) {
      e.preventDefault();
      var go = links[sel > -1 ? sel : 0]; if (go) location.href = go.href;
    }
  });
  document.addEventListener('input', function (e) { if (e.target.matches('#search input')) render(e.target.value); });

  /* ---------- forms: subscribe + contact (same API as before; honeypot + timing, no slider) ---------- */
  var loaded = Date.now();
  function post(url, data) {
    return fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, j: j }; }); });
  }
  function say(el, msg, kind) { if (!el) return; el.textContent = msg; el.className = 'formmsg' + (kind ? ' ' + kind : ''); }
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (f.matches('.subform')) {
      e.preventDefault();
      var em = f.querySelector('input[type=email]'), btn = f.querySelector('button'), out = f.querySelector('.formmsg');
      if (!em.value || !em.checkValidity()) { say(out, L('Please enter a valid email address.', 'সঠিক ইমেইল ঠিকানা দিন।'), 'err'); em.focus(); return; }
      btn.disabled = true; say(out, L('Sending…', 'পাঠানো হচ্ছে…'));
      post('/api/subscribe', { email: em.value.trim(), source: f.dataset.src || 'site', t: loaded, website: (f.querySelector('.hp input') || {}).value || '' })
        .then(function (r) { say(out, r.j.message || (r.ok ? L('Check your inbox to confirm.', 'নিশ্চিত করতে ইনবক্স দেখুন।') : L('Something went wrong. Please try again.', 'কিছু একটা ভুল হয়েছে, আবার চেষ্টা করুন।')), r.ok ? 'ok' : 'err'); if (r.ok) em.value = ''; })
        .catch(function () { say(out, L('Couldn’t reach the server. Please try again.', 'সার্ভারে পৌঁছানো যায়নি, আবার চেষ্টা করুন।'), 'err'); })
        .then(function () { btn.disabled = false; });
    } else if (f.matches('.cform')) {
      e.preventDefault();
      var fd = new FormData(f), btn2 = f.querySelector('button[type=submit]'), out2 = f.querySelector('.formmsg');
      if (!f.checkValidity()) { f.reportValidity(); return; }
      btn2.disabled = true; say(out2, L('Sending…', 'পাঠানো হচ্ছে…'));
      post('/api/contact', { name: fd.get('name'), email: fd.get('email'), subject: fd.get('topic') || '', message: fd.get('message'), t: loaded, website: fd.get('website') || '' })
        .then(function (r) { say(out2, r.j.message || (r.ok ? L('Sent. I’ll get back to you soon.', 'পাঠানো হয়েছে। শিগগিরই উত্তর দেব।') : L('Something went wrong. Please try again.', 'কিছু একটা ভুল হয়েছে, আবার চেষ্টা করুন।')), r.ok ? 'ok' : 'err'); if (r.ok) { f.reset(); } })
        .catch(function () { say(out2, L('Couldn’t reach the server. Please try again, or email me.', 'সার্ভারে পৌঁছানো যায়নি। আবার চেষ্টা করুন, অথবা ইমেইল করুন।'), 'err'); })
        .then(function () { btn2.disabled = false; });
    }
  });

  /* ---------- share ---------- */
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.share');
    if (!b) return;
    var url = b.dataset.url || location.href.split('#')[0], title = b.dataset.title || document.title;
    if (navigator.share) { navigator.share({ title: title, url: url }).catch(function () {}); return; }
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(function () { toast(L('Link copied', 'লিংক কপি হয়েছে')); }, function () { prompt(L('Copy this link', 'লিংকটি কপি করুন'), url); });
  });

  /* ---------- reading progress ---------- */
  var bar = $('.progress i'), body = $('.prose');
  if (bar && body) {
    var tick = function () {
      var r = body.getBoundingClientRect(), h = r.height - innerHeight * 0.6;
      var p = h > 0 ? Math.min(1, Math.max(0, -r.top / h)) : 1;
      bar.style.width = (p * 100).toFixed(1) + '%';
    };
    addEventListener('scroll', tick, { passive: true }); addEventListener('resize', tick); tick();
  }

  /* ---------- writing index: topic filter + text search ---------- */
  var list = $('#archive');
  if (list) {
    var q = $('#ws'), chips = $$('[data-tag]'), cur = new URLSearchParams(location.search).get('tag') || '';
    var rows = $$('.arow', list), years = $$('.year', list), empty = $('#archive-empty');
    var run = function () {
      var words = norm(q ? q.value : '').split(/\s+/).filter(Boolean), shown = 0;
      rows.forEach(function (a) {
        var ok = (!cur || (a.dataset.tags || '').split('|').indexOf(cur) > -1) && words.every(function (w) { return norm(a.dataset.q).indexOf(w) > -1; });
        a.hidden = !ok; if (ok) shown++;
      });
      years.forEach(function (y) {
        var n = $$('.arow', y).filter(function (a) { return !a.hidden; }).length;
        y.hidden = !n;
        var c = $('.n', y); if (c) c.textContent = isBn() ? toBn(n) + 'টি' : n + (n === 1 ? ' post' : ' posts');
      });
      chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c.dataset.tag === cur)); });
      if (empty) empty.hidden = shown > 0;
      var feat = $('#featured'); if (feat) feat.hidden = !!(cur || words.length);
    };
    chips.forEach(function (c) {
      c.addEventListener('click', function (e) {
        e.preventDefault(); cur = c.dataset.tag;
        var u = new URL(location.href); if (cur) u.searchParams.set('tag', cur); else u.searchParams.delete('tag');
        history.replaceState(null, '', u.pathname + u.search);
        run();
      });
    });
    if (q) q.addEventListener('input', run);
    window.__ahArchive = run;
    run();
  }
  function toBn(n) { return String(n).replace(/\d/g, function (d) { return '০১২৩৪৫৬৭৮৯'[d]; }); }

  /* ---------- start ---------- */
  applyLang(store.get('ah-lang') === 'bn' ? 'bn' : 'en');
})();
