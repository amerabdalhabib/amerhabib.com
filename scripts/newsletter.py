#!/usr/bin/env python3
"""Build newsletter issues from posts marked Newsletter in Notion.

Writes newsletter/<slug>.json ({slug, subject, date, html, text}) and newsletter/index.json.
The admin page (amerhabib.com/admin) previews and sends them; nothing is sent from here.
{{UNSUBSCRIBE}} in the html/text is replaced per subscriber when sending.
"""
import html as H, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://amerhabib.com'
OUT = os.path.join(ROOT, 'newsletter')
YT = re.compile(r'(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([\w-]{11})')


def absu(u):
    if not u or re.match(r'^(https?:|mailto:|#)', u):
        return u
    return SITE + '/' + u.lstrip('/')


def email_body(h):
    h = h or ''
    # embeds -> linked thumbnail
    def ifr(m):
        y = YT.search(m.group(0))
        if not y:
            return ''
        v = y.group(1)
        return ('<p><a href="https://youtu.be/%s"><img src="https://img.youtube.com/vi/%s/hqdefault.jpg" alt="Watch on YouTube" '
                'style="width:100%%;max-width:544px;border-radius:8px;display:block"></a></p>' % (v, v))
    h = re.sub(r'<iframe\b[^>]*>.*?</iframe>', ifr, h, flags=re.S)
    h = re.sub(r'(src|href)="([^"]+)"', lambda m: '%s="%s"' % (m.group(1), absu(m.group(2))), h)
    h = re.sub(r'<img\b', '<img style="max-width:100%;height:auto;border-radius:8px;display:block;margin:12px 0"', h)
    h = re.sub(r'<figcaption>', '<figcaption style="font-size:12px;color:#6b6b64;margin-top:-6px">', h)
    h = re.sub(r'<blockquote>', '<blockquote style="margin:14px 0;padding-left:14px;border-left:3px solid #dcdad2;color:#3a3a36">', h)
    h = re.sub(r'<h([1-6])\b[^>]*>', r'<h\1 style="font-size:18px;line-height:1.35;margin:22px 0 8px">', h)
    h = re.sub(r'<a\b(?![^>]*style=)', '<a style="color:#141414"', h)
    h = re.sub(r'<button\b[^>]*>(.*?)</button>', r'\1', h, flags=re.S)
    return h


def text_of(h):
    t = re.sub(r'<(br|/p|/h\d|/li|/blockquote)\s*/?>', '\n', h or '')
    t = re.sub(r'<[^>]+>', '', t)
    return re.sub(r'\n{3,}', '\n\n', H.unescape(t)).strip()


def build(posts):
    os.makedirs(OUT, exist_ok=True)
    index = []
    keep = set()
    for p in posts:
        if not p.get('newsletter'):
            continue
        slug, title = p['slug'], p['title']
        url = '%s/writing/%s/' % (SITE, slug)
        cover = absu(p.get('cover')) if p.get('cover') else ''
        kind = p.get('type') or 'Post'
        lead = '' if kind == 'Post' else '<p style="font-size:12px;color:#6b6b64;margin:0 0 4px;text-transform:uppercase;letter-spacing:.06em">%s</p>' % H.escape(kind)
        y = YT.search(p.get('media') or '')
        media = ('<p><a href="https://youtu.be/%s"><img src="https://img.youtube.com/vi/%s/hqdefault.jpg" alt="Play" style="width:100%%;border-radius:8px;display:block"></a></p>' % (y.group(1), y.group(1))) if y else ''
        inner = (lead + '<h1 style="font-size:24px;line-height:1.25;margin:4px 0 6px">%s</h1>' % H.escape(title) +
                 '<p style="font-size:13px;color:#6b6b64;margin:0 0 14px">%s</p>' % H.escape(p['date'][:10]) +
                 (media or ('<img src="%s" alt="" style="width:100%%;border-radius:8px;display:block;margin:0 0 14px">' % cover if cover else '')) +
                 email_body(p.get('html')) +
                 '<p style="margin:26px 0 6px"><a href="%s" style="background:#141414;color:#fbfbf8;text-decoration:none;padding:10px 16px;border-radius:8px;display:inline-block">Read on amerhabib.com</a></p>' % url)
        footer = ('You’re getting this because you subscribed at amerhabib.com. '
                  '<a href="{{UNSUBSCRIBE}}" style="color:#7a7a72">Unsubscribe</a>.')
        shell = open(os.path.join(ROOT, 'scripts', 'email_shell.html'), encoding='utf-8').read()
        doc = shell.replace('{{INNER}}', inner).replace('{{FOOTER}}', footer).replace('{{PREHEADER}}', H.escape(p.get('excerpt') or ''))
        issue = {'slug': slug, 'subject': title, 'date': p['date'][:10], 'url': url, 'html': doc,
                 'text': '%s\n\n%s\n\nRead it on amerhabib.com: %s\n\nUnsubscribe: {{UNSUBSCRIBE}}' % (title, text_of(p.get('html')), url)}
        json.dump(issue, open(os.path.join(OUT, slug + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        index.append({'slug': slug, 'subject': title, 'date': p['date'][:10]})
        keep.add(slug + '.json')
    for f in os.listdir(OUT):
        if f.endswith('.json') and f != 'index.json' and f not in keep:
            os.remove(os.path.join(OUT, f))
    index.sort(key=lambda i: i['date'], reverse=True)
    json.dump(index, open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(index)


if __name__ == '__main__':
    s = open(os.path.join(ROOT, 'content', 'blog.js'), encoding='utf-8').read()
    posts = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))['posts']
    print('issues:', build(posts))
