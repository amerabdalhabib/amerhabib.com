#!/usr/bin/env python3
"""Build the public site (Iteration 2 redesign, light + dark) from the content files.

Reads content/site.js and content/blog.js (written by notion_sync.py) and writes:

    index.html                 Home
    writing/index.html         Writing: featured, topics, archive by year
    writing/<slug>/index.html  one article page per post
    work/index.html            case studies, CREO, software
    work/<slug>/index.html     one case-study page per work
    podcast/index.html         the podcast (coming-soon state until episodes exist)
    about/index.html           bio, CV highlights, now, contact form
    cv/index.html              printable CV
    404.html
    amer-habib.vcf             contact card
    assets/site/search.json    what the header search looks through
    assets/og/<slug>.jpg       link-preview images
    sitemap.xml, feed.xml (RSS), robots.txt

Styles and behaviour live in assets/site/site.css and assets/site/site.js.
The old desktop OS is kept whole at /desk/ (desk/index.html, not generated).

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
PORTRAIT = 'media/about/amer-habib.jpg'
FONTS = ('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500'
         '&family=Noto+Sans+Bengali:wght@400;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400'
         '&family=Space+Grotesk:wght@500;700&display=swap')

TAG_BN = {'Architecture': 'স্থাপত্য', 'Design': 'ডিজাইন', 'Thoughts': 'ভাবনা', 'Photo': 'ছবি', 'Travel': 'ভ্রমণ',
          'Quote': 'উক্তি', 'Interview': 'সাক্ষাৎকার', 'Video': 'ভিডিও', 'Writings': 'লেখালেখি', 'All': 'সব'}


# ---------------------------------------------------------------- helpers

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


def bn(s):
    'Attribute that gives an element its Bangla text (swapped in by site.js).'
    return f' data-bn="{esc(s)}"' if s else ''


def bn_num(n):
    return str(n).translate(str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯'))


def write(rel, content):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def unrev(codes):
    return ''.join(chr(c) for c in reversed(codes or []))


WP_LINK = re.compile(r'''<a\b[^>]*href=["']https?://(?:[a-z0-9-]+\.wordpress\.com|(?:www\.)?amerhabib\.com/(?:20\d\d|wp-content|\?p=|page/))[^"']*["'][^>]*>(.*?)</a>''', re.S | re.I)


def strip_wp(h):
    'Old WordPress links are dead: keep the words, drop the link.'
    h = re.sub(r'https?://oldbangalisoul\.wordpress\.com/page/5/studiomumbai\.com', 'https://studiomumbai.com', h or '')
    return WP_LINK.sub(r'\1', h)


def clean_body(h, slugs):
    'Post HTML for a page under /writing/<slug>/: absolute media paths, old links to local pages.'
    h = re.sub(r'''(src|href)=(["'])(media/)''', r'\1=\2/\3', h or '')

    def link(m):
        path = m.group(2).split('?')[0].split('#')[0]
        slug = (path.strip('/').split('/') or [''])[-1]
        if slug in slugs:
            return m.group(1) + '/writing/' + slug + '/' + m.group(3)
        return m.group(0)
    h = re.sub(r'''(href=["'])https?://(?:www\.)?amerhabib\.com(/[^"']*)(["'])''', link, h)
    h = re.sub(r'''(href=["'])/blog/([^/"']+)/?(["'])''', lambda m: m.group(1) + '/writing/' + m.group(2) + '/' + m.group(3), h)
    h = re.sub(r'''https?://(?:www\.)?amerhabib\.com/wp-content/[^"' )]+''', '', h)
    h = strip_wp(h)
    # a very long heading is an imported lede paragraph, not a heading
    h = re.sub(r'<h([23])\b[^>]*>(.*?)</h\1>', lambda m: f'<p class="lede">{m.group(2)}</p>' if len(text(m.group(2))) > 160 else m.group(0), h, flags=re.S)
    h = re.sub(r'<img\b(?![^>]*\balt=)', '<img alt=""', h)
    h = re.sub(r'<img\b', '<img loading="lazy"', h)
    return h


def exists(rel):
    return bool(rel) and os.path.exists(os.path.join(ROOT, rel))


def cover_of(p):
    'Cover image, or the first photo of the post when it has none (fixes blank thumbnails).'
    if exists(p.get('cover')):
        return p['cover']
    for u in p.get('images') or []:
        if exists(u):
            return u
    m = re.search(r'''<img[^>]+src=["'](media/[^"']+)''', p.get('html') or '')
    return m.group(1) if m and exists(m.group(1)) else None


def og_image(slug, src):
    'A JPEG copy of the cover, max 1200px wide, for link previews. Returns a site path or None.'
    if not exists(src):
        return None
    dest = os.path.join(OG_DIR, slug + '.jpg')
    rel = '/assets/og/' + slug + '.jpg'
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


def d(p):
    return datetime.strptime(p['date'][:10], '%Y-%m-%d')


def mon_year(p):
    return d(p).strftime('%b %Y')


def full_date(p):
    return d(p).strftime('%-d %B %Y')


def reading(p):
    'Short reading note: "5 min read", "photo story · 27 photos".'
    words = len(text(p.get('html')).split())
    photos = len(p.get('images') or []) or len(re.findall(r'<img\b', p.get('html') or ''))
    if words < 120 and photos >= 3:
        return f'photo story · {photos} photos'
    s = f'{max(1, round(words / 220))} min read'
    return s + (f' · {photos} photos' if photos >= 5 else '')


def img(src, alt='', cls='cover-img', eager=False):
    return f'<img class="{cls}" src="/{esc(src)}" alt="{esc(alt)}"{"" if eager else " loading=\"lazy\""} decoding="async">'


ICONS = {
    'moon': '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    'sun': '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    'search': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>',
    'menu': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    'close': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
}

NAV = [('writing', '/writing/', 'Writing', 'লেখা'), ('podcast', '/podcast/', 'Podcast', 'পডকাস্ট'),
       ('work', '/work/', 'Work', 'কাজ'), ('about', '/about/', 'About', 'পরিচিতি')]


# ---------------------------------------------------------------- shared chrome

class Chrome:
    def __init__(self, site):
        self.site = site
        self.email = unrev(site.get('em')) or 'hello@amerhabib.com'
        self.wa = unrev(site.get('wa'))
        st = site.get('status') or {}
        self.status_text = st.get('text') or ''
        self.status_ok = (st.get('state') or 'available') == 'available'

    def status(self, cls='status'):
        if not self.status_text:
            return ''
        b = 'নতুন প্রজেক্টের জন্য প্রস্তুত' if self.status_text == 'Available for new projects' else ''
        return f'<span class="{cls}"{bn("● " + b) if b else ""}>● {esc(self.status_text)}</span>'

    def header(self, active, sub_href):
        nav = ''.join(f'<a href="{u}"{bn(b)}{" aria-current=page" if k == active else ""}>{e}</a>' for k, u, e, b in NAV)
        dnav = f'<a href="/"{bn("হোম")}{" aria-current=page" if active == "home" else ""}>Home</a>' + nav
        return f'''<a class="skip" href="#main"{bn("মূল লেখায় যান")}>Skip to content</a>
<header class="hdr"><div class="wrap">
<a class="brand" href="/"><span class="mark" aria-hidden="true">AH</span><b>Amer Habib</b></a>
<nav class="nav" aria-label="Main">{nav}</nav>
<div class="hbtns">
<button class="lang" type="button">বাংলা</button>
<button class="ibtn theme-btn" type="button" aria-label="Switch theme">{ICONS['moon']}{ICONS['sun']}</button>
<button class="ibtn search-btn" type="button" aria-label="Search"{' data-bn-label="খুঁজুন"'}>{ICONS['search']}</button>
<a class="sub-btn" href="{sub_href}"{bn("সাবস্ক্রাইব")}>Subscribe</a>
<button class="ibtn menu-btn" type="button" aria-label="Menu" data-bn-label="মেনু" aria-expanded="false" aria-controls="drawer">{ICONS['menu']}</button>
</div>
</div></header>
<div class="drawer" id="drawer" role="dialog" aria-modal="true" aria-label="Menu" aria-hidden="true">
<div class="top"><a class="brand" href="/" style="flex:1"><span class="mark" aria-hidden="true">AH</span><b>Amer Habib</b></a><button class="ibtn menu-close" type="button" aria-label="Close menu" data-bn-label="মেনু বন্ধ করুন">{ICONS['close']}</button></div>
<nav aria-label="Menu">{dnav}</nav>
<div class="row"><button class="lang" type="button">বাংলা</button><button class="ibtn theme-btn" type="button" aria-label="Switch theme">{ICONS['moon']}{ICONS['sun']}</button><button class="ibtn search-btn" type="button" aria-label="Search" data-bn-label="খুঁজুন">{ICONS['search']}</button></div>
<div class="row"><a class="btn btn-outline" href="/desk/">~$ open the desk</a></div>
</div>'''

    def footer(self):
        socials = [(n, u) for n, _, u, _ in (self.site.get('links') or []) if u]
        soc = ''.join(f'<a href="{esc(u)}" rel="me noopener" target="_blank">{esc(n.replace(" (Twitter)", ""))}</a>' for n, u in socials)
        year = datetime.now(timezone.utc).year
        return f'''<footer class="ftr"><div class="wrap">
<div class="cols">
<div><span class="name">Amer Habib</span><span class="blurb"{bn("ঢাকার স্থপতি, ডিজাইনার ও উদ্যোক্তা। CREO-র প্রতিষ্ঠাতা।")}>Architect, designer and entrepreneur in Dhaka. Founder of CREO.</span>{self.status('st')}</div>
<div><b{bn("পড়ুন ও শুনুন")}>Read and listen</b><a href="/writing/"{bn("লেখা")}>Writing</a><a href="/podcast/"{bn("পডকাস্ট")}>Podcast</a><a href="/feed.xml"{bn("RSS (লেখা)")}>RSS (writing)</a><a href="/#subscribe"{bn("ইমেইলে পান")}>Get it by email</a></div>
<div><b{bn("পরিচিতি")}>About</b><a href="/about/"{bn("পরিচিতি ও যোগাযোগ")}>About and contact</a><a href="/work/"{bn("কাজ")}>Work</a><a href="/cv/">CV</a><a href="https://creo.com.bd/" target="_blank" rel="noopener">CREO ↗</a></div>
<div><b{bn("অন্যত্র")}>Elsewhere</b>{soc}<a href="mailto:{esc(self.email)}">{esc(self.email)}</a></div>
</div>
<div class="bottom"><span>© {year} Amer Habib</span>
<span class="theme-seg" role="group" aria-label="Theme"><button type="button" data-mode="light"{bn("লাইট")}>Light</button><button type="button" data-mode="dark"{bn("ডার্ক")}>Dark</button><button type="button" data-mode="device"{bn("ডিভাইস")}>Device</button></span>
<a class="desk-link" href="/desk/">~$ open the desk →</a></div>
</div></footer>
<dialog class="sdlg" id="search" aria-label="Search the site"><div class="box">
<div class="in">{ICONS['search']}<label for="sq" class="vh">Search</label><input id="sq" type="search" placeholder="Search writing, work and pages" data-bn-ph="লেখা, কাজ আর পাতা খুঁজুন" autocomplete="off"><kbd class="sclose" role="button" tabindex="0" aria-label="Close">esc</kbd></div>
<ul></ul></div></dialog>'''

    def page(self, title, desc, path, body, active='', og=None, kind='website', head='', sub_href='/#subscribe'):
        url = SITE + path
        image = SITE + (og or HOME_OG)
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<script>(function(){{var d=document.documentElement,s,l;try{{s=localStorage.getItem('ah-theme2');l=localStorage.getItem('ah-lang')}}catch(e){{}}d.setAttribute('data-theme',s==='light'||s==='dark'?s:(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));if(l==='bn')d.lang='bn'}})()</script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f6f5f1" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#121211" media="(prefers-color-scheme: dark)">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@amer_habib">
<link rel="alternate" type="application/rss+xml" title="{NAME}: writing" href="/feed.xml">
<link rel="icon" href="/assets/icons/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/icons/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="/assets/site/site.css?v={VERSION}">
{head}<script src="/assets/site/site.js?v={VERSION}" defer></script>
</head>
<body>
{self.header(active, sub_href)}
<main id="main">
{body}
</main>
{self.footer()}
</body>
</html>
'''


def subscribe_form(src, idp, big=True):
    'One subscribe unit; posts to /api/subscribe with a honeypot and fill-time check.'
    return f'''<form class="subform" data-src="{src}" novalidate>
<label for="{idp}" class="vh"{bn("ইমেইল ঠিকানা")}>Email address</label>
<input id="{idp}" type="email" name="email" placeholder="you@email.com" autocomplete="email" required>
<span class="hp" aria-hidden="true"><input name="website" tabindex="-1" autocomplete="off"></span>
<button type="submit"{bn("সাবস্ক্রাইব")}>Subscribe</button>
<p class="formmsg" role="status"></p>
</form>'''


def subbox(src, title='Get new essays and episodes', title_bn='নতুন লেখা আর পর্ব ইমেইলে পান'):
    return f'''<section id="subscribe" class="wrap" style="padding-bottom:80px">
<div class="subbox">
<div class="t"><b{bn(title_bn)}>{title}</b><span{bn("নতুন কিছু এলে মাঝে মাঝে একটা চিঠি। কোনো স্প্যাম নয়, যেকোনো সময় বাদ দিতে পারবেন।")}>An occasional letter when something new is up. No spam, unsubscribe any time.</span><span style="font-size:13px">Or follow along with <a href="/feed.xml">RSS</a>.</span></div>
{subscribe_form(src, 'em-' + src)}
</div></section>'''


def showart(small=False):
    return '<div class="showart" aria-hidden="true"><span>AMER HABIB</span><b>the<br>podcast</b><span>SOON</span></div>'


def tag_chip(t, n=None, href=None, on=False):
    label = t + (f' {n}' if n is not None else '')
    b = TAG_BN.get(t)
    lb = (b + (f' {bn_num(n)}' if n is not None else '')) if b else ''
    attrs = f' data-tag="{esc("" if t == "All" else t)}" aria-pressed="{"true" if on else "false"}"'
    return f'<a class="chip" href="{href or "/writing/?tag=" + esc(t)}"{attrs}{bn(lb)}>{esc(label)}</a>'


# ---------------------------------------------------------------- build

VERSION = '1'


def main():
    global VERSION
    blog = load_js('content/blog.js', 'window.IMPORTED')
    site = load_js('content/site.js', 'window.SITE')
    VERSION = (site.get('updated') or '1').replace('-', '') + '-' + str(int(os.path.getmtime(os.path.join(ROOT, 'assets/site/site.css'))) % 100000)
    C = Chrome(site)
    posts = sorted(blog.get('posts', []), key=lambda p: p.get('date', ''), reverse=True)
    slugs = {p['slug'] for p in posts}
    by = {p['slug']: p for p in posts}
    for p in posts:
        p['_t'] = html.unescape(p['title'])
        p['_cover'] = cover_of(p)
        p['_read'] = reading(p)
        p['_ex'] = clip(text(p.get('excerpt', '')) or text(p.get('html')) or p['_t'], 150)
    works = site.get('works') or []
    folio = site.get('portfolio') or []
    projects = [p for p in (site.get('projects') or []) if p.get('st') in ('live', 'building')]
    is_img = lambda u: re.search(r'\.(jpe?g|png|webp|gif)(\?|$)', u or '', re.I)
    for w in works:
        imgs = [x for x in folio if x.get('project') == w['name'] and is_img(x.get('src'))]
        w['_imgs'] = imgs
        w['_cover'] = w.get('cover') if exists(w.get('cover')) else next((x['src'] for x in imgs if x.get('type') != 'Moodboard'), imgs[0]['src'] if imgs else None)

    # tidy outputs of posts/works that no longer exist, and the old /blog/ pages (now 301s to /writing/)
    for sub, keep in (('writing', slugs), ('work', {w['slug'] for w in works})):
        dd = os.path.join(ROOT, sub)
        if os.path.isdir(dd):
            for name in os.listdir(dd):
                if os.path.isdir(os.path.join(dd, name)) and name not in keep:
                    shutil.rmtree(os.path.join(dd, name))
    if os.path.isdir(os.path.join(ROOT, 'blog')):
        shutil.rmtree(os.path.join(ROOT, 'blog'))
    if os.path.isdir(OG_DIR):
        for name in os.listdir(OG_DIR):
            if name.endswith('.jpg') and name[:-4] not in slugs and not name.startswith('work-'):
                os.remove(os.path.join(OG_DIR, name))

    tags = {}
    for p in posts:
        for t in p.get('tags') or []:
            tags[t] = tags.get(t, 0) + 1
    tag_order = sorted(tags, key=lambda t: (-tags[t], t))
    featured = [p for p in posts if p.get('featured')]
    years = f'{d(posts[-1]).year} to {d(posts[0]).year}' if posts else ''

    def kicker(p, feat=False):
        ts = [t.upper() for t in (p.get('tags') or [])[:2]]
        return ('★ FEATURED · ' if feat else '') + ' · '.join(ts)

    def post_card(p, feat_label=True, ratio='4 / 3'):
        return (f'<a class="card" href="/writing/{p["slug"]}/"><div class="img" style="aspect-ratio:{ratio}">'
                + (img(p['_cover'], '') if p['_cover'] else '') + '</div>'
                f'<div class="bd"><span class="kick">{esc(kicker(p, feat_label and p.get("featured")))}</span>'
                f'<b style="font:700 22px/1.25 var(--display)">{esc(p["_t"])}</b>'
                f'<span class="meta">{mon_year(p)} · {esc(p["_read"])}</span></div></a>')

    def mini(p):
        tg = (p.get('tags') or ['Writing'])[0].upper()
        return (f'<a class="mini" href="/writing/{p["slug"]}/"><span class="meta">{esc(tg)} · {mon_year(p).upper()}</span>'
                f'<b>{esc(p["_t"])}</b></a>')

    def work_card(w):
        sub = ' · '.join(x for x in [w.get('role') if w.get('kind') == 'Academic' else w.get('location'), w.get('year'), 'case study'] if x)
        return (f'<a class="wcard" href="/work/{w["slug"]}/"><div class="img">' + (img(w['_cover'], w['name']) if w.get('_cover') else '')
                + f'</div><div class="bd"><b>{esc(w["name"])}</b><div class="s">{esc(sub)}</div></div></a>')

    creo_card = ('<a class="creo" href="https://creo.com.bd/" target="_blank" rel="noopener"><b>CREO</b>'
                 '<span' + bn('২০১৪ সালে ঢাকায় প্রতিষ্ঠিত: ডিজাইন, ফার্নিচার, প্রপার্টি, ডিজিটাল, সোর্সিং ও ক্যাপিটাল।') + '>Founded in Dhaka in 2014: design, furniture, properties, digital, sourcing and capital.</span><i>creo.com.bd ↗</i></a>')

    def sw_card(p):
        live = p.get('st') == 'live'
        st = f'<span class="status{"" if live else " building"}">{"● live" if live else "◐ building"}{" · " + esc(p.get("sub")) if live and p.get("sub") and "amerhabib.com/apps" not in p.get("sub") else ""}</span>'
        inner = f'<b>{esc(p["t"])}</b><span>{esc(p.get("sum"))}</span>{st}'
        return f'<a class="sw" href="{esc(p["url"])}">{inner}</a>' if p.get('url') else f'<div class="sw">{inner}</div>'

    pod_band = f'''<section aria-label="Podcast" class="wrap" style="padding-bottom:64px">
<div class="raised">
<div class="art">{showart()}</div>
<div style="flex:999 1 420px;display:flex;flex-direction:column;gap:10px">
<span class="kick"{bn("পডকাস্ট · শিগগিরই আসছে")}>PODCAST · COMING SOON</span>
<b class="t"{bn("পডকাস্ট আসছে")}>The podcast is on its way</b>
<span class="d"{bn("যাঁরা কিছু তৈরি করেন, তাঁদের সঙ্গে আলাপ। প্রথম পর্ব এলে জানতে সাবস্ক্রাইব করুন।")}>Conversations with people who make things. Subscribe to hear when the first episode is out.</span>
<span class="d" style="font-size:13px"><a href="/podcast/"{bn("পডকাস্ট সম্পর্কে →")}>About the podcast →</a></span>
</div></div></section>'''

    # ---------------- home
    big = featured[0] if featured else (posts[0] if posts else None)
    side = [p for p in featured[1:]] + [p for p in posts if not p.get('featured')]
    side = [p for p in side if p is not big][:3]
    home_chips = ''.join([tag_chip('All', href='/writing/', on=True)] + [tag_chip(t) for t in tag_order[:5]])
    now = site.get('now') or []
    upd = site.get('updated') or ''
    upd_txt = datetime.strptime(upd[:10], '%Y-%m-%d').strftime('%B %Y') if upd else ''
    now_li = ''.join(f'<li>{esc(n[0] if isinstance(n, list) else n)}</li>' for n in now[:6])
    portrait = img(PORTRAIT, 'Portrait of Amer Habib', 'cover-img', eager=True) if exists(PORTRAIT) else ''
    home = f'''<section class="wrap hero">
<div class="txt">
<span class="kicker"{bn("স্থপতি · ডিজাইনার · উদ্যোক্তা · ঢাকা")}>Architect · Designer · Entrepreneur · Dhaka</span>
<h1{bn("আমি ভবন, ব্যবসা আর সেগুলো চালানোর সফটওয়্যার ডিজাইন করি।")}>I design buildings, businesses and the software that runs them.</h1>
<p{bn("২০১৪ সাল থেকে CREO-র প্রতিষ্ঠাতা। স্থাপত্য আর ডিজাইন নিয়ে লিখি, আর একটি পডকাস্ট আসছে।")}>Founder of CREO since 2014. I write about architecture and design, and a podcast is on the way.</p>
<div class="cta"><a class="btn btn-primary" href="/writing/"{bn("লেখা পড়ুন")}>Read the writing</a><a class="btn btn-outline" href="/podcast/"{bn("▶ পডকাস্ট")}>▶ The podcast</a><a class="btn btn-link" href="/about/#contact"{bn("একসাথে কাজ করুন →")}>Work with me →</a></div>
{C.status()}
</div>
<div class="portrait">{portrait}</div>
</section>
{pod_band}
<section class="wrap stack g24" style="padding-bottom:72px">
<div class="sec-head"><h2{bn("লেখা")}>Writing</h2><a href="/writing/"{bn(f"সব {bn_num(len(posts))}টি লেখা →")}>All {len(posts)} posts →</a></div>
<div class="chips">{home_chips}</div>
<div class="grid-w">
{(f'<a class="card feat" href="/writing/{big["slug"]}/"><div class="img" style="aspect-ratio:16 / 8">' + (img(big['_cover'], '') if big['_cover'] else '') + f'</div><div class="bd" style="padding:22px;gap:8px"><span class="kick">{esc(("FEATURED · " if big.get("featured") else "") + ((big.get("tags") or [""])[0]).upper())}</span><b style="font:700 28px/1.2 var(--display)">{esc(big["_t"])}</b><span class="ex">{esc(big["_ex"])}</span><span class="meta">{mon_year(big)} · {esc(big["_read"])}</span></div></a>') if big else ''}
<div class="stack g16">{''.join(mini(p) for p in side)}</div>
</div>
</section>
<section id="work" class="band"><div class="wrap sec stack g24">
<div class="sec-head"><h2{bn("কাজ")}>Work</h2><a href="/work/"{bn("স্থাপত্য · CREO · সফটওয়্যার →")}>Architecture · CREO · Software →</a></div>
<div class="grid-work">{''.join(work_card(w) for w in works)}{creo_card}</div>
<div class="grid-sw">{''.join(sw_card(p) for p in projects[:4])}</div>
</div></section>
<section class="wrap sec now">
<div class="l"><h2 style="font:700 34px var(--display)"{bn("এখন")}>Now</h2><span{bn("এই মাসে যা নিয়ে কাজ করছি।")}>What I'm working on this month.{(" Updated " + upd_txt + ".") if upd_txt else ""}</span></div>
<ul>{now_li}</ul>
</section>
{subbox('home')}'''
    home_head = ('<script>(function(){var h=decodeURIComponent(location.hash.slice(1));if(!h||h==="work"||h==="subscribe"||h==="main")return;var m,u;'
                 'if(m=/^post-(.+)$/.exec(h))u="/writing/"+m[1]+"/";else if(m=/^work-(.+)$/.exec(h))u="/work/"+m[1]+"/";'
                 'else if(h==="about")u="/about/";else if(h==="contact")u="/about/#contact";else if(h==="cv")u="/cv/";'
                 'else if(/^(dir-blog|journal|blog)$/.test(h))u="/writing/";else if(/^dir-(portfolio|projects|creo)$/.test(h))u="/work/";'
                 'else u="/desk/#"+encodeURIComponent(h);location.replace(u)})()</script>\n')
    ld = {'@context': 'https://schema.org', '@type': 'Person', 'name': NAME, 'alternateName': 'Amer Abdal Habib', 'url': SITE + '/',
          'image': SITE + '/' + PORTRAIT, 'jobTitle': 'Architect, designer, entrepreneur',
          'homeLocation': {'@type': 'Place', 'name': 'Dhaka, Bangladesh'}, 'alumniOf': ['North South University', 'Pratt Institute'],
          'worksFor': {'@type': 'Organization', 'name': 'CREO', 'url': 'https://creo.com.bd/'},
          'sameAs': [u for _, _, u, _ in (site.get('links') or []) if u and 'spotify' not in u]}
    home_head += f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    write('index.html', C.page(f'{NAME} | architect, designer, entrepreneur',
                               'Amer Habib is an architect, designer and entrepreneur in Dhaka, founder of CREO. Writing on architecture and design, work, and a podcast on the way.',
                               '/', home, 'home', head=home_head, sub_href='#subscribe'))

    # ---------------- writing index
    chips = ''.join([tag_chip('All', len(posts), '/writing/', True)] + [tag_chip(t, tags[t]) for t in tag_order])
    groups = []
    for p in posts:
        y = d(p).year
        if not groups or groups[-1][0] != y:
            groups.append((y, []))
        groups[-1][1].append(p)
    arch = ''
    for y, ps in groups:
        rows = ''.join(
            f'<a class="arow" href="/writing/{p["slug"]}/" data-tags="{esc("|".join(p.get("tags") or []))}" data-q="{esc(p["_t"] + " " + " ".join(p.get("tags") or []) + " " + p["_ex"])}">'
            f'<span>{"★ " if p.get("featured") else ""}{esc(p["_t"])}</span><span>{esc(((p.get("tags") or [""])[0]))} · {d(p).strftime("%-d %b")}</span></a>' for p in ps)
        arch += f'<div class="year"><div class="y"><b>{y}</b><span class="n">{len(ps)} post{"s" if len(ps) != 1 else ""}</span></div><div class="stack">{rows}</div></div>'
    bamboo = by.get('building-with-bamboo-a-talk-with-architect-vo-trong-nghia')
    writing = f'''<section class="wrap phead">
<span class="kicker">{len(posts)} posts · {years}</span>
<h1{bn("লেখা")}>Writing</h1>
<p{bn("স্থাপত্য আর ডিজাইন নিয়ে প্রবন্ধ, সাক্ষাৎকার, ভ্রমণের নোট আর ছবির গল্প। লেখাগুলো ইংরেজিতে।")}>Essays on architecture and design, interviews, travel notes and photo stories.</p>
<div class="search-row"><label for="ws" class="vh">Search writing</label><input id="ws" type="search" placeholder="Search titles and text" data-bn-ph="শিরোনাম ও লেখায় খুঁজুন"><div class="chips" role="group" aria-label="Topics">{chips}</div></div>
</section>
<section id="featured" aria-label="Featured" class="wrap feat-grid">{''.join(post_card(p) for p in featured[:3])}</section>
<section class="wrap two-col">
<div class="main"><h2 style="font:700 30px var(--display)"{bn("আর্কাইভ")}>Archive</h2><div id="archive" class="stack" style="gap:28px">{arch}</div><p id="archive-empty" class="empty" hidden{bn("কিছু মেলেনি। অন্য শব্দ বা বিষয় বেছে নিন।")}>Nothing matches. Try another word or topic.</p></div>
<aside>
<div class="side-box" id="subscribe"><b{bn("নতুন লেখা ইমেইলে পান")}>Get new essays by email</b><span style="font-size:14px;line-height:1.5;color:var(--ink-2)"{bn("মাঝে মাঝে একটা চিঠি। যেকোনো সময় বাদ দিতে পারবেন।")}>An occasional letter. Unsubscribe any time.</span>{subscribe_form('writing', 'em-writing')}<a href="/feed.xml" style="font-size:13px"{bn("RSS ফিড")}>RSS feed</a></div>
<div class="plain-box"><b{bn("পডকাস্ট")}>The podcast</b><span{bn("শিগগিরই আসছে। শুরুটা হয়েছিল ২০১৬ সালের এই সাক্ষাৎকার দিয়ে:")}>Coming soon. It started with this 2016 interview:</span>{f'<a href="/writing/{bamboo["slug"]}/" style="font-weight:600;font-size:14px">{esc(bamboo["_t"])}</a>' if bamboo else ''}<a href="/podcast/" style="font-weight:600;font-size:14px"{bn("পডকাস্ট সম্পর্কে →")}>About the podcast →</a></div>
</aside>
</section>'''
    write('writing/index.html', C.page(f'Writing | {NAME}', f'Essays on architecture and design, interviews, travel notes and photo stories by {NAME}.',
                                       '/writing/', writing, 'writing', sub_href='#subscribe'))

    # ---------------- articles
    items = []
    avatar = f'<img src="/{PORTRAIT}" alt="" loading="lazy">' if exists(PORTRAIT) else ''
    for i, p in enumerate(posts):
        title = p['_t']
        body = clean_body(p.get('html', ''), slugs)
        desc = clip(text(p.get('excerpt', '')) or text(body) or title)
        og = og_image(p['slug'], p['_cover'])
        cover = p['_cover']
        has_cover_in_body = cover and cover in (p.get('html') or '')
        extra = [u for u in (p.get('images') or []) if u != cover and u not in (p.get('html') or '') and exists(u)]
        gal = ''.join(f'<img loading="lazy" src="/{esc(u)}" alt="{esc(title)}, photo {n + 1}">' for n, u in enumerate(extra))
        newer, older = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        first = (p.get('tags') or [None])[0]
        rel = [q for q in posts if q is not p and first in (q.get('tags') or [])]
        rel = sorted(rel, key=lambda q: (not q['_cover'], not q.get('featured'), -d(q).toordinal()))[:3]
        tagchips = ''.join(tag_chip(t) for t in p.get('tags') or [])
        url = f'{SITE}/writing/{p["slug"]}/'
        ld = json.dumps({'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': title,
                         'datePublished': p['date'][:10], 'author': {'@type': 'Person', 'name': NAME, 'url': SITE + '/'},
                         'image': SITE + og if og else None, 'url': url}, ensure_ascii=False)
        pn = '<nav class="pn" aria-label="More writing">' + (
            f'<a href="/writing/{older["slug"]}/"><span{bn("← আগের")}>← OLDER</span><b>{esc(older["_t"])}</b></a>' if older else '<span></span>') + (
            f'<a class="r" href="/writing/{newer["slug"]}/"><span{bn("পরের →")}>NEWER →</span><b>{esc(newer["_t"])}</b></a>' if newer else '') + '</nav>'
        more = ''
        if rel:
            more = (f'<section class="wrap more"><h2>More on {esc(first.lower())}</h2><div class="grid-more">'
                    + ''.join(f'<a class="card" href="/writing/{q["slug"]}/"><div class="img">' + (img(q['_cover'], '') if q['_cover'] else '')
                              + f'</div><div class="bd" style="padding:14px"><b>{esc(q["_t"])}</b><span class="meta">{mon_year(q)}</span></div></a>' for q in rel)
                    + '</div></section>')
        art = f'''<div class="progress" aria-hidden="true"><i></i></div>
<article>
<header class="ahead">
<a class="back" href="/writing/"{bn("← লেখা")}>← Writing</a>
<span class="kicker red">{esc(" · ".join(t.upper() for t in p.get("tags") or []))}</span>
<h1>{esc(title)}</h1>
<div class="byline">{avatar}<b>Amer Habib</b><span><time datetime="{p['date'][:10]}">{full_date(p)}</time> · {esc(p['_read'])}</span><span class="sp"></span><button type="button" class="pill share" data-title="{esc(title)}" data-url="{url}"{bn("⇪ শেয়ার")}>⇪ Share</button></div>
</header>
{'' if not cover or has_cover_in_body else f'<div class="acover">{img(cover, title, "", eager=True)}</div>'}
<div class="prose">{body}{f'<div class="gal">{gal}</div>' if gal else ''}<div class="chips">{tagchips}</div></div>
</article>
<section class="aend">
<div class="author">{avatar.replace(' loading="lazy"', '')}<div style="display:flex;flex-direction:column;gap:4px"><b>Amer Habib</b><span><span{bn("ঢাকার স্থপতি, ডিজাইনার ও CREO-র প্রতিষ্ঠাতা।")}>Architect, designer and founder of CREO in Dhaka.</span> <a href="/about/"{bn("আরও জানুন")}>More about me</a></span></div></div>
<div class="side-box" id="subscribe" style="padding:24px"><b style="font-size:22px"{bn("ভালো লাগলে পরেরটা ইমেইলে পান।")}>Liked this? Get the next one by email.</b>{subscribe_form('post', 'em-post').replace('class="subform"', 'class="subform row"')}</div>
{pn}
</section>
{more}'''
        write(f'writing/{p["slug"]}/index.html', C.page(f'{title} | {NAME}', desc, f'/writing/{p["slug"]}/', art, 'writing', og, 'article',
                                                         f'<meta property="article:published_time" content="{p["date"][:10]}">\n'
                                                         f'<script type="application/ld+json">{ld}</script>\n', sub_href='#subscribe'))
        items.append((p, title, desc, og, body))

    # ---------------- work
    for w in works:
        og = og_image('work-' + w['slug'], w['_cover']) if w.get('_cover') else None
        rows = ''.join(f'<tr><th>{k}</th><td>{esc(w.get(f))}</td></tr>' for k, f in
                       [('Year', 'year'), ('Kind', 'kind'), ('Role', 'role'), ('Location', 'location'), ('Credits', 'credits')] if w.get(f))
        gal = ''.join(f'<figure><img loading="lazy" src="/{esc(x["src"])}" alt="{esc(x.get("name"))}"><figcaption>{esc(x.get("name"))}</figcaption></figure>'
                      for x in w['_imgs'] if x['src'] != w.get('_cover'))
        post = w.get('post') if w.get('post') in slugs else ''
        disc = ' · '.join((w.get('discipline') or []) + (w.get('sector') or []))
        body = f'''<article>
<header class="ahead">
<a class="back" href="/work/"{bn("← কাজ")}>← Work</a>
<span class="kicker red">{esc(("WORK · " + disc).upper())}</span>
<h1>{esc(w['name'])}</h1>
{f'<p style="margin:0;font-size:19px;line-height:1.6;color:var(--body)">{esc(w.get("brief"))}</p>' if w.get('brief') else ''}
</header>
{f'<div class="acover">{img(w["_cover"], w["name"], "", eager=True)}</div>' if w.get('_cover') else ''}
<div class="prose">
{f'<table class="facts">{rows}</table>' if rows else ''}
{clean_body(w.get('html', ''), slugs)}
{f'<h2>Drawings and photos</h2><div class="gal">{gal}</div>' if gal else ''}
{f'<p><a href="/writing/{post}/">Read the full post: {esc(by[post]["_t"])} →</a></p>' if post else ''}
</div>
</article>
<section class="aend"><div class="side-box" style="padding:24px"><b style="font-size:22px"{bn("একসাথে কাজ করতে চান?")}>Have a project in mind?</b><span style="font-size:15px;color:var(--ink-2)"{bn("নতুন প্রজেক্ট, সহযোগিতা বা শুধু হ্যালো।")}>New projects, collaborations or just a hello.</span><a class="btn btn-primary" style="align-self:flex-start" href="/about/#contact"{bn("যোগাযোগ করুন")}>Get in touch</a></div></section>'''
        write(f'work/{w["slug"]}/index.html', C.page(f"{w['name']} | {NAME}", clip(w.get('brief') or text(w.get('html')) or w['name']),
                                                    f"/work/{w['slug']}/", body, 'work', og, 'article'))
    allp = [p for p in (site.get('projects') or []) if p.get('st') in ('live', 'building')]
    work = f'''<section class="wrap phead">
<span class="kicker"{bn("স্থাপত্য · CREO · সফটওয়্যার")}>Architecture · CREO · Software</span>
<h1{bn("কাজ")}>Work</h1>
<p{bn("স্থাপত্যের কেস স্টাডি, CREO, আর নিজের বানানো সফটওয়্যার।")}>Architecture case studies, CREO, and the software I build for myself and for Dhaka businesses.</p>
</section>
<section class="wrap stack g24" style="padding-top:24px;padding-bottom:56px"><h2 style="font:700 30px var(--display)"{bn("স্থাপত্য")}>Architecture</h2><div class="grid-work">{''.join(work_card(w) for w in works)}{creo_card}</div></section>
<section class="band" id="software"><div class="wrap sec stack g24"><h2 style="font:700 30px var(--display)"{bn("সফটওয়্যার")}>Software</h2><div class="grid-sw">{''.join(sw_card(p) for p in allp)}</div></div></section>
<section class="wrap" style="padding-top:56px;padding-bottom:72px"><div class="subbox"><div class="t"><b{bn("একসাথে কাজ করতে চান?")}>Have a project in mind?</b><span{bn("নতুন প্রজেক্ট, সহযোগিতা বা শুধু হ্যালো। কয়েক দিনের মধ্যে উত্তর দিই।")}>New projects, collaborations or just a hello. I reply within a few days.</span></div><div style="flex:1 1 260px;display:flex;flex-wrap:wrap;gap:12px"><a class="btn btn-primary" href="/about/#contact"{bn("যোগাযোগ করুন")}>Get in touch</a><a class="btn btn-outline" href="/cv/"{bn("সিভি দেখুন")}>View CV</a></div></div></section>'''
    write('work/index.html', C.page(f'Work | {NAME}', f'Architecture, CREO and software by {NAME}.', '/work/', work, 'work'))

    # ---------------- podcast
    pod = f'''<section class="pod-hero"><div class="wrap">
<div class="art">{showart()}</div>
<div class="t">
<span class="kick"{bn("পডকাস্ট · শিগগিরই আসছে")}>THE PODCAST · COMING SOON</span>
<h1{bn("পডকাস্ট আসছে")}>The podcast is on its way</h1>
<p{bn("যাঁরা কিছু তৈরি করেন, তাঁদের সঙ্গে আলাপ: স্থপতি, ডিজাইনার, নির্মাতা আর উদ্যোক্তা। প্রথম পর্ব এলে ইমেইলে জানিয়ে দেব।")}>Conversations with people who make things: architects, designers, builders and founders. Leave your email and I'll tell you when the first episode is out.</p>
{subscribe_form('podcast', 'em-podcast')}
</div></div></section>
<section class="wrap two-col" style="padding-top:56px">
<div class="main">
<h2 style="font:700 30px var(--display)"{bn("কী থাকবে")}>What to expect</h2>
<div class="stack g12" style="font-size:17px;line-height:1.7;color:var(--body)">
<p style="margin:0"{bn("দীর্ঘ, মনোযোগী আলাপ: কীভাবে ভবন, বস্তু আর ব্যবসা তৈরি হয়, আর যাঁরা সেগুলো বানান তাঁরা কী শিখেছেন।")}>Long, unhurried conversations about how buildings, objects and businesses get made, and what the people who make them have learned along the way.</p>
<p style="margin:0"{bn("প্রতিটি পর্বের সঙ্গে থাকবে নোট, অধ্যায় আর ট্রান্সক্রিপ্ট।")}>Each episode will come with show notes, chapters and a transcript, here on the site.</p>
</div>
</div>
<aside>
{f'<div class="plain-box"><b{bn("সম্পর্কিত লেখা")}>Related writing</b><a href="/writing/{bamboo["slug"]}/" style="font-size:14px">{esc(bamboo["_t"])}</a><span{bn("২০১৬ সালের এই সাক্ষাৎকারই অনুষ্ঠানের ধরনটির প্রথম নমুনা।")}>This 2016 interview is the first try at the format.</span></div>' if bamboo else ''}
</aside>
</section>'''
    write('podcast/index.html', C.page(f'Podcast | {NAME}', f'Conversations with people who make things. A podcast by {NAME}, coming soon.',
                                       '/podcast/', pod, 'podcast'))

    # ---------------- about
    cv = site.get('cv') or {}
    joiner = lambda a: ' ' if re.search(r'\b(with|under|at|for)$', a or '') else ', '
    exp = ''.join(f'<span><b>{esc(a)}</b>{joiner(a)}{esc(b)}{" · " + esc(y) if y else ""}</span>' for a, b, y in cv.get('experience') or [])
    edu = ''.join(f'<span><b>{esc(a)}</b>, {esc(b)}{" · " + esc(y) if y else ""}</span>' for a, b, y in cv.get('education') or [])
    now_s = ''.join(f'<span>{esc(n[0] if isinstance(n, list) else n)}</span>' for n in now[:5])
    socials = ' · '.join(f'<a href="{esc(u)}" rel="me noopener" target="_blank">{esc(n.replace(" (Twitter)", ""))}</a>'
                         for n, _, u, _ in (site.get('links') or []) if u and 'spotify' not in u)
    topics = [('A project', 'একটি প্রজেক্ট'), ('CREO', 'CREO'), ('Podcast', 'পডকাস্ট'), ('Speaking / press', 'বক্তৃতা / প্রেস'), ('Just hello', 'শুধু হ্যালো')]
    topic_html = ''.join(f'<label class="topic"><input type="radio" name="topic" value="{esc(e)}"{" checked" if i == 0 else ""}><span{bn(b)}>{esc(e)}</span></label>' for i, (e, b) in enumerate(topics))
    wa = f'https://wa.me/{C.wa}' if C.wa else ''
    about = f'''<section class="wrap about-hero">
<div class="portrait">{portrait}</div>
<div class="txt">
{C.status('status').replace('class="status"', 'class="status" style="text-transform:uppercase"')}
<h1{bn("হ্যালো, আমি আমের।")}>Hi, I'm Amer.</h1>
<p class="lead"{bn("আমি ঢাকার একজন স্থপতি, ডিজাইনার ও উদ্যোক্তা। ঢাকা পৃথিবীর অন্যতম ঘনবসতিপূর্ণ শহর, আর আমি মনে করি ভাবনাচিন্তা করে করা ডিজাইন প্রায় যেকোনো সমস্যার সমাধান খুঁজে দিতে পারে।")}>I am an architect, designer and entrepreneur in Dhaka, one of the most densely populated cities in the world, and I see thoughtful design as a way through almost any problem.</p>
<p{bn("নর্থ সাউথ ইউনিভার্সিটি আর প্র্যাট ইনস্টিটিউটে (MS.Arch, ২০১৭) স্থাপত্য পড়েছি, স্টুডিও মুম্বাইয়ে বিজয় জৈনের কাছে আর ইনস্পেস আর্কিটেক্টসে কাজ শিখেছি, আর ২০১৪ সালে CREO প্রতিষ্ঠা করেছি। পাশাপাশি নিজের সফটওয়্যার বানাই।")}>I studied architecture at North South University and Pratt Institute (MS.Arch, 2017), trained under Bijoy Jain at Studio Mumbai Architects and with Inspace Architects, and founded CREO in 2014. On the side I build my own software.</p>
<div class="cta"><a class="btn btn-primary" href="#contact"{bn("যোগাযোগ করুন")}>Get in touch</a><a class="btn btn-outline" href="/cv/"{bn("সিভি দেখুন")}>View CV</a><a class="btn btn-link" href="/work/"{bn("কাজ দেখুন →")}>See the work →</a></div>
</div>
</section>
<section class="band"><div class="wrap cvgrid">
<div><h2{bn("অভিজ্ঞতা")}>Experience</h2>{exp}</div>
<div><h2{bn("শিক্ষা")}>Education</h2>{edu}</div>
<div><h2{bn("এখন")}>Now</h2>{now_s}{f"<small>updated {esc(upd_txt)}</small>" if upd_txt else ""}</div>
</div></section>
<section id="contact" class="wrap contact">
<div class="l">
<h2{bn("হ্যালো বলুন")}>Say hello</h2>
<p{bn("প্রজেক্ট, সহযোগিতা, পডকাস্টের অতিথি বা শুধু হ্যালো। কয়েক দিনের মধ্যে উত্তর দিই।")}>Projects, collaborations, podcast guests or just a hello. I reply within a few days.</p>
<div class="ways"><span>✉ <a href="mailto:{esc(C.email)}">{esc(C.email)}</a></span>{f'<span>✆ <a href="{esc(wa)}" target="_blank" rel="noopener">WhatsApp</a></span>' if wa else ''}<span>{socials}</span><span>⇩ <a href="/amer-habib.vcf" download{bn("আমার কন্টাক্ট সেভ করুন (.vcf)")}>Save my contact (.vcf)</a></span></div>
</div>
<form class="cform" novalidate>
<div class="two">
<label><span><span{bn("নাম")}>Name</span> <span class="req">*</span></span><input name="name" required autocomplete="name" placeholder="Your name" data-bn-ph="আপনার নাম" maxlength="120"></label>
<label><span><span{bn("ইমেইল")}>Email</span> <span class="req">*</span></span><input name="email" type="email" required autocomplete="email" placeholder="So I can reply" data-bn-ph="যাতে উত্তর দিতে পারি" maxlength="254"></label>
</div>
<fieldset><legend{bn("কী নিয়ে?")}>What's it about?</legend>{topic_html}</fieldset>
<label><span><span{bn("বার্তা")}>Message</span> <span class="req">*</span></span><textarea name="message" rows="6" required placeholder="What's on your mind?" data-bn-ph="কী ভাবছেন?" maxlength="8000"></textarea></label>
<span class="hp" aria-hidden="true"><input name="website" tabindex="-1" autocomplete="off"></span>
<div class="send"><button type="submit"{bn("বার্তা পাঠান")}>Send message</button><span><span{bn("নিজের অ্যাপ পছন্দ?")}>Prefer your own app?</span> <a href="mailto:{esc(C.email)}">Email</a>{f' or <a href="{esc(wa)}" target="_blank" rel="noopener">WhatsApp</a>' if wa else ''}.</span></div>
<p class="formmsg" role="status"></p>
<span class="note"{bn("স্প্যাম সার্ভারেই নিঃশব্দে আটকানো হয়; কোনো স্লাইডার বা ধাঁধা নেই।")}>Spam is filtered quietly on the server; no slider or puzzle.</span>
</form>
</section>'''
    write('about/index.html', C.page(f'About and contact | {NAME}', f'{NAME}: architect, designer and entrepreneur in Dhaka, founder of CREO. Bio, CV and how to get in touch.',
                                     '/about/', about, 'about', kind='profile'))

    # contact card
    vcf = ['BEGIN:VCARD', 'VERSION:3.0', 'N:Habib;Amer;Abdal;;', 'FN:Amer Habib', 'ORG:CREO', 'TITLE:Architect, designer, entrepreneur',
           f'EMAIL;TYPE=INTERNET:{C.email}', f'URL:{SITE}/', 'ADR;TYPE=WORK:;;;Dhaka;;;Bangladesh', 'END:VCARD']
    with open(os.path.join(ROOT, 'amer-habib.vcf'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(vcf) + '\n')

    # ---------------- cv
    if cv:
        def sec(h, rows):
            return f'<h2>{h}</h2><table class="facts" style="margin-bottom:8px">' + ''.join(rows) + '</table>' if rows else ''
        row = lambda a, b, y: f'<tr><td>{a}{f"<br><span style=color:var(--muted);font-size:14px>{esc(b)}</span>" if b else ""}</td><td style="text-align:right;white-space:nowrap;color:var(--muted);font:13px var(--mono)">{esc(y)}</td></tr>'
        body = (f'<article><header class="ahead"><a class="back" href="/about/"{bn("← পরিচিতি")}>← About</a><span class="kicker red">CURRICULUM VITAE</span><h1>Amer Abdal Habib</h1>'
                f'<p style="margin:0;font-size:19px;line-height:1.6;color:var(--body)">{esc(cv.get("summary"))}</p>'
                f'<div class="byline"><span>{esc(C.email)} · amerhabib.com · Dhaka</span><span class="sp"></span><button type="button" class="pill" onclick="print()"{bn("প্রিন্ট / PDF")}>Print / save PDF</button></div></header>'
                '<div class="prose" style="font-family:var(--sans);font-size:16px">'
                + sec('Experience', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('experience') or []])
                + sec('Education', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('education') or []])
                + sec('Selected work', [row(f'<a href="/work/{w["slug"]}/"><b>{esc(w["name"])}</b></a>', ' · '.join(x for x in [w.get('kind'), w.get('location')] if x), w.get('year') or '') for w in works])
                + sec('Software', [row(f'<a href="{esc(p["url"])}"><b>{esc(p["t"])}</b></a>' if p.get('url') else f'<b>{esc(p["t"])}</b>', p.get('sum') or '', p.get('st') or '') for p in site.get('projects') or []])
                + sec('Writing and talks', [row(f'<a href="/writing/{s}/"><b>{esc(by[s]["_t"])}</b></a>', '', mon_year(by[s])) for s in cv.get('writing') or [] if s in by])
                + '</div></article>')
        write('cv/index.html', C.page(f'CV | {NAME}', clip(cv.get('summary') or f'CV of {NAME}'), '/cv/', body, 'about'))

    # ---------------- 404
    nf = f'''<section class="wrap phead" style="padding-bottom:96px">
<span class="kicker red">404</span>
<h1{bn("এই পাতাটি পাওয়া যায়নি")}>That page isn't here</h1>
<p><span{bn("এই ঠিকানায় কিছু নেই:")}>Nothing lives at</span> <code class="mono" id="nf-path" style="font-size:15px"></code>. <span{bn("হয়তো সরে গেছে, অথবা খুঁজে দেখুন।")}>It may have moved; try a search.</span></p>
<div class="chips"><a class="btn btn-primary" href="/"{bn("হোম")}>Home</a><a class="btn btn-outline" href="/writing/"{bn("লেখা")}>Writing</a><button type="button" class="btn btn-outline search-btn"{bn("খুঁজুন")}>Search</button><a class="btn btn-link" href="/desk/">~$ open the desk →</a></div>
</section>
<script>document.getElementById('nf-path').textContent=decodeURIComponent(location.pathname+location.search).slice(0,120)</script>'''
    write('404.html', C.page(f'Page not found | {NAME}', "This page doesn't exist on amerhabib.com.", '/404', nf,
                             head='<meta name="robots" content="noindex">\n'))

    # ---------------- search index
    S = [{'t': 'Home', 'u': '/', 'k': 'Page', 'x': '', 'p': 1}, {'t': 'Writing', 'u': '/writing/', 'k': 'Page', 'x': 'blog posts essays', 'p': 1},
         {'t': 'Work', 'u': '/work/', 'k': 'Page', 'x': 'portfolio projects architecture software', 'p': 1},
         {'t': 'Podcast', 'u': '/podcast/', 'k': 'Page', 'x': 'episodes', 'p': 1},
         {'t': 'About and contact', 'u': '/about/', 'k': 'Page', 'x': 'bio contact email whatsapp', 'p': 1},
         {'t': 'CV', 'u': '/cv/', 'k': 'Page', 'x': 'resume curriculum vitae', 'p': 1},
         {'t': 'The desk', 'u': '/desk/', 'k': 'Page · the old desktop OS', 'x': 'terminal folders mind map games spotify', 'p': 1}]
    S += [{'t': p['_t'], 'u': f'/writing/{p["slug"]}/', 'k': 'Writing · ' + mon_year(p) + (' · ' + ', '.join(p.get('tags') or []) if p.get('tags') else ''),
           'x': p['_ex']} for p in posts]
    S += [{'t': w['name'], 'u': f'/work/{w["slug"]}/', 'k': 'Work · ' + ' · '.join(x for x in [w.get('kind'), w.get('year')] if x), 'x': w.get('brief') or ''} for w in works]
    S += [{'t': p['t'], 'u': p.get('url') or '/work/#software', 'k': 'Software · ' + p.get('st', ''), 'x': (p.get('sum') or '') + ' ' + (p.get('sub') or '')}
          for p in site.get('projects') or [] if p.get('st') in ('live', 'building')]
    S.append({'t': 'CREO', 'u': 'https://creo.com.bd/', 'k': 'Company · creo.com.bd', 'x': 'design furniture properties digital sourcing capital'})
    write('assets/site/search.json', json.dumps(S, ensure_ascii=False, separators=(',', ':')))

    # ---------------- sitemap
    today = (site.get('updated') or datetime.now(timezone.utc).strftime('%Y-%m-%d'))[:10]
    urls = [(SITE + '/', today), (SITE + '/writing/', items[0][0]['date'][:10] if items else today)]
    urls += [(f'{SITE}/writing/{p["slug"]}/', p['date'][:10]) for p, *_ in items]
    urls += [(SITE + '/work/', today)] + [(f'{SITE}/work/{w["slug"]}/', today) for w in works]
    urls += [(SITE + '/podcast/', today), (SITE + '/about/', today)]
    if cv:
        urls.append((SITE + '/cv/', today))
    if os.path.exists(os.path.join(ROOT, 'apps', 'prayer', 'index.html')):
        urls.append((SITE + '/apps/prayer/', today))
    urls.append((SITE + '/desk/', today))
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write(''.join(f'<url><loc>{u}</loc><lastmod>{dd}</lastmod></url>\n' for u, dd in urls))
        f.write('</urlset>\n')

    # ---------------- RSS (guids stay on the old /blog/ address so readers don't see every post again)
    def absolute(h):
        return re.sub(r'''(src|href)=(["'])/(?!/)''', r'\1=\2' + SITE + '/', h)
    rss = []
    for p, t, dsc, o, b in items:
        dt = format_datetime(datetime.strptime(p['date'][:10], '%Y-%m-%d').replace(tzinfo=timezone.utc))
        u = f'{SITE}/writing/{p["slug"]}/'
        g = f'{SITE}/blog/{p["slug"]}/'
        rss.append(f'<item><title>{esc(t)}</title><link>{u}</link><guid isPermaLink="false">{g}</guid><pubDate>{dt}</pubDate>'
                   f'<description>{esc(dsc)}</description><content:encoded><![CDATA[{absolute(b).replace("]]>", "]]&gt;")}]]></content:encoded></item>')
    with open(os.path.join(ROOT, 'feed.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
                'xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
                f'<title>{NAME}</title><link>{SITE}/</link><description>{esc(site.get("tagline") or "")}</description><language>en</language>'
                f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>' + ''.join(rss) + '</channel></rss>\n')

    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(f'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /api/\nDisallow: /newsletter/\n\nSitemap: {SITE}/sitemap.xml\n')

    print('pages: home, %d posts, writing, %d works, work, podcast, about, cv, 404, search (%d), sitemap (%d urls), feed, robots'
          % (len(items), len(works), len(S), len(urls)))


if __name__ == '__main__':
    main()
