/* Light/dark toggle shared by every admin page. First visit follows the device setting; the choice is then saved. Load in <head> (no defer) so there is no flash. */
(function () {
  var K = 'admin-theme', root = document.documentElement, saved = null;
  try { saved = localStorage.getItem(K); } catch (e) {}
  var cur = saved === 'light' || saved === 'dark' ? saved : (window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  root.setAttribute('data-theme', cur);
  function label() { return cur === 'light' ? '\u263E dark mode' : '\u2600 light mode'; }
  function set(t) {
    cur = t; root.setAttribute('data-theme', t);
    try { localStorage.setItem(K, t); } catch (e) {}
    var b = document.querySelectorAll('.themebtn'); for (var i = 0; i < b.length; i++) { b[i].textContent = label(); b[i].setAttribute('aria-pressed', t === 'light'); }
  }
  document.addEventListener('DOMContentLoaded', function () {
    var btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'themebtn'; btn.textContent = label();
    btn.setAttribute('aria-label', 'Switch between light and dark mode');
    btn.onclick = function () { set(cur === 'light' ? 'dark' : 'light'); };
    var bar = document.querySelector('.bar') || document.querySelector('body > header');
    if (bar) { var a = bar.querySelector('a:last-child'); a ? bar.insertBefore(btn, a) : bar.appendChild(btn); }
    else { btn.className += ' float'; document.body.appendChild(btn); }
  });
})();

/* One menu across every admin page on this site. New app: add a line here and a card in /admin/index.html. */
(function () {
  var PAGES = [['Overview', '/admin/'], ['Stats', '/admin/stats/'], ['Broadcast', '/admin/broadcast/'], ['Prayer', '/apps/prayer/admin/'], ['Family tree', '/admin/family-tree/'], ['Chalan', 'https://invoice.amerhabib.com/admin']];
  document.addEventListener('DOMContentLoaded', function () {
    var bar = document.querySelector('.bar');
    if (!bar || document.querySelector('.menu')) return;
    var nav = document.createElement('nav');
    nav.className = 'menu'; nav.setAttribute('aria-label', 'Admin');
    var here = location.pathname.replace(/index\.html$/, '').replace(/\/?$/, '/');
    PAGES.forEach(function (p) {
      var a = document.createElement('a');
      a.href = p[1]; a.textContent = p[0] + (/^http/.test(p[1]) ? ' \u2197' : '');
      if (p[1] === here) a.setAttribute('aria-current', 'page');
      nav.appendChild(a);
    });
    bar.insertAdjacentElement('afterend', nav);
  });
})();
