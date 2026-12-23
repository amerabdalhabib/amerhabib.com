#!/usr/bin/env python3
"""Read Notion with the public API and write the dump that notion_sync.py builds from.

Runs in GitHub Actions (.github/workflows/notion-sync.yml) with a read-only Notion
integration token in the NOTION_TOKEN secret. No Claude involved.

    NOTION_TOKEN=... python3 scripts/notion_fetch.py /tmp/sync/dump.json

It writes the same dump shape that docs/SYNC.md describes (rows per data source,
`bodies` for changed pages, `about_md` / `creo_md`), then you run
`notion_sync.py build` on it.
"""
import json, os, re, sys, time, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notion_sync  # noqa: E402

API = 'https://api.notion.com/v1/'
VERSION = '2026-03-11'
TOKEN = os.environ.get('NOTION_TOKEN', '')

SOURCES = {  # dump key -> Notion data source id (see docs/SYNC.md)
    'posts': '42deec2c-f1d3-816a-82e1-000baec105ba',
    'works': '42eeec2c-f1d3-810e-aa98-000b3b5c3f36',
    'portfolio': '42deec2c-f1d3-8115-9c12-000be132047e',
    'links': '42deec2c-f1d3-8192-adb0-000b78d6134f',
    'now': '42deec2c-f1d3-814c-90bd-000bfea2fe34',
    'settings': '42deec2c-f1d3-819c-8b1b-000b353a83e7',
}
PAGES = {'about_md': '42deec2cf1d3810087b2ee163033347b', 'creo_md': '42deec2cf1d3817e8534ed223cde9c9e'}
LIST_FILES = {'File'}  # file properties the build reads as a list; others are read as one URL


def call(method, path, body=None, tries=5):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        'Authorization': 'Bearer ' + TOKEN, 'Notion-Version': VERSION,
        'Content-Type': 'application/json', 'User-Agent': 'amerhabib-sync'})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(float(e.headers.get('Retry-After') or 2 ** i))
                continue
            raise SystemExit('Notion %s %s -> %s %s' % (method, path, e.code, e.read()[:300].decode('utf-8', 'replace')))


def page_url(pid):
    return 'https://www.notion.so/' + pid.replace('-', '')


def text(rich):
    return ''.join(t.get('plain_text', '') for t in rich or [])


def value(name, p):
    t = p.get('type')
    v = p.get(t)
    if t in ('title', 'rich_text'):
        return text(v)
    if t == 'checkbox':
        return '__YES__' if v else '__NO__'
    if t in ('select', 'status'):
        return v and v.get('name')
    if t == 'multi_select':
        return [o['name'] for o in v or []]
    if t in ('number', 'url', 'email', 'phone_number', 'created_time', 'last_edited_time'):
        return v
    if t == 'relation':
        return [page_url(r['id']) for r in v or []]
    if t == 'files':
        urls = [(f.get('file') or f.get('external') or {}).get('url') for f in v or []]
        urls = [u for u in urls if u]
        return urls if name in LIST_FILES else (urls[0] if urls else '')
    if t == 'formula':
        return v and v.get(v.get('type'))
    if t == 'unique_id':
        return v and v.get('number')
    if t in ('people', 'created_by', 'last_edited_by'):
        return None
    if t == 'rollup':
        return v and v.get(v.get('type'))
    return None


def row(page):
    r = {'url': page_url(page['id']), 'le': page['last_edited_time']}
    for name, p in page['properties'].items():
        if p.get('type') == 'date':
            d = p.get('date') or {}
            r['date:%s:start' % name] = d.get('start')
            r['date:%s:end' % name] = d.get('end')
            if name == 'Date':
                r['d'] = d.get('start')
            continue
        r[name] = value(name, p)
    return r


def query(ds):
    rows, cursor = [], None
    while True:
        body = {'page_size': 100}
        if cursor:
            body['start_cursor'] = cursor
        res = call('POST', 'data_sources/%s/query' % ds, body)
        rows += [row(p) for p in res['results'] if not p.get('in_trash') and not p.get('archived')]
        if not res.get('has_more'):
            return rows
        cursor = res['next_cursor']


EMBED_TYPES = ('embed', 'video', 'bookmark', 'link_preview', 'audio', 'pdf', 'file')


def block_source(bid):
    try:
        b = call('GET', 'blocks/' + bid, tries=3)
    except SystemExit:
        return None
    v = b.get(b.get('type')) or {}
    return v.get('url') or (v.get('external') or {}).get('url') or (v.get('file') or {}).get('url'), text(v.get('caption'))


def markdown(pid):
    res = call('GET', 'pages/%s/markdown' % pid)
    md = res.get('markdown') or ''
    # same tag shape as the Notion connector, which notion_sync.py was written for
    md = re.sub(r'<(file|pdf|video|audio)\s+src=', r'<\1 source=', md)

    def unknown(m):
        tag = m.group(0)
        ids = re.findall(r'[0-9a-f]{32}|[0-9a-f-]{36}', tag)
        if not ids:
            return ''
        src = block_source(ids[-1])
        if not src or not src[0]:
            return ''
        return '\n\n<embed source="%s">%s</embed>\n\n' % (src[0], src[1] or '')
    md = re.sub(r'<unknown\b[^>]*/>', unknown, md)
    if res.get('truncated'):
        print('WARN page %s is too long for one read; the end is missing' % pid)
    return md


def main(out):
    if not TOKEN:
        raise SystemExit('NOTION_TOKEN is not set')
    dump = {k: query(ds) for k, ds in SOURCES.items()}
    dump['bodies'] = {}
    for url in notion_sync.stale(dump):
        dump['bodies'][url] = markdown(notion_sync.page_key(url))
    for key, pid in PAGES.items():
        dump[key] = markdown(pid)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump(dump, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('rows: ' + ', '.join('%s %d' % (k, len(dump[k])) for k in SOURCES) + ' · bodies fetched %d' % len(dump['bodies']))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/tmp/sync/dump.json')
