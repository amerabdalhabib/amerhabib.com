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
