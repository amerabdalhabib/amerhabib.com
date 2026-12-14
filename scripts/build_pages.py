#!/usr/bin/env python3
"""Write the crawlable pages that sit beside the desktop.

The desktop (index.html) builds everything in JavaScript, so search engines and
link previews (WhatsApp, LinkedIn, X...) see almost nothing. From the same
content files it writes:

    blog/<slug>/index.html   one readable page per post, with preview tags,
                             and a button that opens the post on the desktop
    blog/index.html          list of all posts
    work/<slug>/index.html   one case-study page per project (Works + Portfolio), work/index.html
    assets/og/<slug>.jpg     preview images (JPEG: not every app shows WebP)
    sitemap.xml, feed.xml (RSS), robots.txt

Run after content changes (notion_sync.py build runs it for you):

    python3 scripts/build_pages.py
"""
import html, json, os, re, shutil
from datetime import datetime, timezone
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://amerhabib.com'
NAME = 'Amer Habib'
OG_DIR = os.path.join(ROOT, 'assets', 'og')
HOME_OG = '/assets/og/home.png'


def load_js(path, var):
    s = open(os.path.join(ROOT, path), encoding='utf-8').read()
    i = s.index(var + '=') + len(var) + 1
    return json.loads(s[i:].strip().rstrip(';'))


def text(h):
    'Plain text from HTML, entities decoded.'
    return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h or ''))).strip()


def clip(s, n=160):
    return s if len(s) <= n else s[:n - 1].rsplit(' ', 1)[0] + '…'


def esc(s):
    return html.escape(s or '', quote=True)


WP_LINK = re.compile(r'''<a\b[^>]*href=["']https?://(?:[a-z0-9-]+\.wordpress\.com|(?:www\.)?amerhabib\.com/(?:20\d\d|wp-content|\?p=|page/))[^"']*["'][^>]*>(.*?)</a>''', re.S | re.I)


def strip_wp(h):
    'Old WordPress links are dead: keep the words, drop the link.'
    h = re.sub(r'https?://oldbangalisoul\.wordpress\.com/page/5/studiomumbai\.com', 'https://studiomumbai.com', h or '')
    return WP_LINK.sub(r'\1', h)


def clean_body(h, slugs):
    'Post HTML for a page under /blog/<slug>/: absolute media paths, old links to local pages.'
    h = re.sub(r'''(src|href)=(["'])(media/)''', r'\1=\2/\3', h or '')

    def link(m):
        path = m.group(2).split('?')[0].split('#')[0]
        slug = (path.strip('/').split('/') or [''])[-1]
        if slug in slugs:
            return m.group(1) + '/blog/' + slug + '/' + m.group(3)
        return m.group(0)
    h = re.sub(r'''(href=["'])https?://(?:www\.)?amerhabib\.com(/[^"']*)(["'])''', link, h)
    h = re.sub(r'''https?://(?:www\.)?amerhabib\.com/wp-content/[^"' )]+''', '', h)
    h = strip_wp(h)
    h = re.sub(r'<img\b(?![^>]*\balt=)', '<img alt=""', h)
    h = re.sub(r'<img\b', '<img loading="lazy"', h)
    return h


def og_image(post):
    'A JPEG copy of the cover, max 1200px wide, for link previews. Returns a site path or None.'
    src = post.get('cover')
    if not src or not os.path.exists(os.path.join(ROOT, src)):
        return None
    dest = os.path.join(OG_DIR, post['slug'] + '.jpg')
    rel = '/assets/og/' + post['slug'] + '.jpg'
    if os.path.exists(dest) and os.path.getmtime(dest) >= os.path.getmtime(os.path.join(ROOT, src)):
        return rel
    try:
        from PIL import Image
    except ImportError:
        return '/' + src if src.lower().endswith(('.jpg', '.jpeg', '.png')) else None
    im = Image.open(os.path.join(ROOT, src))
    im.seek(0)
    im = im.convert('RGB')
    if im.width > 1200:
        im = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
    os.makedirs(OG_DIR, exist_ok=True)
    im.save(dest, 'JPEG', quality=82, optimize=True, progressive=True)
    return rel


CSS = '''
:root{color-scheme:light dark;--bg:light-dark(#e9e8e3,#0d0e0e);--card:light-dark(#fbfbf8,#181a1a);--ink:light-dark(#141414,#dde3df);--dim:light-dark(#6b6b64,#808a86);--line:light-dark(#d6d4cc,#2c3130);--acc:#e8322a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.7 "JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;-webkit-font-smoothing:antialiased}
a{color:var(--acc)}
.bar{position:sticky;top:0;display:flex;align-items:center;gap:12px;padding:8px 16px;background:color-mix(in srgb,var(--card) 92%,transparent);backdrop-filter:blur(14px);border-bottom:1px solid var(--line);font-size:12.5px;z-index:2}
.bar a{color:inherit;text-decoration:none}.bar .home{font-weight:700;display:flex;align-items:center;gap:8px}.bar .home img{width:20px;height:20px;border-radius:5px}
.bar .sp{flex:1}.bar nav{display:flex;gap:14px}.bar nav a{color:var(--dim)}.bar nav a:hover{color:var(--ink)}
.desk{display:inline-block;text-decoration:none;padding:3px 10px;border-radius:6px;background:var(--ink);color:var(--bg)!important}
main{max-width:760px;margin:24px auto 60px;padding:0 16px}
article,.list{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:clamp(18px,5vw,44px)}
h1{font-size:clamp(20px,4vw,26px);line-height:1.3;margin:0 0 8px}
.meta{color:var(--dim);font-size:12.5px;margin-bottom:22px}
.tag{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:0 8px;margin-left:6px;font-size:11.5px}
.cover{width:100%;height:auto;border-radius:10px;display:block;margin:0 0 22px}
.body img{max-width:100%;height:auto;border-radius:8px;display:block;margin:12px 0}
.body figure{margin:16px 0}.body figcaption{font-size:12px;color:var(--dim)}
.body blockquote{margin:14px 0;padding:4px 16px;border-left:3px solid var(--acc);color:var(--dim)}
.body h2,.body h3{font-size:16px;line-height:1.35;margin:24px 0 8px}
.body iframe{max-width:100%;border:0;border-radius:8px}
.body .wp-block-gallery,.body .gallery,.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px}
.body .wp-block-gallery img,.body .gallery img,.gal img{margin:0;aspect-ratio:1;object-fit:cover;width:100%}
.pn{display:flex;justify-content:space-between;gap:16px;margin-top:22px;font-size:12.5px}.pn a{max-width:48%;text-decoration:none}.pn span{display:block;color:var(--dim)}
.list ul{list-style:none;margin:0;padding:0}.list li{border-top:1px solid var(--line)}.list li:first-child{border-top:0}
.list li a{display:flex;gap:14px;align-items:center;padding:12px 0;color:inherit;text-decoration:none}.list li a:hover b{color:var(--acc)}
.list .th{flex:none;width:72px;height:54px;border-radius:6px;object-fit:cover;background:var(--line)}
.wkm{border-collapse:collapse;margin:0 0 22px;font-size:12.5px}.wkm th{text-align:left;color:var(--dim);font-weight:400;padding:2px 18px 2px 0;vertical-align:top;white-space:nowrap}.wkm td{padding:2px 0}
.lede{color:var(--dim);margin:-2px 0 18px}
.cv h2{font-size:12px;margin:26px 0 6px;text-transform:uppercase;letter-spacing:.12em;color:var(--dim);font-weight:500}.cvt{border-collapse:collapse;width:100%}.cvt td{padding:7px 0;vertical-align:top;border-top:1px solid var(--line)}.cvt td.y{text-align:right;white-space:nowrap;padding-left:16px;color:var(--dim)}.cvt small{color:var(--dim);display:block}
@media print{.bar,footer,.desk{display:none!important}body{background:#fff;color:#000}main{margin:0}article{border:0;padding:0}a{color:#000;text-decoration:none}}.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;margin-top:8px}.cards a{color:inherit;text-decoration:none}.cards img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:10px;display:block;margin-bottom:8px;background:var(--line)}.cards b{display:block}.cards small{color:var(--dim)}
.gal figure{margin:0}.gal figcaption{font-size:11.5px;color:var(--dim);margin-top:3px}
.list b{display:block;font-weight:600}.star{font-style:normal;color:var(--acc)}.list small{color:var(--dim)}
footer{text-align:center;color:var(--dim);font-size:12px;margin:-36px 0 40px}
'''


def page(title, desc, path, og, body, kind='website', extra_head=''):
    url = SITE + path
    img = SITE + (og or HOME_OG)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@amer_habib">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="/feed.xml">
<link rel="icon" href="/assets/icons/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&display=swap" rel="stylesheet">
{extra_head}<style>{CSS}</style>
</head>
<body>
<header class="bar"><a class="home" href="/"><img src="/assets/icons/logo.png" alt="">amerhabib.com</a><span class="sp"></span><nav><a href="/work/">work</a><a href="/blog/">blog</a><a href="/cv/">cv</a><a href="/#about">about</a></nav></header>
<main>
{body}
</main>
<footer>© {NAME} · <a href="/feed.xml">RSS</a></footer>
</body>
</html>
'''


def fmt_date(d):
    return datetime.strptime(d[:10], '%Y-%m-%d').strftime('%-d %B %Y')


def main():
    blog = load_js('content/blog.js', 'window.IMPORTED')
    site = load_js('content/site.js', 'window.SITE')
    posts = sorted(blog.get('posts', []), key=lambda p: p.get('date', ''), reverse=True)
    slugs = {p['slug'] for p in posts}

    # clear out pages of posts that no longer exist
    bdir = os.path.join(ROOT, 'blog')
    if os.path.isdir(bdir):
        for name in os.listdir(bdir):
            if os.path.isdir(os.path.join(bdir, name)) and name not in slugs:
                shutil.rmtree(os.path.join(bdir, name))
    if os.path.isdir(OG_DIR):
        for name in os.listdir(OG_DIR):
            if name.endswith('.jpg') and name[:-4] not in slugs and not name.startswith('work-'):
                os.remove(os.path.join(OG_DIR, name))

    items = []
    for i, p in enumerate(posts):
        title = html.unescape(p['title'])
        body = clean_body(p.get('html', ''), slugs)
        desc = clip(text(p.get('excerpt', '')) or text(body) or title)
        og = og_image(p)
        cover = p.get('cover')
        has_cover_in_body = cover and cover in body
        imgs = [u for u in (p.get('images') or []) if u != cover and u not in (p.get('html') or '')]
        gal = ''.join(f'<img loading="lazy" src="/{esc(u)}" alt="{esc(title)}, photo {n + 1}">' for n, u in enumerate(imgs))
        tags = ''.join(f'<span class="tag">{esc(t)}</span>' for t in p.get('tags') or [])
        newer, older = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        pn = '<nav class="pn">' + (
            f'<a href="/blog/{older["slug"]}/"><span>← older</span>{esc(html.unescape(older["title"]))}</a>' if older else '<span></span>') + (
            f'<a href="/blog/{newer["slug"]}/" style="text-align:right"><span>newer →</span>{esc(html.unescape(newer["title"]))}</a>' if newer else '') + '</nav>'
        ld = json.dumps({'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': title,
                         'datePublished': p['date'][:10], 'author': {'@type': 'Person', 'name': NAME, 'url': SITE + '/'},
                         'image': SITE + og if og else None, 'url': f'{SITE}/blog/{p["slug"]}/'}, ensure_ascii=False)
        art = f'''<article>
<h1>{esc(title)}</h1>
<div class="meta"><time datetime="{p['date'][:10]}">{fmt_date(p['date'])}</time>{tags} · <a class="desk" href="/#post-{p['slug']}">open on the desktop ↗</a></div>
{'' if not cover or has_cover_in_body else f'<img class="cover" src="/{esc(cover)}" alt="{esc(title)}">'}
<div class="body">{body}</div>
{f'<div class="gal">{gal}</div>' if gal else ''}
</article>
{pn}'''
        os.makedirs(os.path.join(bdir, p['slug']), exist_ok=True)
        with open(os.path.join(bdir, p['slug'], 'index.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'{title} | {NAME}', desc, f'/blog/{p["slug"]}/', og, art, 'article',
                         f'<meta property="article:published_time" content="{p["date"][:10]}">\n'
                         f'<script type="application/ld+json">{ld}</script>\n'))
        items.append((p, title, desc, og, body))

    # blog index
    lis = ''.join(
        f'<li><a href="/blog/{p["slug"]}/">'
        + (f'<img class="th" loading="lazy" src="/{esc(p["cover"])}" alt="">' if p.get('cover') else '<span class="th"></span>')
        + f'<span><b>{"<i class=star>★</i> " if p.get("featured") else ""}{esc(t)}</b><small>{fmt_date(p["date"])}{" · " + esc(", ".join(p.get("tags") or [])) if p.get("tags") else ""}</small></span></a></li>'
        for p, t, d, o, b in sorted(items, key=lambda x: not x[0].get('featured')))
    with open(os.path.join(bdir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(page(f'Blog | {NAME}', f'Writing on architecture, design, travel and life by {NAME}.', '/blog/', None,
                     f'<div class="list"><h1>Blog</h1><div class="meta">{len(items)} posts · <a class="desk" href="/#dir-blog">open on the desktop ↗</a></div><ul>{lis}</ul></div>'))

    # works (case studies)
    wdir = os.path.join(ROOT, 'work')
    works = site.get('works') or []
    wslugs = {w['slug'] for w in works}
    if os.path.isdir(wdir):
        for name in os.listdir(wdir):
            if os.path.isdir(os.path.join(wdir, name)) and name not in wslugs:
                shutil.rmtree(os.path.join(wdir, name))
    folio = site.get('portfolio') or []
    is_img = lambda u: re.search(r'\.(jpe?g|png|webp|gif)(\?|$)', u or '', re.I)
    for w in works:
        witems = [x for x in folio if x.get('project') == w['name']]
        imgs = [x for x in witems if is_img(x.get('src'))]
        cover = w.get('cover') or next((x['src'] for x in imgs if x.get('type') != 'Moodboard'), imgs[0]['src'] if imgs else None)
        og = og_image({'slug': 'work-' + w['slug'], 'cover': cover}) if cover else None
        rows = ''.join(f'<tr><th>{k}</th><td>{esc(w.get(f))}</td></tr>' for k, f in
                       [('Year', 'year'), ('Kind', 'kind'), ('Role', 'role'), ('Location', 'location'), ('Credits', 'credits')] if w.get(f))
        gal = ''.join(f'<figure><img loading="lazy" src="/{esc(x["src"])}" alt="{esc(x.get("name"))}"><figcaption>{esc(x.get("name"))}</figcaption></figure>'
                      for x in imgs if x['src'] != cover)
        post = w.get('post') if w.get('post') in slugs else ''
        body = f'''<article>
<h1>{esc(w['name'])}</h1>
{f'<p class="lede">{esc(w.get("brief"))}</p>' if w.get('brief') else ''}
{f'<img class="cover" src="/{esc(cover)}" alt="{esc(w["name"])}">' if cover else ''}
{f'<table class="wkm">{rows}</table>' if rows else ''}
<div class="body">{clean_body(w.get('html', ''), slugs)}</div>
{f'<h2 style="font-size:16px;margin:26px 0 10px">Drawings &amp; photos</h2><div class="gal">{gal}</div>' if gal else ''}
<div class="meta" style="margin:22px 0 0">{f'<a href="/blog/{post}/">read the full post</a> · ' if post else ''}<a class="desk" href="/#work-{w['slug']}">open on the desktop ↗</a></div>
</article>'''
        os.makedirs(os.path.join(wdir, w['slug']), exist_ok=True)
        with open(os.path.join(wdir, w['slug'], 'index.html'), 'w', encoding='utf-8') as f:
            f.write(page(f"{w['name']} | {NAME}", clip(w.get('brief') or text(w.get('html')) or w['name']), f"/work/{w['slug']}/", og, body, 'article'))
        w['_cover'] = cover
    if works:
        cards = ''.join(f'<a href="/work/{w["slug"]}/">' + (f'<img loading="lazy" src="/{esc(w["_cover"])}" alt="">' if w.get('_cover') else '<img alt="">')
                        + f'<b>{esc(w["name"])}</b><small>{esc(" · ".join(x for x in [w.get("year"), w.get("kind")] if x))}</small></a>' for w in works)
        with open(os.path.join(wdir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'Work | {NAME}', f'Architecture and design work by {NAME}.', '/work/', None,
                         f'<div class="list"><h1>Work</h1><div class="meta">architecture and design · <a class="desk" href="/#dir-portfolio">open on the desktop ↗</a></div><div class="cards">{cards}</div></div>'))
    elif os.path.exists(os.path.join(wdir, 'index.html')):
        os.remove(os.path.join(wdir, 'index.html'))

    # cv
    cv = site.get('cv')
    if cv:
        def sec(h, rows):
            return f'<h2>{h}</h2><table class="cvt">' + ''.join(rows) + '</table>' if rows else ''
        row = lambda a, b, y: f'<tr><td>{a}{f"<small>{esc(b)}</small>" if b else ""}</td><td class="y">{esc(y)}</td></tr>'
        by = {p['slug']: p for p in posts}
        body = (f'<article class="cv"><h1>Amer Abdal Habib</h1><p class="lede">{esc(cv.get("summary"))}</p>'
                + sec('Experience', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('experience') or []])
                + sec('Education', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('education') or []])
                + sec('Selected work', [row(f'<a href="/work/{w["slug"]}/"><b>{esc(w["name"])}</b></a>', ' · '.join(x for x in [w.get('kind'), w.get('location')] if x), w.get('year') or '') for w in works])
                + sec('Software', [row(f'<a href="{esc(p["url"])}"><b>{esc(p["t"])}</b></a>' if p.get('url') else f'<b>{esc(p["t"])}</b>', p.get('sum') or '', p.get('st') or '') for p in site.get('projects') or []])
                + sec('Writing &amp; talks', [row(f'<a href="/blog/{s}/"><b>{esc(html.unescape(by[s]["title"]))}</b></a>', '', datetime.strptime(by[s]['date'][:10], '%Y-%m-%d').strftime('%b %Y')) for s in cv.get('writing') or [] if s in by])
                + '<div class="meta desk-row" style="margin-top:22px"><a href="/#contact">get in touch</a> · <a class="desk" href="/#cv">open on the desktop ↗</a></div></article>')
        os.makedirs(os.path.join(ROOT, 'cv'), exist_ok=True)
        with open(os.path.join(ROOT, 'cv', 'index.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'CV | {NAME}', clip(cv.get('summary') or f'CV of {NAME}'), '/cv/', None, body))

    # sitemap
    today = (site.get('updated') or datetime.now(timezone.utc).strftime('%Y-%m-%d'))[:10]
    urls = [(SITE + '/', today), (SITE + '/blog/', items[0][0]['date'][:10] if items else today)]
    urls += [(f'{SITE}/blog/{p["slug"]}/', p['date'][:10]) for p, *_ in items]
    if cv:
        urls.append((SITE + '/cv/', today))
    if os.path.exists(os.path.join(ROOT, 'apps', 'prayer', 'index.html')):
        urls.append((SITE + '/apps/prayer/', today))
    if works:
        urls += [(SITE + '/work/', today)] + [(f'{SITE}/work/{w["slug"]}/', today) for w in works]
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write(''.join(f'<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in urls))
        f.write('</urlset>\n')

    # RSS
    def absolute(h):
        return re.sub(r'''(src|href)=(["'])/(?!/)''', r'\1=\2' + SITE + '/', h)
    rss = []
    for p, t, d, o, b in items:
        dt = format_datetime(datetime.strptime(p['date'][:10], '%Y-%m-%d').replace(tzinfo=timezone.utc))
        u = f'{SITE}/blog/{p["slug"]}/'
        rss.append(f'<item><title>{esc(t)}</title><link>{u}</link><guid>{u}</guid><pubDate>{dt}</pubDate>'
                   f'<description>{esc(d)}</description><content:encoded><![CDATA[{absolute(b).replace("]]>", "]]&gt;")}]]></content:encoded></item>')
    with open(os.path.join(ROOT, 'feed.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
                'xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
                f'<title>{NAME}</title><link>{SITE}/</link><description>{esc(site.get("tagline") or "")}</description><language>en</language>'
                f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>' + ''.join(rss) + '</channel></rss>\n')

    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(f'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /api/\nDisallow: /newsletter/\n\nSitemap: {SITE}/sitemap.xml\n')

    print('pages: %d posts, blog index, sitemap (%d urls), feed, robots' % (len(items), len(urls)))


if __name__ == '__main__':
    main()
