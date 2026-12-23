#!/usr/bin/env python3
"""Write the reading site: every public page except the desktop.

The site is a blog, podcast and personal site. The desktop (desk/index.html,
"The Desk") is a playful second view of the same content. Both read only
content/site.js and content/blog.js, which notion_sync.py writes from Notion,
so the two never drift apart. From those files this script writes:

    index.html               home: who I am, latest episode, writing, work, now, subscribe
    blog/index.html          Writing: featured posts, tag filters, archive by year
    blog/<slug>/index.html   one page per post (reading layout, preview tags)
    podcast/index.html       the show (or a "coming soon" page until SITE.podcast has episodes)
    about/index.html         bio, CV highlights, contact form (posts to /api/contact)
    work/, work/<slug>/      case studies (Works + Portfolio)
    cv/index.html            CV
    assets/search.json       index for the search box
    assets/og/<slug>.jpg     preview images (JPEG: not every app shows WebP)
    sitemap.xml, feed.xml (RSS), robots.txt

Styles and scripts live in assets/site.css and assets/site.js.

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


ASSET_V = '5'  # bump when assets/site.css or site.js change, to beat caches
FONTS = 'https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@400;500&family=Space+Grotesk:wght@500;700&family=Source+Serif+4:ital,wght@0,400;0,600;1,400&display=swap'
NAV = [('Writing', '/blog/', 'writing'), ('Podcast', '/podcast/', 'podcast'), ('Work', '/work/', 'work'), ('About', '/about/', 'about')]
THEME_BOOT = ("<script>(function(){var m;try{m=localStorage.getItem('ah-theme2')}catch(e){}"
              "document.documentElement.dataset.theme=m||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')})()</script>")
SVG_SEARCH = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>'
SVG_SUN = '<svg class="theme-ico-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
SVG_MOON = '<svg class="theme-ico-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
SVG_MIC = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>'
SVG_MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'


def fmt_date(d):
    return datetime.strptime(d[:10], '%Y-%m-%d').strftime('%-d %B %Y')


def mon_year(d):
    return datetime.strptime(d[:10], '%Y-%m-%d').strftime('%b %Y')


def read_min(h):
    return max(1, round(len(text(h).split()) / 220))


def abs_media(h):
    'Content HTML written for the desk uses media/... paths; make them site-absolute.'
    return re.sub(r'''(src|href)=(["'])(media/)''', r'\1=\2/\3', h or '')


class Ctx:
    pass


def sub_form(source, label='Subscribe', placeholder='you@email.com'):
    return (f'<form class="subform" data-api="/api/subscribe" novalidate>'
            f'<input type="hidden" name="source" value="{esc(source)}">'
            f'<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">'
            f'<input type="email" name="email" required autocomplete="email" placeholder="{placeholder}" aria-label="Email address">'
            f'<button class="btn red" type="submit">{label}</button><p class="msg" role="status" aria-live="polite"></p></form>')


def follow_line(c):
    p = c.podcast or {}
    yt = p.get('youtube') or (c.site or {}).get('youtube')
    bits = [f'<a href="{esc(yt)}">Subscribe on YouTube</a>'] if yt else []
    bits += [f'<a href="{esc(p[k])}">{n}</a>' for k, n in [('spotify', 'Spotify'), ('apple', 'Apple Podcasts')] if p.get(k)]
    bits.append('<a href="/feed.xml">RSS</a>')
    return ' · '.join(bits)


def page(c, title, desc, path, body, active='', og=None, kind='website', extra_head='', has_sub=False, home=False):
    url = SITE + path
    img = og if (og or '').startswith('http') else SITE + (og or HOME_OG)
    nav = ''.join(f'<a href="{u}"{" aria-current=page" if k == active else ""}>{n}</a>' for n, u, k in NAV)
    drawer = ''.join(f'<a href="{u}">{n}</a>' for n, u, k in NAV) + '<a href="/desk/">The Desk</a>'
    links = ''.join(f'<li><a href="{esc(l[2])}" rel="me">{esc(l[0].replace(" (Twitter)", ""))}</a></li>' for l in c.links)
    st = c.site.get('status') or {}
    status = f'<span class="status{"" if st.get("state") == "available" else " busy"}">● {esc(st.get("text"))}</span>' if st.get('text') else ''
    foot_sub = '' if has_sub else f'<div id="subscribe"><b>Get new essays and episodes</b><p>An occasional letter. No spam.</p>{sub_form("footer")}</div>'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{THEME_BOOT}
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f6f5f1">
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
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="/assets/site.css?v={ASSET_V}">
{extra_head}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<div class="wrap">
<a class="brand" href="/"><img src="/assets/icons/logo-64.png" srcset="/assets/icons/logo-64.png 1x, /assets/icons/logo-128.png 2x" width="32" height="32" alt="">{NAME}</a>
<nav class="nav" aria-label="Main">{nav}</nav>
<button class="icon-btn" id="theme" type="button" aria-label="Switch theme">{SVG_SUN}{SVG_MOON}</button>
<button class="icon-btn search" type="button" data-search aria-label="Search (Ctrl K)">{SVG_SEARCH}</button>
<a class="btn red sub" href="#subscribe">Subscribe</a>
<button class="icon-btn menu-btn" id="menu" type="button" aria-label="Menu" aria-expanded="false" aria-controls="drawer">{SVG_MENU}</button>
</div>
<nav class="drawer" id="drawer" aria-label="Menu">{drawer}<a href="#" data-search>Search</a></nav>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
<div class="wrap">
<div class="cols4">
<div><span class="nm"><img src="/assets/icons/logo-64.png" width="28" height="28" alt="">{NAME}</span><p>{esc(c.bio)}</p>{status}</div>
<div><b>Read and listen</b><ul><li><a href="/blog/">Writing</a></li><li><a href="/podcast/">Podcast</a></li><li><a href="/feed.xml">RSS</a></li></ul></div>
<div><b>About</b><ul><li><a href="/about/">About and contact</a></li><li><a href="/work/">Work</a></li><li><a href="/cv/">CV</a></li><li><a href="https://creo.com.bd/">CREO ↗</a></li></ul></div>
<div><b>Elsewhere</b><ul>{links}</ul></div>
{foot_sub}
</div>
<div class="base"><span>© {datetime.now(timezone.utc).year} {NAME}</span><a class="desk" href="/desk/">~$ open the desk →</a></div>
</div>
</footer>
<dialog class="sdlg" id="search" aria-label="Search"><input type="search" placeholder="Search writing, work and pages" aria-label="Search"><ul></ul></dialog>
<script src="/assets/site.js?v={ASSET_V}" defer></script>
</body>
</html>
'''


def post_card(p, big=False):
    cover = f'<img class="cv" loading="lazy" src="/{esc(p["cover"])}" alt="">' if p.get('cover') else ''
    tags = ' · '.join(t.upper() for t in (p.get('tags') or [])[:2])
    kick = ('FEATURED · ' if p.get('featured') and big else '') + tags
    ex = f'<span class="ex">{esc(clip(p["_desc"], 150))}</span>' if big else ''
    return (f'<a class="card{" big" if big else ""}" href="/blog/{p["slug"]}/">{cover if big else ''}'
            f'<span class="in"><span class="kicker acc">{esc(kick)}</span><b>{esc(p["_title"])}</b>{ex}'
            f'<span class="meta">{mon_year(p["date"])} · {p["_min"]} min read</span></span></a>')


YT_RE = re.compile(r'(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})')
TS_RE = re.compile(r'(?<![\d:])((?:\d{1,2}:)?[0-5]?\d:[0-5]\d)(?![\d:])')


def yt_id(u):
    m = YT_RE.search(u or '')
    return m.group(1) if m else None


def secs(ts):
    n = 0
    for part in ts.split(':'):
        n = n * 60 + int(part)
    return n


def chapters(body):
    """Timestamps at the start of a paragraph or list item ("12:30 On drawing by hand") become chapters
    and clickable links that seek the video. Returns (body with links, [(seconds, label, ts)])."""
    out = []
    def line(m):
        ts, rest = m.group(2), m.group(3)
        label = re.sub(r'<[^>]+>', '', rest).strip(' -–—·:')
        if label:
            out.append((secs(ts), html.unescape(label), ts))
        return f'{m.group(1)}<a class="ts" href="#t={secs(ts)}" data-t="{secs(ts)}">{ts}</a>{rest}'
    body = re.sub(r'(<(?:p|li)>\s*)\(?((?:\d{1,2}:)?[0-5]?\d:[0-5]\d)\)?((?:(?!</(?:p|li)>).)*)', line, body, flags=re.S)
    return body, out


def yt_player(vid, title):
    return (f'<div class="yt" data-yt="{vid}"><img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy">'
            f'<button type="button" aria-label="Play {esc(title)}"><svg viewBox="0 0 68 48" aria-hidden="true"><path d="M66.5 7.7a8.5 8.5 0 0 0-6-6C55.3.3 34 .3 34 .3S12.7.3 7.5 1.7a8.5 8.5 0 0 0-6 6C.1 12.9.1 24 .1 24s0 11.1 1.4 16.3a8.5 8.5 0 0 0 6 6C12.7 47.7 34 47.7 34 47.7s21.3 0 26.5-1.4a8.5 8.5 0 0 0 6-6c1.4-5.2 1.4-16.3 1.4-16.3s0-11.1-1.4-16.3z" fill="#c4231c"/><path d="M45 24 27 14v20" fill="#fff"/></svg></button>'
            f'<noscript><a href="https://www.youtube.com/watch?v={vid}">Watch on YouTube</a></noscript></div>')


def podcast_block(c, compact=False):
    p = c.podcast or {}
    eps = c.episodes
    name = p.get('name') or 'The podcast'
    art = f'<img class="art" src="/{esc(p["art"])}" alt="">' if p.get('art') else f'<span class="art" aria-hidden="true">{SVG_MIC}</span>'
    if eps:
        e = eps[0]
        thumb = f'<a class="art thumb" href="/podcast/{e["slug"]}/"><img src="https://i.ytimg.com/vi/{e["_yt"]}/hqdefault.jpg" alt=""><span aria-hidden="true">▶</span></a>'
        return (f'<div class="pod">{thumb}<div class="bd"><span class="kicker">{esc(name.upper())} · LATEST{" · EP " + esc(str(e["episode"])) if e.get("episode") else ""}</span>'
                f'<b><a href="/podcast/{e["slug"]}/">{esc(e["_title"])}</a></b><p>{esc(clip(e["_desc"], 160))}{" · " + esc(e["duration"]) if e.get("duration") else ""}</p>'
                f'<p>{follow_line(c)} · <a href="/podcast/">All episodes →</a></p></div></div>')
    return (f'<div class="pod">{art}<div class="bd"><span class="kicker">PODCAST · COMING SOON</span>'
            f'<b>{esc(p.get("tagline") or "Conversations with people who make things")}</b>'
            f'<p>{esc(p.get("blurb") or "Architects, designers, builders and founders on how their work gets made. Get the first episode by email.")}</p>'
            f'{sub_form("podcast", "Notify me")}<p><a href="/podcast/">About the show →</a></p></div></div>')


def home_page(c):
    hero = c.site.get('hero') or {}
    st = c.site.get('status') or {}
    feat = [p for p in c.posts if p.get('featured')]
    big = feat[0] if feat else c.posts[0]
    side = [p for p in c.posts if p is not big][:3]
    tags = c.tag_counts[:5]
    chips = '<a class="chip on" href="/blog/">All</a>' + ''.join(f'<a class="chip" href="/blog/#{esc(t)}">{esc(t)}</a>' for t, n in tags)
    works = ''.join(
        f'<a class="card" href="/work/{w["slug"]}/">' + (f'<img class="cv" loading="lazy" src="/{esc(w["_cover"])}" alt="">' if w.get('_cover') else '')
        + f'<span class="in"><b>{esc(w["name"])}</b><span class="meta">{esc(" · ".join(x for x in [w.get("role") or w.get("kind"), w.get("year")] if x))}</span></span></a>'
        for w in c.works[:2])
    creo = text(c.site.get('creo') or '')
    creo = re.sub(r'\s*creo\.com\.bd\s*$', '', creo)
    apps = ''.join(
        f'<a class="app" href="{esc(p.get("url") or "/work/")}"><b>{esc(p["t"])}</b><span>{esc(clip(p.get("sum") or "", 70))}</span>'
        f'<i class="{esc(p.get("st"))}">● {esc(p.get("st"))}{" · " + esc(p["sub"]) if p.get("sub") else ""}</i></a>'
        for p in c.projects[:4])
    now = ''.join(f'<li>{esc(n[0])}</li>' for n in (c.site.get('now') or [])[:6])
    upd = c.site.get('updated')
    upd = datetime.strptime(upd[:10], '%Y-%m-%d').strftime('%B %Y') if upd else ''
    redirect = ('<script>(function(h){if(!h)return;h=decodeURIComponent(h.slice(1));var m,go;'
                'if(m=/^post-(.+)$/.exec(h))go="/blog/"+m[1]+"/";else if(m=/^work-(.+)$/.exec(h))go="/work/"+m[1]+"/";'
                'else if(h==="contact"||h==="about")go="/about/#"+h;else if(h==="cv")go="/cv/";'
                'else if(["subscribe","work","writing","podcast","now","main"].indexOf(h)<0)go="/desk/#"+h;'
                'if(go)location.replace(go)})(location.hash)</script>\n')
    body = f'''<div class="wrap">
<section class="hero">
<div class="txt">
<span class="kicker">{esc((c.site.get("tagline") or "").replace(" · ", " · ").upper())} · DHAKA</span>
<h1>{esc(hero.get("title") or "I design buildings, businesses and the software that runs them.")}</h1>
<p>{esc(hero.get("lede") or "Founder of CREO since 2014. I write about architecture and design, and I’m starting a podcast with people who make things.")}</p>
<div class="ctas"><a class="btn primary" href="/blog/">Read the writing</a><a class="btn ghost" href="/podcast/">▶ The podcast</a><a class="lnk" href="/about/#contact">Work with me →</a></div>
{f'<span class="status{"" if st.get("state") == "available" else " busy"}">● {esc(st.get("text"))}</span>' if st.get("text") else ""}
</div>
<img class="portrait" src="/media/about/amer-habib.jpg" alt="Amer Habib" width="400" height="500">
</section>
<section aria-label="Podcast" style="padding-bottom:64px">{podcast_block(c)}</section>
<section id="writing" style="padding-bottom:72px">
<div class="sec-h"><h2>Writing</h2><a href="/blog/">All {len(c.posts)} posts →</a></div>
<div class="chips">{chips}</div>
<div class="feat">{post_card(big, True)}<div class="side">{"".join(post_card(p) for p in side)}</div></div>
</section>
</div>
<section id="work" class="band"><div class="wrap sec">
<div class="sec-h"><h2>Work</h2><a href="/work/">Architecture · CREO · Software →</a></div>
<div class="wgrid">{works}<div class="creo"><b>CREO</b><p>{esc(creo)}</p><a href="https://creo.com.bd/">creo.com.bd ↗</a></div></div>
<div class="apps">{apps}</div>
</div></section>
<div class="wrap">
<section id="now" class="sec now"><div><h2 style="font-size:34px">Now</h2><p class="muted">What I’m working on{(". Updated " + upd) if upd else ""}.</p></div><ul>{now}</ul></section>
<section id="subscribe" style="padding-bottom:72px"><div class="subbox"><div class="t"><h2>Get new essays and episodes</h2><p>An occasional letter when something new is up. No spam, unsubscribe any time.</p><p class="follow">Or follow: {follow_line(c)}</p></div>{sub_form("home")}</div></section>
</div>'''
    desc = clip(text(c.site.get('cv', {}).get('summary') or '') + ' Writing on architecture and design, a podcast, and work.')
    return page(c, f'{NAME} | {c.site.get("tagline") or "architect, designer, entrepreneur"}', desc, '/', body, '', None, 'website', redirect + c.person_ld, True, True)


def writing_page(c):
    chips = f'<button class="chip" type="button" data-tag="all" aria-pressed="true">All <small>{len(c.posts)}</small></button>' + ''.join(
        f'<button class="chip" type="button" data-tag="{esc(t)}" aria-pressed="false">{esc(t)} <small>{n}</small></button>' for t, n in c.tag_counts)
    feat = [p for p in c.posts if p.get('featured')][:3]
    years = {}
    for p in c.posts:
        years.setdefault(p['date'][:4], []).append(p)
    arch = ''
    for y in sorted(years, reverse=True):
        ps = years[y]
        lis = ''.join(
            f'<li data-tags="{esc("|".join(p.get("tags") or []))}" data-q="{esc((p["_title"] + " " + p["_desc"]).lower())}">'
            f'<a href="/blog/{p["slug"]}/"><span>{esc(p["_title"])}</span><small>{esc(" · ".join((p.get("tags") or [])[:2]))} · {datetime.strptime(p["date"][:10], "%Y-%m-%d").strftime("%-d %b")}</small></a></li>'
            for p in ps)
        arch += f'<div class="yr"><div><b>{y}</b><small>{len(ps)} post{"s" if len(ps) != 1 else ""}</small></div><ul>{lis}</ul></div>'
    first, last = c.posts[-1]['date'][:4], c.posts[0]['date'][:4]
    body = f'''<div class="wrap">
<header class="pagehead"><span class="kicker">{len(c.posts)} POSTS · {first} TO {last}</span><h1>Writing</h1><p>Essays on architecture and design, interviews, travel notes and photo stories.</p></header>
{f'<div class="grid">{"".join(post_card(p, True) for p in feat)}</div>' if feat else ''}
<div class="filters" role="group" aria-label="Filter posts"><input id="wq" type="search" placeholder="Search titles and text" aria-label="Search posts">{chips}</div>
<div class="cols" style="padding-bottom:72px">
<section class="archive" id="archive" aria-label="Archive"><h2>Archive</h2>{arch}<p class="empty" id="wempty" hidden>No posts match. Try another tag.</p></section>
<aside class="aside"><div class="box tint" id="subscribe"><h3>Get new essays by email</h3><p>An occasional letter. Unsubscribe any time.</p>{sub_form("writing")}<p style="margin:10px 0 0"><a href="/feed.xml">RSS feed</a></p></div>
<div class="box"><h3>Also on the podcast</h3><p>{esc((c.podcast or {}).get("tagline") or "Conversations with people who make things. Coming soon.")}</p><a href="/podcast/">Listen →</a></div></aside>
</div>
</div>'''
    return page(c, f'Writing | {NAME}', f'Writing on architecture, design, travel and life by {NAME}.', '/blog/', body, 'writing', has_sub=True)


def article_page(c, i, p):
    title, body = p['_title'], p['_body']
    cover = p.get('cover')
    has_cover_in_body = cover and cover in body
    imgs = [u for u in (p.get('images') or []) if u != cover and u not in (p.get('html') or '')]
    gal = ''.join(f'<img loading="lazy" src="/{esc(u)}" alt="{esc(title)}, photo {n + 1}">' for n, u in enumerate(imgs))
    tags = p.get('tags') or []
    newer, older = (c.posts[i - 1] if i else None), (c.posts[i + 1] if i + 1 < len(c.posts) else None)
    pn = '<nav class="pn" aria-label="More posts">' + (
        f'<a href="/blog/{older["slug"]}/"><span>← Older</span>{esc(older["_title"])}</a>' if older else '') + (
        f'<a class="nx" href="/blog/{newer["slug"]}/"><span>Newer →</span>{esc(newer["_title"])}</a>' if newer else '') + '</nav>'
    rel = [q for q in c.posts if q is not p and set(q.get('tags') or []) & set(tags)]
    rel = sorted(rel, key=lambda q: (not q.get('cover'), not q.get('featured')))[:3]
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': title,
                     'datePublished': p['date'][:10], 'author': {'@type': 'Person', 'name': NAME, 'url': SITE + '/'},
                     'image': SITE + p['_og'] if p['_og'] else None, 'url': f'{SITE}/blog/{p["slug"]}/'}, ensure_ascii=False)
    html_ = f'''<div class="progress" aria-hidden="true"></div>
<article>
<header class="ahead"><a class="back" href="/blog/">← Writing</a>
<p class="kicker acc" style="margin:18px 0 0">{esc(" · ".join(t.upper() for t in tags))}</p>
<h1>{esc(title)}</h1>
<div class="byline"><img src="/media/about/amer-habib.jpg" alt=""><b>{NAME}</b><time datetime="{p['date'][:10]}">{fmt_date(p['date'])}</time><span>· {p['_min']} min read</span><span class="sp"></span><button class="chip" type="button" data-share>⇪ Share</button></div>
</header>
{'' if not cover or has_cover_in_body else f'<img class="cover" src="/{esc(cover)}" alt="">'}
<div class="prose">{body}{f'<div class="gal">{gal}</div>' if gal else ''}</div>
</article>
<div class="afoot">
{f'<div class="tags">{"".join(f"<a class=chip href=/blog/#{esc(t)}>{esc(t)}</a>" for t in tags)}</div>' if tags else ''}
<div class="box author"><img src="/media/about/amer-habib.jpg" alt=""><p><b>{NAME}</b> · {esc(c.bio)} <a href="/about/">More about me</a> · <a href="/desk/#post-{p['slug']}">open on the desk</a></p></div>
<div class="box tint" id="subscribe"><h3>Liked this? Get the next one by email.</h3>{sub_form("post:" + p["slug"])}</div>
{pn}
</div>
{f'<section class="wrap" style="padding-bottom:72px"><div class="sec-h"><h2 style="font-size:26px">More on {esc(tags[0].lower())}</h2></div><div class="grid">{"".join(post_card(q, True) for q in rel)}</div></section>' if rel else ''}'''
    return page(c, f'{title} | {NAME}', p['_desc'], f'/blog/{p["slug"]}/', html_, 'writing', p['_og'], 'article',
                f'<meta property="article:published_time" content="{p["date"][:10]}">\n<script type="application/ld+json">{ld}</script>\n', True)


def podcast_page(c):
    p = c.podcast or {}
    eps = c.episodes
    name = p.get('name') or 'The podcast'
    yt = p.get('youtube') or (c.site or {}).get('youtube')
    art = f'<img class="art" src="/{esc(p["art"])}" alt="">' if p.get('art') else f'<span class="art" aria-hidden="true">{SVG_MIC}</span>'
    if eps:
        e = eps[0]
        hero = (f'<span class="kicker">{esc(name.upper())}</span><h1>{esc(p.get("tagline") or name)}</h1>'
                f'<p>{esc(p.get("blurb") or "Conversations with people who make things. New episodes on YouTube, with show notes and chapters here.")}</p>'
                f'<div class="chips">{"".join(f"<a class=chip href={esc(u)}>{n}</a>" for u, n in [(yt, "▶ Subscribe on YouTube"), (p.get("spotify"), "Spotify"), (p.get("apple"), "Apple Podcasts")] if u)}</div>')
        latest = (f'<section class="wrap sec"><div class="sec-h"><h2>Latest episode</h2></div><div class="ep-latest">{yt_player(e["_yt"], e["_title"])}'
                  f'<div><span class="kicker acc">{("EPISODE " + esc(str(e["episode"])) + " · ") if e.get("episode") else ""}{fmt_date(e["date"])}{" · " + esc(e["duration"]) if e.get("duration") else ""}</span>'
                  f'<h3><a href="/podcast/{e["slug"]}/">{esc(e["_title"])}</a></h3><p class="muted">{esc(e["_desc"])}</p><a href="/podcast/{e["slug"]}/">Show notes and chapters →</a></div></div></section>')
        lis = ''.join(f'<li><a href="/podcast/{x["slug"]}/"><img class="th" loading="lazy" src="https://i.ytimg.com/vi/{x["_yt"]}/mqdefault.jpg" alt=""><span><b>{esc(x["_title"])}</b><small>{("Ep " + esc(str(x["episode"])) + " · ") if x.get("episode") else ""}{fmt_date(x["date"])}</small></span><small>{esc(x.get("duration") or "")}</small></a></li>' for x in eps)
        rest = latest + f'<section class="wrap sec" style="padding-top:0"><div class="sec-h"><h2>All episodes</h2><span class="muted">Newest first</span></div><ul class="eps">{lis}</ul>' \
            f'<div class="box tint" style="margin-top:32px"><h3>Get new episodes by email</h3>{sub_form("podcast", "Notify me")}</div></section>'
    else:
        hero = (f'<span class="kicker">PODCAST · COMING SOON</span><h1>{esc(p.get("tagline") or "Conversations with people who make things")}</h1>'
                f'<p>{esc(p.get("blurb") or "Architects, designers, builders and founders on how their work actually gets made. The first episodes are being recorded now.")}</p>'
                f'<p>Get the first episode by email:</p>{sub_form("podcast", "Notify me")}')
        interview = next((q for q in c.posts if 'Interview' in (q.get('tags') or [])), None)
        rest = ('<section class="wrap sec"><div class="cols"><div><h2 style="font-size:28px;margin-bottom:12px">What to expect</h2>'
                '<p class="muted" style="font-size:17px">Long conversations, one guest at a time: how a building, a company or a piece of software went from idea to real. '
                'Every episode goes up on YouTube, with show notes, chapters and a transcript here.</p></div>'
                + (f'<aside class="box"><h3>A preview in writing</h3><p>The 2016 interview is the closest thing to the format.</p><a href="/blog/{interview["slug"]}/">{esc(interview["_title"])} →</a></aside>' if interview else '')
                + '</div></section>')
    body = f'<section class="phero" id="subscribe"><div class="wrap">{art}<div class="bd">{hero}</div></div></section>{rest}'
    return page(c, f'{name} | {NAME}', clip(p.get('blurb') or f'A podcast by {NAME}: conversations with people who make things.'), '/podcast/', body, 'podcast', has_sub=True)


def episode_page(c, i, e):
    p = c.podcast or {}
    name = p.get('name') or 'The podcast'
    yt = p.get('youtube') or (c.site or {}).get('youtube')
    body, chs = chapters(e['_body'])
    # an optional "Transcript" heading: everything after it folds away
    m = re.search(r'<h[23][^>]*>\s*Transcript\s*</h[23]>', body, re.I)
    transcript = ''
    if m:
        body, transcript = body[:m.start()], body[m.end():]
    newer, older = (c.episodes[i - 1] if i else None), (c.episodes[i + 1] if i + 1 < len(c.episodes) else None)
    pn = '<nav class="pn" aria-label="More episodes">' + (
        f'<a href="/podcast/{older["slug"]}/"><span>← Previous episode</span>{esc(older["_title"])}</a>' if older else '') + (
        f'<a class="nx" href="/podcast/{newer["slug"]}/"><span>Next episode →</span>{esc(newer["_title"])}</a>' if newer else '') + '</nav>'
    chap = ('<aside class="box chapters"><h3>Chapters</h3><ol>' + ''.join(
        f'<li><a class="ts" href="#t={t}" data-t="{t}"><span>{ts}</span>{esc(l)}</a></li>' for t, l, ts in chs) + '</ol></aside>') if chs else ''
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'VideoObject', 'name': e['_title'], 'description': e['_desc'],
                     'uploadDate': e['date'][:10], 'thumbnailUrl': f'https://i.ytimg.com/vi/{e["_yt"]}/hqdefault.jpg',
                     'embedUrl': f'https://www.youtube-nocookie.com/embed/{e["_yt"]}', 'url': f'{SITE}/podcast/{e["slug"]}/',
                     'partOfSeries': {'@type': 'CreativeWorkSeries', 'name': name, 'url': SITE + '/podcast/'}}, ensure_ascii=False)
    html_ = f'''<article class="episode">
<header class="ahead"><a class="back" href="/podcast/">← {esc(name)}</a>
<p class="kicker acc" style="margin:18px 0 0">{("EPISODE " + esc(str(e["episode"])) + " · ") if e.get("episode") else ""}{fmt_date(e["date"])}{" · " + esc(e["duration"]) if e.get("duration") else ""}</p>
<h1>{esc(e["_title"])}</h1>
</header>
<div class="ep-player">{yt_player(e["_yt"], e["_title"])}
<div class="ep-actions"><a class="btn red" href="https://www.youtube.com/watch?v={e["_yt"]}">Watch on YouTube</a>{f'<a class="btn ghost" href="{esc(yt)}">Subscribe</a>' if yt else ''}<button class="chip" type="button" data-share>⇪ Share</button></div></div>
<div class="ep-body"><div class="prose">{body}</div>{chap}</div>
{f'<details class="transcript"><summary>Transcript</summary><div class="prose">{transcript}</div></details>' if transcript.strip() else ''}
</article>
<div class="afoot">
<div class="box tint" id="subscribe"><h3>Get new episodes by email.</h3>{sub_form("podcast:" + e["slug"], "Notify me")}</div>
{pn}
</div>'''
    return page(c, f'{e["_title"]} | {name}', e['_desc'], f'/podcast/{e["slug"]}/', html_, 'podcast',
                f'https://i.ytimg.com/vi/{e["_yt"]}/maxresdefault.jpg', 'video.episode',
                f'<script type="application/ld+json">{ld}</script>\n', True)


def about_page(c):
    cv = c.site.get('cv') or {}
    about = abs_media(strip_wp(c.site.get('about') or ''))
    exp = ''.join(f'<li><b>{esc(x[0])}</b>, {esc(x[1])}<small>{esc(x[2])}</small></li>' for x in cv.get('experience') or [])
    edu = ''.join(f'<li><b>{esc(x[0])}</b>, {esc(x[1])}<small>{esc(x[2])}</small></li>' for x in cv.get('education') or [])
    now = ''.join(f'<li>{esc(n[0])}</li>' for n in (c.site.get('now') or [])[:5])
    links = ''.join(f'<li><a href="{esc(l[2])}" rel="me">{esc(l[0].replace(" (Twitter)", ""))}</a> <span class="muted">{esc(l[1])}</span></li>' for l in c.links)
    em = ','.join(str(x) for x in c.site.get('em') or [])
    st = c.site.get('status') or {}
    topics = ['A project', 'CREO', 'Podcast', 'Speaking / press', 'Just hello']
    chips = ''.join(f'<button class="chip" type="button" data-topic="{t}" aria-pressed="false">{t}</button>' for t in topics)
    body = f'''<div class="wrap">
<section class="ahero">
<img class="portrait" src="/media/about/amer-habib.jpg" alt="Amer Habib" width="300" height="375">
<div class="txt">
{f'<span class="status{"" if st.get("state") == "available" else " busy"}">● {esc(st.get("text"))}</span>' if st.get("text") else ""}
<h1>Hi, I’m Amer.</h1>
<div class="prose">{about}</div>
<div class="ctas" style="display:flex;flex-wrap:wrap;gap:12px"><a class="btn primary" href="#contact">Get in touch</a><a class="btn ghost" href="/cv/">CV</a><a class="btn ghost" href="/work/">Work</a></div>
</div>
</section>
</div>
<section class="band"><div class="wrap sec facts">
<div><h2>Experience</h2><ul>{exp}</ul></div>
<div><h2>Education</h2><ul>{edu}</ul></div>
<div><h2>Now</h2><ul>{now}</ul></div>
</div></section>
<div class="wrap">
<section id="contact" class="sec contact">
<div class="side"><h2>Say hello</h2><p>Projects, collaborations, podcast guests or just a hello. I reply within a few days.</p>
<ul><li>✉ <a href="#contact" data-em="{em}">email me</a></li>{links}</ul></div>
<form class="cform" data-api="/api/contact" novalidate>
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<label>Name *<input name="name" required autocomplete="name" placeholder="Your name"></label>
<label>Email *<input name="email" type="email" required autocomplete="email" placeholder="So I can reply"></label>
<fieldset class="full"><legend>What’s it about?</legend>{chips}</fieldset>
<input type="hidden" name="subject" id="c-subject">
<label class="full">Message *<textarea name="message" required placeholder="What’s on your mind?"></textarea></label>
<div class="full row"><button class="btn red" type="submit">Send message</button><p class="msg" role="status" aria-live="polite"></p></div>
<p class="full muted" style="margin:0;font-size:13px">Spam is filtered quietly on the server; no slider or puzzle.</p>
</form>
</section>
</div>'''
    return page(c, f'About | {NAME}', clip(text(c.site.get('about') or '') or c.bio), '/about/', body, 'about', extra_head=c.person_ld)


def work_index(c):
    cards = ''.join(f'<a class="card" href="/work/{w["slug"]}/">' + (f'<img class="cv" loading="lazy" src="/{esc(w["_cover"])}" alt="">' if w.get('_cover') else '')
                    + f'<span class="in"><b>{esc(w["name"])}</b><span class="ex">{esc(clip(w.get("brief") or "", 140))}</span><span class="meta">{esc(" · ".join(x for x in [w.get("year"), w.get("kind"), w.get("location")] if x))}</span></span></a>' for w in c.works)
    creo = text(c.site.get('creo') or '')
    creo = re.sub(r'\s*creo\.com\.bd\s*$', '', creo)
    apps = ''.join(
        f'<a class="app" href="{esc(p.get("url") or "#")}"><b>{esc(p["t"])}</b><span>{esc(p.get("sum") or "")}</span>'
        f'<i class="{esc(p.get("st"))}">● {esc(p.get("st"))}{" · " + esc(p["sub"]) if p.get("sub") else ""}</i></a>' for p in c.projects)
    body = f'''<div class="wrap">
<header class="pagehead"><span class="kicker">ARCHITECTURE · CREO · SOFTWARE</span><h1>Work</h1><p>Buildings and studies, the company I run, and the software I build on the side.</p></header>
<section style="padding:24px 0 48px"><h2 style="font-size:26px;margin-bottom:16px">Architecture</h2><div class="grid">{cards}</div></section>
<section style="padding-bottom:48px"><div class="creo" style="min-height:0"><b>CREO</b><p>{esc(creo)}</p><a href="https://creo.com.bd/">creo.com.bd ↗</a></div></section>
<section style="padding-bottom:72px"><h2 style="font-size:26px;margin-bottom:4px">Software</h2><div class="apps">{apps}</div></section>
</div>'''
    return page(c, f'Work | {NAME}', f'Architecture, CREO and software by {NAME}.', '/work/', body, 'work')


def work_page(c, w, imgs, cover, og):
    rows = ''.join(f'<tr><th>{k}</th><td>{esc(w.get(f))}</td></tr>' for k, f in
                   [('Year', 'year'), ('Kind', 'kind'), ('Role', 'role'), ('Location', 'location'), ('Credits', 'credits')] if w.get(f))
    gal = ''.join(f'<figure><img loading="lazy" src="/{esc(x["src"])}" alt="{esc(x.get("name"))}"><figcaption>{esc(x.get("name"))}</figcaption></figure>'
                  for x in imgs if x['src'] != cover)
    post = w.get('post') if w.get('post') in c.slugs else ''
    body = f'''<article>
<header class="ahead"><a class="back" href="/work/">← Work</a>
<p class="kicker acc" style="margin:18px 0 0">{esc(" · ".join(x for x in [w.get("kind"), w.get("year")] if x).upper())}</p>
<h1>{esc(w['name'])}</h1>
{f'<p style="font-size:19px;color:var(--ink-2);margin:0">{esc(w.get("brief"))}</p>' if w.get('brief') else ''}
</header>
{f'<img class="cover" src="/{esc(cover)}" alt="{esc(w["name"])}">' if cover else ''}
<div class="prose">{f'<table class="wkm">{rows}</table>' if rows else ''}{clean_body(w.get('html', ''), c.slugs)}
{f'<h2>Drawings and photos</h2><div class="gal">{gal}</div>' if gal else ''}</div>
</article>
<div class="afoot"><p class="muted" style="margin:0">{f'<a href="/blog/{post}/">Read the full post</a> · ' if post else ''}<a href="/desk/#work-{w['slug']}">open on the desk</a></p></div>'''
    return page(c, f"{w['name']} | {NAME}", clip(w.get('brief') or text(w.get('html')) or w['name']), f"/work/{w['slug']}/", body, 'work', og, 'article')


def cv_page(c):
    cv = c.site['cv']

    def sec(h, rows):
        return f'<h2>{h}</h2><table class="cvt">' + ''.join(rows) + '</table>' if rows else ''
    row = lambda a, b, y: f'<tr><td>{a}{f"<small>{esc(b)}</small>" if b else ""}</td><td class="y">{esc(y)}</td></tr>'
    by = {p['slug']: p for p in c.posts}
    body = ('<div class="wrap" style="max-width:800px;padding-bottom:72px"><header class="pagehead"><span class="kicker">CV</span><h1>Amer Abdal Habib</h1>'
            f'<p>{esc(cv.get("summary"))}</p><p style="margin-top:16px"><a class="btn ghost" href="javascript:print()">Print or save as PDF</a></p></header><div class="cvp">'
            + sec('Experience', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('experience') or []])
            + sec('Education', [row(f'<b>{esc(x[0])}</b>', x[1], x[2]) for x in cv.get('education') or []])
            + sec('Selected work', [row(f'<a href="/work/{w["slug"]}/"><b>{esc(w["name"])}</b></a>', ' · '.join(x for x in [w.get('kind'), w.get('location')] if x), w.get('year') or '') for w in c.works])
            + sec('Software', [row(f'<a href="{esc(p["url"])}"><b>{esc(p["t"])}</b></a>' if p.get('url') else f'<b>{esc(p["t"])}</b>', p.get('sum') or '', p.get('st') or '') for p in c.projects])
            + sec('Writing and talks', [row(f'<a href="/blog/{s}/"><b>{esc(by[s]["_title"])}</b></a>', '', mon_year(by[s]['date'])) for s in cv.get('writing') or [] if s in by])
            + '</div><p style="margin-top:28px"><a href="/about/#contact">Get in touch</a></p></div>')
    return page(c, f'CV | {NAME}', clip(cv.get('summary') or f'CV of {NAME}'), '/cv/', body, 'about')


def write(path, s):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(s)


def main():
    blog = load_js('content/blog.js', 'window.IMPORTED')
    site = load_js('content/site.js', 'window.SITE')
    c = Ctx()
    c.site = site
    allposts = sorted(blog.get('posts', []), key=lambda p: p.get('date', ''), reverse=True)
    # Type = Podcast (or Video) with a YouTube link in "Media link" -> an episode at /podcast/<slug>/
    for p in allposts:
        p['_yt'] = yt_id(p.get('media')) if (p.get('type') or 'Post') in ('Podcast', 'Video') else None
    c.episodes = [p for p in allposts if p['_yt']]
    c.posts = [p for p in allposts if not p['_yt']]
    c.slugs = {p['slug'] for p in allposts}
    c.links = site.get('links') or []
    c.projects = site.get('projects') or []
    c.podcast = site.get('podcast') or {}
    c.bio = (site.get('cv') or {}).get('summary') or 'Architect, designer and entrepreneur in Dhaka.'
    c.person_ld = '<script type="application/ld+json">' + json.dumps({
        '@context': 'https://schema.org', '@type': 'Person', 'name': NAME, 'alternateName': 'Amer Abdal Habib', 'url': SITE + '/',
        'image': SITE + '/media/about/amer-habib.jpg', 'jobTitle': 'Architect, designer, entrepreneur',
        'sameAs': [l[2] for l in c.links]}, ensure_ascii=False) + '</script>\n'
    counts = {}
    for p in c.posts:
        for t in p.get('tags') or []:
            counts[t] = counts.get(t, 0) + 1
    c.tag_counts = sorted(counts.items(), key=lambda x: -x[1])

    # clear out pages of posts that no longer exist
    bdir = os.path.join(ROOT, 'blog')
    if os.path.isdir(bdir):
        for name in os.listdir(bdir):
            if os.path.isdir(os.path.join(bdir, name)) and name not in c.slugs:
                shutil.rmtree(os.path.join(bdir, name))
    if os.path.isdir(OG_DIR):
        for name in os.listdir(OG_DIR):
            if name.endswith('.jpg') and name[:-4] not in c.slugs and not name.startswith('work-'):
                os.remove(os.path.join(OG_DIR, name))

    pdir = os.path.join(ROOT, 'podcast')
    if os.path.isdir(pdir):
        for name in os.listdir(pdir):
            if os.path.isdir(os.path.join(pdir, name)) and name not in {e['slug'] for e in c.episodes}:
                shutil.rmtree(os.path.join(pdir, name))
        for p in c.episodes:  # an episode no longer lives under /blog/
            if os.path.isdir(os.path.join(bdir, p['slug'])):
                shutil.rmtree(os.path.join(bdir, p['slug']))

    for p in allposts:
        p['_title'] = html.unescape(p['title'])
        p['_body'] = clean_body(p.get('html', ''), c.slugs)
        p['_desc'] = clip(text(p.get('excerpt', '')) or text(p['_body']) or p['_title'])
        p['_og'] = og_image(p)
        p['_min'] = read_min(p['_body'])

    # works (case studies): covers first, the home page uses them
    folio = site.get('portfolio') or []
    is_img = lambda u: re.search(r'\.(jpe?g|png|webp|gif)(\?|$)', u or '', re.I)
    c.works = site.get('works') or []
    wdir = os.path.join(ROOT, 'work')
    wslugs = {w['slug'] for w in c.works}
    if os.path.isdir(wdir):
        for name in os.listdir(wdir):
            if os.path.isdir(os.path.join(wdir, name)) and name not in wslugs:
                shutil.rmtree(os.path.join(wdir, name))
    for w in c.works:
        imgs = [x for x in folio if x.get('project') == w['name'] and is_img(x.get('src'))]
        cover = w.get('cover') or next((x['src'] for x in imgs if x.get('type') != 'Moodboard'), imgs[0]['src'] if imgs else None)
        og = og_image({'slug': 'work-' + w['slug'], 'cover': cover}) if cover else None
        w['_cover'] = cover
        write(f'work/{w["slug"]}/index.html', work_page(c, w, imgs, cover, og))
    if c.works or c.projects:
        write('work/index.html', work_index(c))

    for i, p in enumerate(c.posts):
        write(f'blog/{p["slug"]}/index.html', article_page(c, i, p))
    write('blog/index.html', writing_page(c))
    write('index.html', home_page(c))
    write('podcast/index.html', podcast_page(c))
    for i, e in enumerate(c.episodes):
        write(f'podcast/{e["slug"]}/index.html', episode_page(c, i, e))
    write('about/index.html', about_page(c))
    if site.get('cv'):
        write('cv/index.html', cv_page(c))

    # search index
    idx = [{'t': p['_title'], 'k': 'Writing · ' + p['date'][:4] + (' · ' + ', '.join(p.get('tags') or []) if p.get('tags') else ''), 'x': p['_desc'], 'u': f'/blog/{p["slug"]}/'} for p in c.posts]
    idx += [{'t': e['_title'], 'k': 'Podcast · ' + e['date'][:4], 'x': e['_desc'], 'u': f'/podcast/{e["slug"]}/'} for e in c.episodes]
    idx += [{'t': w['name'], 'k': 'Work · ' + ' · '.join(x for x in [w.get('year'), w.get('kind')] if x), 'x': w.get('brief') or '', 'u': f'/work/{w["slug"]}/'} for w in c.works]
    idx += [{'t': p['t'], 'k': 'Software · ' + (p.get('st') or ''), 'x': p.get('sum') or '', 'u': p.get('url') or '/work/'} for p in c.projects]
    idx += [{'t': t, 'k': 'Page', 'x': x, 'u': u} for t, x, u in [('About and contact', 'bio, contact form, email', '/about/'), ('Podcast', 'episodes, subscribe', '/podcast/'),
                                                                 ('CV', 'experience, education', '/cv/'), ('The Desk', 'desktop, terminal, games', '/desk/')]]
    write('assets/search.json', json.dumps(idx, ensure_ascii=False, separators=(',', ':')))

    # sitemap
    today = (site.get('updated') or datetime.now(timezone.utc).strftime('%Y-%m-%d'))[:10]
    urls = [(SITE + '/', today), (SITE + '/blog/', c.posts[0]['date'][:10] if c.posts else today), (SITE + '/podcast/', today), (SITE + '/about/', today)]
    urls += [(f'{SITE}/blog/{p["slug"]}/', p['date'][:10]) for p in c.posts]
    urls += [(f'{SITE}/podcast/{e["slug"]}/', e['date'][:10]) for e in c.episodes]
    if site.get('cv'):
        urls.append((SITE + '/cv/', today))
    if os.path.exists(os.path.join(ROOT, 'apps', 'prayer', 'index.html')):
        urls.append((SITE + '/apps/prayer/', today))
    if c.works:
        urls += [(SITE + '/work/', today)] + [(f'{SITE}/work/{w["slug"]}/', today) for w in c.works]
    urls.append((SITE + '/desk/', today))
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write(''.join(f'<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in urls))
        f.write('</urlset>\n')

    # RSS
    def absolute(h):
        return re.sub(r'''(src|href)=(["'])/(?!/)''', r'\1=\2' + SITE + '/', h)
    rss = []
    for p in sorted(c.posts + c.episodes, key=lambda p: p['date'], reverse=True):
        dt = format_datetime(datetime.strptime(p['date'][:10], '%Y-%m-%d').replace(tzinfo=timezone.utc))
        u = f'{SITE}/{"podcast" if p.get("_yt") else "blog"}/{p["slug"]}/'
        rss.append(f'<item><title>{esc(p["_title"])}</title><link>{u}</link><guid>{u}</guid><pubDate>{dt}</pubDate>'
                   f'<description>{esc(p["_desc"])}</description><content:encoded><![CDATA[{absolute(p["_body"]).replace("]]>", "]]&gt;")}]]></content:encoded></item>')
    with open(os.path.join(ROOT, 'feed.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
                'xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
                f'<title>{NAME}</title><link>{SITE}/</link><description>{esc(site.get("tagline") or "")}</description><language>en</language>'
                f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>' + ''.join(rss) + '</channel></rss>\n')

    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(f'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /api/\nDisallow: /newsletter/\n\nSitemap: {SITE}/sitemap.xml\n')

    print('episodes: %d' % len(c.episodes))
    print('pages: home, %d posts, writing, podcast, about, %d works, cv, search index, sitemap (%d urls), feed, robots' % (len(c.posts), len(c.works), len(urls)))


if __name__ == '__main__':
    main()
