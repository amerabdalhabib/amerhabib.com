#!/usr/bin/env python3
"""Build the site's content files from a Notion dump.

scripts/notion_fetch.py (GitHub Actions, hourly) or Claude (Notion connector) writes the raw rows and any
changed page bodies to a dump JSON, then runs:

    python3 scripts/notion_sync.py stale  dump.json   # which bodies need fetching
    python3 scripts/notion_sync.py build  dump.json   # write content/*.js, media

Nothing here talks to Notion. The dump format is documented in docs/SYNC.md.
Outputs:
    content/site.js        window.SITE   (settings, links, projects, now, about, creo, portfolio, works)
    content/blog.js        window.IMPORTED (posts with html)
    content/sync-state.json  last-edited times + source markdown per page
    media/...              images copied out of Notion (Notion links expire after an hour)
"""
import hashlib, html, json, os, re, sys, urllib.request, urllib.parse
from datetime import datetime, timezone
from markdown_it import MarkdownIt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://amerabdalhabib.github.io/amerhabib.com/'
SITE_HOSTS = (BASE, 'https://amerhabib.com/', 'https://www.amerhabib.com/')
STATE_F = os.path.join(ROOT, 'content', 'sync-state.json')
md = MarkdownIt('commonmark', {'html': True, 'linkify': False, 'typographer': False}).enable(['table', 'strikethrough'])
warnings = []


def warn(msg):
    warnings.append(msg)


def load_js(path, var):
    if not os.path.exists(path):
        return None
    s = open(path, encoding='utf-8').read()
    i = s.index(var + '=') + len(var) + 1
    return json.loads(s[i:].strip().rstrip(';'))


def write_js(path, var, obj):
    with open(path, 'w', encoding='utf-8') as f:
        f.write('window.%s=%s;\n' % (var, json.dumps(obj, ensure_ascii=False, separators=(',', ':'))))


def slugify(t):
    t = re.sub(r'[‘’\'"]', '', t.lower())
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')[:80] or 'post'


def yes(v):
    return v in ('__YES__', True, 'true', 1)


def tags_of(v):
    if isinstance(v, list):
        return v
    try:
        return json.loads(v or '[]')
    except Exception:
        return []


def local_url(u):
    """Site-hosted URLs become relative paths so they follow the domain."""
    if not u:
        return u
    for h in SITE_HOSTS:
        if u.startswith(h):
            return u[len(h):]
    return u


def is_notion_file(u):
    return bool(u) and (u.startswith('notion-file-block://') or 'prod-files-secure' in u or 'file.notion.so' in u
                        or 'secure.notion-static.com' in u or 's3.us-west-2.amazonaws.com' in u)


def fetch_file(url, dest_dir, files):
    """Copy a Notion-hosted file into media/. Returns the relative path or None."""
    src = files.get(url, url)
    if src.startswith('notion-file-block://'):
        warn('no download link for %s (fetch the page with include_file_urls)' % url)
        return None
    key = hashlib.sha1(url.split('?')[0].encode()).hexdigest()[:10]
    ext = os.path.splitext(urllib.parse.urlparse(src).path)[1].lower() or '.jpg'
    if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.svg', '.pdf', '.glb', '.gltf', '.obj', '.stl', '.mp4'):
        ext = '.jpg'
    rel = '%s/n-%s%s' % (dest_dir, key, ext)
    path = os.path.join(ROOT, rel)
    if os.path.exists(path):
        return rel
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'amerhabib-sync'}), timeout=60) as r:
            data = r.read()
        open(path, 'wb').write(data)
        return rel
    except Exception as e:
        warn('could not download %s: %s' % (src[:80], e))
        return None


YT = re.compile(r'(?:youtube\.com/(?:watch\?v=|embed/)|youtu\.be/)([\w-]{11})')
VIMEO = re.compile(r'vimeo\.com/(?:video/)?(\d+)')


def embed_html(src, cap=''):
    m = YT.search(src)
    if m:
        return '<iframe src="https://www.youtube.com/embed/%s" loading="lazy" allowfullscreen title="%s"></iframe>' % (m.group(1), html.escape(cap or 'Video'))
    m = VIMEO.search(src)
    if m:
        return '<iframe src="https://player.vimeo.com/video/%s" loading="lazy" allowfullscreen title="%s"></iframe>' % (m.group(1), html.escape(cap or 'Video'))
    if 'open.spotify.com' in src:
        return '<iframe src="%s" loading="lazy" allow="encrypted-media" title="Spotify"></iframe>' % html.escape(src.replace('open.spotify.com/', 'open.spotify.com/embed/'))
    return '<p><a href="%s">%s</a></p>' % (html.escape(src), html.escape(cap or src))


WP_LINK = re.compile(r'''<a\b[^>]*href=["']https?://[a-z0-9-]+\.wordpress\.com[^"']*["'][^>]*>(.*?)</a>''', re.S | re.I)


def strip_wp(h):
    'Old WordPress links are dead: keep the words, drop the link.'
    h = re.sub(r'https?://oldbangalisoul\.wordpress\.com/page/5/studiomumbai\.com', 'https://studiomumbai.com', h or '')
    return WP_LINK.sub(r'\1', h)


def notion_md_to_html(text, media_dir, files, images):
    return strip_wp(_md_to_html(text, media_dir, files, images))


def _md_to_html(text, media_dir, files, images):
    """Convert Notion-flavoured markdown (as returned by the connector) to clean HTML."""
    t = text or ''
    t = re.sub(r'<empty-block\s*/>|<p\s*/>', '', t)
    t = re.sub(r'<(?:page|database|folder)\b[^>]*>.*?</(?:page|database|folder)>', '', t, flags=re.S)
    t = re.sub(r'<table-of-contents[^>]*/>', '', t)
    t = re.sub(r'<mention[^>]*>(.*?)</mention>', r'\1', t, flags=re.S)
    t = re.sub(r'<mention[^>]*/>', '', t)
    t = re.sub(r'<date start="([^"]+)"[^>]*/>', r'\1', t)
    t = re.sub(r'<span[^>]*>(.*?)</span>', r'\1', t, flags=re.S)
    t = re.sub(r'<image source="([^"]+)"[^>]*>(.*?)</image>', lambda m: '![%s](%s)' % (m.group(2).strip(), m.group(1)), t, flags=re.S)
    t = re.sub(r'<(?:embed|video|bookmark|audio)\s+source="([^"]+)"[^>]*>(.*?)</(?:embed|video|bookmark|audio)>',
               lambda m: '\n\n' + embed_html(html.unescape(m.group(1)), m.group(2).strip()) + '\n\n', t, flags=re.S)
    t = re.sub(r'<(?:pdf|file)\s+source="([^"]+)"[^>]*>(.*?)</(?:pdf|file)>',
               lambda m: '[%s](%s)' % (m.group(2).strip() or 'File', m.group(1)), t, flags=re.S)
    t = re.sub(r'<callout[^>]*>', '\n\n<div class="callout">\n\n', t)
    t = t.replace('</callout>', '\n\n</div>\n\n')
    t = re.sub(r'<toggle[^>]*>', '\n\n<details>\n\n', t)
    t = t.replace('</toggle>', '\n\n</details>\n\n')
    t = re.sub(r'</?(?:columns|column|tabs|tab|synced-block|synced-block-reference)[^>]*>', '\n\n', t)
    t = re.sub(r'<(quote|li|h[1-4]|todo)\b[^>]*color="[^"]*"', r'<\1', t)
    t = re.sub(r'<quote>(.*?)</quote>', lambda m: '\n\n' + '\n'.join('> ' + l for l in m.group(1).strip().split('\n')) + '\n\n', t, flags=re.S)

    def img(m):
        cap, url = m.group(1).replace('\\|', '|'), m.group(2)
        if is_notion_file(url):
            rel = fetch_file(url, media_dir, files)
            if not rel:
                return ''
            url = rel
        url = local_url(url)
        images.append(url)
        return '![%s](%s)' % (cap, url)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', img, t)
    out = md.render(t)
    out = re.sub(r'<p>\s*(<iframe[^>]*></iframe>)\s*</p>', r'\1', out)
    out = re.sub(r'<p>(<img [^>]*>)</p>', r'<figure>\1</figure>', out)
    out = re.sub(r'<figure><img src="([^"]*)" alt="([^"]+)"\s*/?></figure>', r'<figure><img src="\1" alt="\2"><figcaption>\2</figcaption></figure>', out)
    out = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)
    return out.strip()


def plain(h, n=200):
    t = re.sub(r'<[^>]+>', ' ', h or '')
    t = re.sub(r'\s+', ' ', html.unescape(t)).strip()
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'


def enc(s):
    return [ord(c) for c in s][::-1]


def page_key(url):
    return re.sub(r'[^0-9a-f]', '', (url or '').split('?')[0].split('/')[-1].lower())[-32:]


def load_state():
    if os.path.exists(STATE_F):
        return json.load(open(STATE_F, encoding='utf-8'))
    return {'pages': {}}


SITE_KEY = 'amerhabib.com'


def on_site(r):
    """Published and, when the row has a Show on field, this site is ticked."""
    if not yes(r.get('Published')):
        return False
    if 'Show on' not in r:
        return True
    return SITE_KEY in tags_of(r.get('Show on'))


def is_digital(r):
    return 'Digital' in tags_of(r.get('Discipline'))


def stale(dump):
    state = load_state()['pages']
    need = []
    for kind in ('posts', 'projects', 'works'):
        for r in dump.get(kind, []):
            k = page_key(r['url'])
            if not on_site(r):
                continue
            le = r.get('Last edited') or r.get('le')
            if k not in state or state[k].get('le') != le:
                need.append(r['url'])
    return need


def is_draft(mdtext):
    """A body whose first line says DRAFT is never published (guards automatic syncs)."""
    first = next((l for l in (mdtext or '').splitlines() if l.strip() and not l.strip().startswith('<empty-block')), '')
    return bool(re.search(r'\bDRAFT\b', first))


def build(dump):
    state = load_state()
    pages = state.setdefault('pages', {})
    bodies = dump.get('bodies', {})  # notion url -> markdown
    files = dump.get('files', {})    # notion-file-block ref / url -> signed url
    old_blog = load_js(os.path.join(ROOT, 'content', 'blog.js'), 'window.IMPORTED') or {'posts': []}
    old_by_slug = {p['slug']: p for p in old_blog.get('posts', [])}

    def body_for(url, fallback_html=None):
        k = page_key(url)
        for u, b in bodies.items():
            if page_key(u) == k:
                return b, True
        return None, False

    # ---------- posts ----------
    posts, seen = [], set()
    rows = sorted(dump.get('posts', []), key=lambda r: (r.get('d') or r.get('date:Date:start') or ''), reverse=True)
    hidden = 0
    for r in rows:
        title = (r.get('Title') or '').strip()
        if not on_site(r):
            hidden += 1
            continue
        if not title:
            warn('a published post has no title, skipped (%s)' % r['url'])
            continue
        slug = slugify(r.get('Slug') or title)
        if slug in seen:
            warn('duplicate slug "%s" — renamed to %s-2' % (slug, slug))
            slug += '-2'
        seen.add(slug)
        date = (r.get('d') or r.get('date:Date:start') or '')[:10]
        if not date:
            date = datetime.now(timezone.utc).strftime('%Y-%m-%d')
            warn('"%s" has no date — used today' % title)
        k = page_key(r['url'])
        le = r.get('Last edited') or r.get('le')
        mdtext, fresh = body_for(r['url'])
        images = []
        if fresh and is_draft(mdtext):
            if slug in old_by_slug:  # already live: keep the live text until the draft note is gone
                op = old_by_slug[slug]
                h, images = op.get('html', ''), op.get('images', [])
                warn('"%s" starts with DRAFT in Notion: kept the live text' % title)
            else:
                warn('"%s" starts with DRAFT in Notion: not published yet' % title)
                continue
        elif fresh:
            h = notion_md_to_html(mdtext, 'media/blog/' + slug, files, images)
            pages[k] = {'kind': 'post', 'slug': slug, 'le': le}
        elif k in pages and pages[k].get('slug') in old_by_slug:
            op = old_by_slug[pages[k]['slug']]
            h, images = op.get('html', ''), op.get('images', [])
            if pages[k].get('le') != le and dump.get('accept_le'):
                pages[k]['le'] = le
            elif pages[k].get('le') != le:
                warn('"%s" changed in Notion but its body was not fetched — kept the old text' % title)
        elif slug in old_by_slug:
            op = old_by_slug[slug]
            h, images = op.get('html', ''), op.get('images', [])
            pages[k] = {'kind': 'post', 'slug': slug, 'le': le}
        else:
            warn('new post "%s" has no body in the dump — fetch it and run again' % title)
            continue
        cover = r.get('Cover') or (r.get('cover') or '')
        if is_notion_file(cover):
            cover = fetch_file(cover, 'media/blog/' + slug, files) or ''
        cover = local_url(cover) or (images[0] if images else None)
        if cover and cover in images and len(images) > 1 and images[0] == cover:
            pass
        excerpt = (r.get('Excerpt') or '').strip() or plain(h)
        posts.append({'slug': slug, 'title': title, 'date': date + 'T00:00:00', 'link': '', 'excerpt': excerpt,
                      'cover': cover or None, 'images': images, 'html': h, 'tags': tags_of(r.get('Tags')),
                      'featured': yes(r.get('Featured')), 'type': (r.get('Type') or 'Post'),
                      'media': r.get('Media link') or '', 'duration': r.get('Duration') or '',
                      'episode': r.get('Episode'), 'newsletter': yes(r.get('Newsletter'))})

    # ---------- simple pages ----------
    def page_html(key, sub):
        text = dump.get(key)
        if text is None:
            return (old_site or {}).get(sub)
        return notion_md_to_html(text, 'media/pages', files, [])

    old_site = load_js(os.path.join(ROOT, 'content', 'site.js'), 'window.SITE') or {}
    about = page_html('about_md', 'about')
    creo = page_html('creo_md', 'creo')

    # ---------- projects ----------
    projects = []
    proj_rows = dump.get('projects', []) + [r for r in dump.get('works', []) if is_digital(r)]
    for r in sorted(proj_rows, key=lambda r: (r.get('Order') is None, r.get('Order') or 0)):
        if not on_site(r):
            continue
        name = (r.get('Name') or '').strip()
        slug = slugify(r.get('Slug') or name)
        k = page_key(r['url'])
        mdtext, fresh = body_for(r['url'])
        oldp = next((p for p in old_site.get('projects', []) if p['n'] == slug), None)
        if fresh:
            b = notion_md_to_html(mdtext, 'media/projects/' + slug, files, [])
        elif oldp:
            b = oldp['b']
        else:
            b = '<p>%s</p>' % html.escape(r.get('Summary') or r.get('Brief') or '')
        shot = r.get('Screenshot') or ''
        if is_notion_file(shot):
            shot = fetch_file(shot, 'media/projects/' + slug, files) or ''
        pages[k] = {'kind': 'project', 'slug': slug, 'le': r.get('Last edited') or r.get('le')}
        projects.append({'id': 'proj-' + slug, 'n': slug, 'st': (r.get('Status') or 'Idea').lower(), 't': name,
                         'sub': r.get('Subdomain') or '', 'url': r.get('Link') or '', 'sum': r.get('Summary') or r.get('Brief') or '',
                         'role': r.get('Role') or '',
                         'shot': local_url(shot) or None, 'b': b})

    # ---------- works (case studies) ----------
    works = []
    for r in sorted([r for r in dump.get('works', []) if not is_digital(r)], key=lambda r: (r.get('Order') is None, r.get('Order') or 0)):
        if not on_site(r):
            continue
        name = (r.get('Name') or '').strip()
        slug = slugify(r.get('Slug') or name)
        k = page_key(r['url'])
        mdtext, fresh = body_for(r['url'])
        oldw = next((w for w in old_site.get('works', []) if w['slug'] == slug), None)
        if fresh:
            b = notion_md_to_html(mdtext, 'media/works/' + slug, files, [])
        elif oldw:
            b = oldw['html']
        else:
            b = ''
            warn('work "%s" has no body in the dump: fetch it and run again' % name)
        cover = r.get('Cover') or ''
        if is_notion_file(cover):
            cover = fetch_file(cover, 'media/works/' + slug, files) or ''
        pages[k] = {'kind': 'work', 'slug': slug, 'le': r.get('Last edited') or r.get('le')}
        works.append({'slug': slug, 'name': name, 'year': r.get('Year') or '', 'kind': r.get('Kind') or '',
                      'role': r.get('Role') or '', 'location': r.get('Location') or '', 'credits': r.get('Credits') or '',
                      'brief': r.get('Brief') or '', 'cover': local_url(cover) or None, 'post': r.get('Post') or '', 'html': b,
                      'discipline': tags_of(r.get('Discipline')), 'unit': r.get('Unit') or '', 'status': r.get('Status') or '',
                      'client': r.get('Client') or '', 'area': r.get('Area') or '', 'sector': tags_of(r.get('Sector')),
                      'featured': SITE_KEY in tags_of(r.get('Featured on'))})
    work_names = {page_key(r['url']): (r.get('Name') or '').strip() for r in dump.get('works', [])}
    work_live = {page_key(r['url']) for r in dump.get('works', []) if on_site(r)}

    links = [[r.get('Label') or '', r.get('Handle') or '', r.get('Link') or '', r.get('Icon') or '•']
             for r in sorted(dump.get('links', []), key=lambda r: r.get('Order') or 0) if yes(r.get('Published')) and r.get('Link')]
    now = [[r.get('Item') or '', r.get('When') or '']
           for r in sorted(dump.get('now', []), key=lambda r: r.get('Order') or 0) if yes(r.get('Published'))]

    folio = []
    for r in sorted(dump.get('portfolio', []), key=lambda r: r.get('Order') or 0):
        if not yes(r.get('Published')):
            continue
        rel = tags_of(r.get('Work')) if r.get('Work') else []
        proj = next((work_names.get(page_key(u)) for u in rel if work_names.get(page_key(u))), None) or r.get('Project') or 'Untitled'
        if rel and not any(page_key(u) in work_live for u in rel):
            continue
        if not rel and proj in work_names.values() and proj not in {work_names[k] for k in work_live}:
            continue
        src = r.get('File link') or ''
        fl = tags_of(r.get('File')) if r.get('File') else []
        if fl:
            src = fl[0]
        if is_notion_file(src):
            src = fetch_file(src, 'media/portfolio/' + slugify(proj), files) or ''
        if not src:
            warn('portfolio item "%s" has no file' % r.get('Name'))
            continue
        folio.append({'project': proj, 'name': r.get('Name') or '', 'type': r.get('Type') or 'Photo',
                      'src': local_url(src), 'caption': r.get('Caption') or ''})

    st = {(r.get('Key') or '').strip().lower(): (r.get('Value') or '').strip() for r in dump.get('settings', [])}
    status = st.get('status', 'available').lower()
    if status not in ('available', 'busy', 'away'):
        warn('Status "%s" is not available/busy/away — used available' % status)
        status = 'available'
    sp = re.search(r'playlist/([A-Za-z0-9]+)', st.get('spotify playlist', ''))
    site = {
        'updated': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
        'status': {'state': status, 'text': st.get('status text', '')},
        'spotify': sp.group(1) if sp else None,
        'youtube': st.get('youtube channel') or None,
        'videos': [v.strip() for v in st.get('youtube videos', '').split('|') if v.strip()],
        'tagline': st.get('tagline') or None,
        'em': enc(st['contact email']) if st.get('contact email') else None,
        'wa': enc(st['whatsapp']) if st.get('whatsapp') else None,
        'links': links, 'projects': projects, 'now': now, 'about': about, 'creo': creo, 'portfolio': folio, 'works': works,
        'cv': old_site.get('cv'),  # edited in content/site.js, kept across syncs
        # podcast: episodes are Writing rows with Type = Podcast and a YouTube "Media link"
        'podcast': {k: v for k, v in {
            'name': st.get('podcast name'), 'tagline': st.get('podcast tagline'), 'blurb': st.get('podcast blurb'),
            'youtube': st.get('podcast youtube') or st.get('youtube channel'),
            'spotify': st.get('podcast spotify'), 'apple': st.get('podcast apple'), 'art': st.get('podcast art')}.items() if v},
    }
    # partial sync: sections missing from the dump keep their current values
    for key in ('links', 'now', 'portfolio'):
        if key not in dump and old_site.get(key) is not None:
            site[key] = old_site[key]
    if 'settings' not in dump:
        for key in ('status', 'spotify', 'youtube', 'videos', 'tagline', 'em', 'wa', 'podcast'):
            if key in old_site:
                site[key] = old_site[key]
    if old_site.get('updated') and {k: v for k, v in site.items() if k != 'updated'} == {k: v for k, v in old_site.items() if k != 'updated'}:
        site['updated'] = old_site['updated']  # nothing changed: keep the date so a no-op sync leaves no diff
    write_js(os.path.join(ROOT, 'content', 'site.js'), 'SITE', site)
    before = {p['slug']: p for p in old_blog.get('posts', [])}
    if 'posts' in dump:  # partial sync without posts keeps the blog as it is
        after = {p['slug']: p for p in posts}
        added = [s for s in after if s not in before]
        removed = [s for s in before if s not in after]
        changed = [s for s in after if s in before and json.dumps(after[s], sort_keys=True) != json.dumps(before[s], sort_keys=True)]
        changes = ['+ added   ' + s for s in added] + ['~ changed ' + s for s in changed] + ['- removed ' + s for s in removed]
        old_blog['posts'] = posts
    else:
        posts = old_blog.get('posts', [])
    old_blog['about'] = {'title': 'About', 'html': about or (old_blog.get('about') or {}).get('html', ''), 'images': [], 'link': ''}
    write_js(os.path.join(ROOT, 'content', 'blog.js'), 'IMPORTED', old_blog)
    if load_state() != state:  # only stamp the time when something changed
        state['synced'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    json.dump(state, open(STATE_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    import build_pages  # crawlable post pages, sitemap, RSS (scripts/build_pages.py)
    build_pages.main()
    import newsletter  # newsletter/<slug>.json for posts ticked Newsletter (sent from /admin)
    print('newsletter issues:', newsletter.build(posts))

    print('posts %d published, %d hidden · projects %d · links %d · now %d · portfolio %d · works %d' %
          (len(posts), hidden, len(projects), len(links), len(now), len(folio), len(works)))
    if 'posts' in dump:
        print('changes since last sync:' if changes else 'changes since last sync: none')
        for line in changes:
            print('  ' + line)
    for w in warnings:
        print('WARN', w)


if __name__ == '__main__':
    cmd, f = sys.argv[1], sys.argv[2]
    dump = json.load(open(f, encoding='utf-8'))
    if cmd == 'stale':
        print('\n'.join(stale(dump)) or '(none)')
    elif cmd == 'build':
        build(dump)
