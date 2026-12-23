# Notion → site sync

Content is edited in Notion (page **amerhabib.com — site**). A GitHub Action
(`.github/workflows/notion-sync.yml`) reads it every hour at :17 with a **read-only** Notion integration,
rebuilds the content files, and pushes to main only when something changed; Cloudflare Pages then deploys.
To sync right away: GitHub → Actions → **Sync from Notion** → **Run workflow**.
Claude can still run the same steps by hand with its Notion connector (steps below).

### One-time setup (Amer)

1. notion.so/profile/integrations → **New integration** → type Internal, name "amerhabib.com sync",
   workspace = yours. Under **Capabilities** tick only **Read content** (no update, no insert, no comments,
   no user info). Save and copy the **Internal Integration Secret**.
2. In Notion, open **amerhabib.com — site** and **Works & Writing — shared** → `•••` → **Connections** →
   add "amerhabib.com sync". The pages under them (databases, About, CREO) inherit access.
   Don't connect the Brain dump or anything else.
3. GitHub → amerabdalhabib/amerhabib.com → Settings → Secrets and variables → Actions →
   **New repository secret**: name `NOTION_TOKEN`, value = the secret from step 1.
4. Actions → **Sync from Notion** → **Run workflow** to test. Until the secret exists, each run stops
   at the first step without changing anything.

### What the Action guards against

- A post whose body's first line contains **DRAFT** is never published (a live post keeps its live text).
- A run that finds no changes leaves no commit (the "updated" date and sync time only move when content does).
- Notion is only read, never written.

**For Amer:** the plain-language guide (add, edit, archive, delete, podcasts, brain dump) is the Notion page
**How to edit the site** (`43feec2cf1d38190ab0ed672b238c707`) under amerhabib.com — site. Say "sync the site" to publish changes.

## Notion sources

Works, Work files and Writing are **shared with creo.com.bd** and live on the page
**Works & Writing — shared** (`430eec2cf1d38198a4ffec4d1e87268a`). This site only takes rows that are
**Published** and have **amerhabib.com** in **Show on**.

| What | Notion | Data source |
|---|---|---|
| Writing (posts + news) | Writing database; `Type` = Post or News; body = article | `collection://42deec2c-f1d3-816a-82e1-000baec105ba` |
| Works | Works database; one row per project; body = case study. `Discipline` = Digital → projects folder, anything else → portfolio/<discipline>/ | `collection://42eeec2c-f1d3-810e-aa98-000b3b5c3f36` |
| Work files | Work files database; one row per drawing/photo/model, linked to its Work | `collection://42deec2c-f1d3-8115-9c12-000be132047e` |
| Links | Links database | `collection://42deec2c-f1d3-8192-adb0-000b78d6134f` |
| Now (sticky note) | Now database | `collection://42deec2c-f1d3-814c-90bd-000bfea2fe34` |
| Settings | Settings database (Key/Value) | `collection://42deec2c-f1d3-819c-8b1b-000b353a83e7` |
| About | page `42deec2cf1d3810087b2ee163033347b` | |
| CREO | page `42deec2cf1d3817e8534ed223cde9c9e` | |
| Brain dump (never synced to the site) | Brain dump database, reviewed weekly by a scheduled Claude task | `collection://43feec2c-f1d3-8160-9e50-000b445616ed` |

Posts with **Featured** ticked are pinned to the top of the blog.
Writing `Type` is Post, News, Podcast or Video. Podcasts and videos set **Media link** (a YouTube link),
**Duration** and **Episode**; the page body is the show notes. A Podcast/Video row with a YouTube Media link becomes an
episode page at `/podcast/<slug>/` (not under /blog/): click-to-load player, lines starting with a timestamp (`12:34 Topic`)
become chapters that seek the video, and anything under a "Transcript" heading folds at the bottom.
Podcast settings (Settings Key/Value): `podcast name`, `podcast tagline`, `podcast blurb`, `podcast youtube`, `podcast spotify`, `podcast apple`, `podcast art`.
Rows with **Newsletter** ticked become issues in `newsletter/` on the next sync; Amer sends them from `/admin`. Works with amerhabib.com in **Featured on** are highlighted.
Notion's plan allows SQL on one data source per query, so query each source separately.

## Steps (same for a manual or scheduled run)

1. **Read rows** with SQL (one query per data source):
   - Writing → `posts`: `url, Title, Slug, Published, "date:Date:start" AS d, Tags, Excerpt, Cover, Featured, Type, "Show on", "Media link", Duration, Episode, Newsletter, "Last edited" AS le`
   - Works → `works`: `url, Name, Published, Slug, Year, Kind, Role, Location, Credits, Brief, Cover, Post, "Order", Discipline, Unit, "Show on", "Featured on", Status, Link, Subdomain, Screenshot, Client, Area, Sector, "Last edited" AS le`
   - Work files → `portfolio`; Links / Now / Settings: all columns.
2. **Write the dump** `/tmp/sync/dump.json` with keys `posts, works, links, now, settings, portfolio`
   (rows as returned) plus `bodies: {}`. Leave out a key to keep that section as it is on the site
   (partial sync). Add `"accept_le": true` when only properties changed, so unchanged bodies aren't refetched.
3. **Find changed pages**: `python3 scripts/notion_sync.py stale /tmp/sync/dump.json`.
   Fetch each listed page, put its `<content>` markdown in `bodies[url]`. The connector no longer
   returns signed file links, so Notion-hosted images are best synced by the Action
   (`scripts/notion_fetch.py` uses the API's page-markdown endpoint, which returns signed links). Fetch About and CREO only if edited; put them in
   `about_md` / `creo_md` (leave the keys out to keep the current text).
4. **Build**: `python3 scripts/notion_sync.py build /tmp/sync/dump.json`.
   It writes `content/site.js`, `content/blog.js`, `content/sync-state.json`, copies Notion-hosted
   images into `media/` (their Notion links expire after an hour, so this runs right after the fetch), and runs `scripts/build_pages.py` (per-post pages under `blog/`, preview
   images in `assets/og/`, `sitemap.xml`, `feed.xml`, `robots.txt`).
5. **Check** the report: every `WARN` line is either fixed or told to Amer. Spot-check the site
   (headless browser) for script errors; confirm post count matches Notion.
6. **Tidy in Notion, only if asked**: fill a missing Slug or Excerpt back into Notion so both sides match.
7. **Report and commit.** The build prints `changes since last sync:` with `+ added`, `~ changed` and
   `- removed` slugs. Show that list to Amer, then commit with it as the message. Push only when Amer has said to.

## Rules

- A post edited in Notion but not fetched keeps its old text (the build warns).
- **Archive** = untick Published (or remove amerhabib.com from Show on): gone from the site on the next sync, kept in Notion.
- **Delete** = archive and sync first, then trash the Notion page. A trashed row also disappears on the next sync.
- Slugs are permanent links (`#post-<slug>`); changing one breaks old links.
- Large files (3D models, big PDFs) go in the Portfolio **File link** column as a link, or in the repo's
  `portfolio/` folder, since Notion's free plan caps uploads at 5 MB.
