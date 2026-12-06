# Notion → site sync

Content is edited in Notion (page **amerhabib.com — site**). Claude reads it with its Notion connector,
builds the content files here, and pushes. Notion is never connected to GitHub: no token, no Action.

## Notion sources

| What | Notion | Data source |
|---|---|---|
| Posts | Posts database (body = post) | `collection://42deec2c-f1d3-816a-82e1-000baec105ba` |
| Projects | Projects database (body = description) | `collection://42deec2c-f1d3-8115-9df7-000b3f75b0b7` |
| Portfolio | Portfolio database (one row per drawing/photo) | `collection://42deec2c-f1d3-8115-9c12-000be132047e` |
| Works | Works database (one row per project; body = case study) | `collection://42eeec2c-f1d3-810e-aa98-000b3b5c3f36` |
| Links | Links database | `collection://42deec2c-f1d3-8192-adb0-000b78d6134f` |
| Now (sticky note) | Now database | `collection://42deec2c-f1d3-814c-90bd-000bfea2fe34` |
| Settings | Settings database (Key/Value) | `collection://42deec2c-f1d3-819c-8b1b-000b353a83e7` |
| About | page `42deec2cf1d3810087b2ee163033347b` | |
| CREO | page `42deec2cf1d3817e8534ed223cde9c9e` | |

Only rows with **Published** ticked reach the site. Posts with **Featured** ticked are pinned to the top of the blog.

## Steps (same for a manual or scheduled run)

1. **Read rows** with SQL (one query per data source):
   - Posts: `url, Title, Slug, Published, "date:Date:start" AS d, Tags, Excerpt, Cover, Featured, "Last edited" AS le`
   - Projects: `url, Name, Published, Status, Slug, Link, Subdomain, Summary, Screenshot, "Order", "Last edited" AS le`
   - Works: `url, Name, Published, Slug, Year, Kind, Role, Location, Credits, Brief, Cover, Post, "Order", "Last edited" AS le`
   - Links / Now / Settings / Portfolio: all columns.
2. **Write the dump** `/tmp/sync/dump.json` with keys `posts, projects, works, links, now, settings, portfolio`
   (rows as returned) plus `bodies: {}`.
3. **Find changed pages**: `python3 scripts/notion_sync.py stale /tmp/sync/dump.json`.
   Fetch each listed page (`include_file_urls: true`), put its `<content>` markdown in
   `bodies[url]` and its `references` map in `files`. Fetch About and CREO only if edited; put them in
   `about_md` / `creo_md` (leave the keys out to keep the current text).
4. **Build**: `python3 scripts/notion_sync.py build /tmp/sync/dump.json`.
   It writes `content/site.js`, `content/blog.js`, `content/sync-state.json`, copies Notion-hosted
   images into `media/` (their Notion links expire after an hour, so this runs right after the fetch), and runs `scripts/build_pages.py` (per-post pages under `blog/`, preview
   images in `assets/og/`, `sitemap.xml`, `feed.xml`, `robots.txt`).
5. **Check** the report: every `WARN` line is either fixed or told to Amer. Spot-check the site
   (headless browser) for script errors; confirm post count matches Notion.
6. **Tidy in Notion, only if asked**: fill a missing Slug or Excerpt back into Notion so both sides match.
7. **Commit and push** with a message listing what changed (new/edited/hidden posts, settings).

## Rules

- A post edited in Notion but not fetched keeps its old text (the build warns).
- Unpublishing a row removes it from the site on the next sync; nothing is deleted from Notion.
- Slugs are permanent links (`#post-<slug>`); changing one breaks old links.
- Large files (3D models, big PDFs) go in the Portfolio **File link** column as a link, or in the repo's
  `portfolio/` folder, since Notion's free plan caps uploads at 5 MB.
