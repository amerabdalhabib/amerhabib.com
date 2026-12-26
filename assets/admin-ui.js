/* Small chart and list helpers for the admin pages. Everything shown is set as text, never as HTML,
 * because page titles, referrers and search words come from visitors. */
window.UI = (function () {
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, props) {
    var n = document.createElement(tag), kids = [].slice.call(arguments, 2);
    for (var k in props || {}) {
      if (k === 'class') n.className = props[k];
      else if (k in n && k !== 'style' && k !== 'list') n[k] = props[k];
      else if (props[k] !== null && props[k] !== undefined) n.setAttribute(k, props[k]);
    }
    kids.flat().forEach(function (c) { if (c !== null && c !== undefined && c !== false) n.append(c); });
    return n;
  }
  function svg(tag, props) {
    var n = document.createElementNS(NS, tag);
    for (var k in props) n.setAttribute(k, props[k]);
    [].slice.call(arguments, 2).flat().forEach(function (c) { n.append(c); });
    return n;
  }
  var full = new Intl.NumberFormat('en'), short = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 });
  function num(n) { n = Number(n) || 0; return n < 1e4 ? full.format(Math.round(n)) : short.format(n); }
  function time(ms) {
    var s = Math.round((ms || 0) / 1000);
    return s < 60 ? s + 's' : s < 3600 ? Math.floor(s / 60) + 'm ' + String(s % 60).padStart(2, '0') + 's' : Math.floor(s / 3600) + 'h ' + Math.floor(s % 3600 / 60) + 'm';
  }
  function ago(ts) {
    var s = Math.max(0, (Date.now() - ts) / 1000);
    return s < 60 ? 'now' : s < 3600 ? Math.floor(s / 60) + ' min' : s < 86400 ? Math.floor(s / 3600) + ' h' : Math.floor(s / 86400) + ' d';
  }
  // Change against the period before. up = whether more is better.
  function delta(now, before, up) {
    if (!before) return el('span', { class: 'n' }, now ? 'nothing before to compare' : 'no data yet');
    var d = (now - before) / before * 100, good = up === false ? d < 0 : d > 0;
    var s = Math.abs(d) < 0.5 ? 'same as before' : (d > 0 ? '▲ ' : '▼ ') + (Math.abs(d) >= 1000 ? '10x+' : Math.round(Math.abs(d)) + '%');
    return el('span', { class: 'n' }, el('span', { class: Math.abs(d) < 0.5 ? '' : good ? 'up' : 'down' }, s), Math.abs(d) < 0.5 ? '' : ' vs before');
  }
  function spark(values, label) {
    var w = 120, h = 30, max = Math.max.apply(null, values.concat(1)), n = values.length;
    var pt = values.map(function (v, i) { return [(n < 2 ? w : 2 + i / (n - 1) * (w - 6)), h - 3 - v / max * (h - 7)]; });
    var line = 'M' + pt.map(function (p) { return p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join('L');
    return svg('svg', { viewBox: '0 0 ' + w + ' ' + h, preserveAspectRatio: 'none', role: 'img', 'aria-label': label || 'Trend' },
      svg('path', { d: line + 'L' + pt[n - 1][0] + ' ' + h + 'L' + pt[0][0] + ' ' + h + 'Z', fill: 'var(--wash)' }),
      svg('path', { d: line, fill: 'none', stroke: 'var(--chart)', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'vector-effect': 'non-scaling-stroke' }));
  }
  function niceMax(m) {
    if (m <= 4) return 4;
    var p = Math.pow(10, Math.floor(Math.log10(m))), s = [1, 2, 4, 5, 8, 10].filter(function (x) { return x * p >= m; })[0];
    return s * p;
  }
  // One line now, one grey line for the period before. labels[i] names each point.
  function lineChart(box, now, before, labels, unit) {
    box.textContent = '';
    var W = Math.max(280, box.clientWidth || 600), H = 230, L = 40, R = 14, T = 12, B = 26, n = labels.length;
    var max = niceMax(Math.max.apply(null, now.concat(before)));
    var x = function (i) { return L + (n < 2 ? 0 : i / (n - 1) * (W - L - R)); }, y = function (v) { return T + (1 - v / max) * (H - T - B); };
    var path = function (a) { return 'M' + a.map(function (v, i) { return x(i).toFixed(1) + ' ' + y(v).toFixed(1); }).join('L'); };
    var g = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, height: H, 'aria-hidden': 'true' });
    [0, .25, .5, .75, 1].forEach(function (f) {
      g.append(svg('line', { x1: L, x2: W - R, y1: y(max * f), y2: y(max * f), stroke: f ? 'var(--grid)' : 'var(--field)', 'stroke-width': 1 }),
        svg('text', { x: L - 8, y: y(max * f) + 4, 'text-anchor': 'end' }, num(max * f)));
    });
    var every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - L) / 90))));
    for (var i = 0; i < n; i += every) if (i === 0 || W - R - x(i) > 40) g.append(svg('text', { x: x(i), y: H - 6, 'text-anchor': i ? 'middle' : 'start' }, labels[i]));
    var last = now.length - 1;
    g.append(svg('path', { d: path(before), fill: 'none', stroke: 'var(--soft)', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
    if (last >= 0) g.append(
      svg('path', { d: path(now) + 'L' + x(last) + ' ' + y(0) + 'L' + x(0) + ' ' + y(0) + 'Z', fill: 'var(--wash)' }),
      svg('path', { d: path(now), fill: 'none', stroke: 'var(--chart)', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }),
      svg('circle', { cx: x(last), cy: y(now[last]), r: 5, fill: 'var(--chart)', stroke: 'var(--win)', 'stroke-width': 2 }));
    var hair = svg('line', { y1: T, y2: H - B, stroke: 'var(--mute)', 'stroke-width': 1, visibility: 'hidden' });
    g.append(hair);
    var tip = el('div', { class: 'tip', hidden: true }), at = -1;
    function show(i) {
      at = Math.max(0, Math.min(n - 1, i));
      hair.setAttribute('x1', x(at)); hair.setAttribute('x2', x(at)); hair.setAttribute('visibility', 'visible');
      tip.replaceChildren(el('div', {}, el('span', {}, labels[at])),
        el('div', {}, el('i'), el('b', {}, at <= last ? num(now[at]) : '–'), el('span', {}, unit)),
        el('div', {}, el('i', { class: 'p' }), el('b', {}, num(before[at] || 0)), el('span', {}, 'period before')));
      tip.hidden = false;
      var tw = tip.offsetWidth, px = x(at) / W * box.clientWidth;
      tip.style.left = (px + tw + 16 > box.clientWidth ? px - tw - 12 : px + 12) + 'px'; tip.style.top = '14px';
    }
    function hide() { tip.hidden = true; hair.setAttribute('visibility', 'hidden'); }
    box.append(g, tip);
    box.tabIndex = 0; box.setAttribute('role', 'img');
    box.setAttribute('aria-label', unit + ' over time. Use the arrow keys to read each point, or open the table below.');
    box.onpointermove = function (e) { var r = box.getBoundingClientRect(); show(Math.round(((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (n - 1))); };
    box.onpointerleave = hide; box.onblur = hide;
    box.onkeydown = function (e) { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); show(at < 0 ? last : at + (e.key === 'ArrowRight' ? 1 : -1)); } };
  }
  // Ranked bars. rows: [{ name, note, n, extra, title, href }]
  function bars(rows, empty) {
    if (!rows || !rows.length) return el('p', { class: 'none' }, empty || 'Nothing in this period yet.');
    var max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat(1));
    return el('ol', { class: 'rows' }, rows.map(function (r) {
      var name = r.href ? el('a', { href: r.href, target: '_blank', rel: 'noopener noreferrer' }, r.name) : r.name;
      return el('li', { title: r.title || r.name },
        el('span', { class: 'nm' }, name, r.note ? el('small', {}, '  ' + r.note) : null),
        el('span', { class: 'vl' }, num(r.n), r.extra ? el('small', {}, r.extra) : null),
        el('span', { class: 'tr' }, el('i', { style: 'width:' + Math.max(0, r.n / max * 100) + '%' })));
    }));
  }
  function table(head, rows) {
    return el('div', { class: 'scroll' }, el('table', {}, el('tr', {}, head.map(function (h) { return el('th', {}, h); })),
      rows.map(function (r) { return el('tr', {}, r.map(function (c, i) { return el('td', { class: i ? 'n' : '' }, String(c)); })); })));
  }
  function panel(title, note, body) {
    return el('section', { class: 'win' }, el('div', { class: 'panel-h' }, el('h2', {}, title), note ? el('small', {}, note) : null), el('div', { class: 'panel-b' }, body));
  }
  function tile(label, value, sub, trend) {
    return el('div', { class: 'tile' }, el('span', { class: 't' }, label), el('b', {}, value), typeof sub === 'string' ? el('span', { class: 'n' }, sub) : sub, trend || null);
  }
  var regions; try { regions = new Intl.DisplayNames(['en'], { type: 'region' }); } catch (e) {}
  function country(code) {
    if (!/^[A-Z]{2}$/.test(code || '')) return code === 'T1' ? 'Tor network' : 'Unknown';
    var flag = String.fromCodePoint.apply(null, code.split('').map(function (c) { return 127397 + c.charCodeAt(0); }));
    try { return flag + ' ' + (regions ? regions.of(code) : code); } catch (e) { return code; }
  }
  async function api(path) {
    var r = await fetch('/api/admin/' + path), j = await r.json().catch(function () { return {}; });
    if (!r.ok) throw new Error(j.message || 'Error ' + r.status);
    return j;
  }
  var tz = -new Date().getTimezoneOffset();
  return { el: el, num: num, time: time, ago: ago, delta: delta, spark: spark, lineChart: lineChart, bars: bars, table: table, panel: panel, tile: tile, country: country, api: api, tz: tz };
})();
