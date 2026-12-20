# amerhabib.com

Personal site of Amer Abdal Habib. The public site is a plain, fast set of static pages (home, writing, work, podcast,
about, CV) in a light and a dark theme, with an English/Bangla toggle for the site's own copy. The original desktop OS
(folders, Finder-style windows, mind map, terminal, world clocks, Spotify and YouTube) is kept whole at `/desk/`.

Content is written in Notion and synced into plain files here; Cloudflare Pages serves the repo as is (no build step on
the server). Pushing to `main` deploys; other branches get preview builds.

## What's where

```
index.html                 home                                                                 (generated)
writing/index.html         writing: featured, topics, archive by year                           (generated)
writing/<slug>/index.html  one article page per post (old /blog/<slug>/ addresses 301 here)      (generated)
work/index.html            case studies, CREO, software                                         (generated)
work/<slug>/index.html     one case-study page per work                                         (generated)
podcast/index.html         the podcast (coming-soon state until there are episodes)             (generated)
about/index.html           bio, experience, now, contact form                                   (generated)
cv/index.html              printable CV                                                         (generated)
404.html, amer-habib.vcf, sitemap.xml, feed.xml, robots.txt                                     (generated)

assets/site/site.css       design tokens (light + dark) and every style of the public site
assets/site/site.js        theme toggle, English/Bangla, phone menu, search, subscribe + contact forms
assets/site/search.json    what the header search looks through                                 (generated)
desk/index.html            the desktop OS (single file: markup, styles, scripts; not generated)

content/site.js            settings, links, projects, now.log, about, CREO, portfolio, works   (generated)
content/blog.js            blog posts with their HTML                                          (generated)
content/sync-state.json    what was last synced from Notion                                    (generated)

assets/icons/              logo, favicons, touch icon, CREO icon
assets/og/                 link-preview images: home card + one per post/project               (generated, except home.png)
media/blog/<slug>/         images for each post
media/about/               portrait
media/videos/, trash/      videos, loose notes
books/                     the bookshelf reads .epub files from here (only books you may share)

scripts/notion_sync.py     Notion dump -> content/*.js and media/, then runs build_pages.py
scripts/build_pages.py     content/*.js -> every public page, search index, previews, sitemap, RSS
scripts/import-wp.mjs      one-off WordPress import (history)
docs/SYNC.md               the Notion sync procedure
```

Theme: the first visit follows the device; the sun/moon button switches and remembers the choice (shared with the desk),
and the footer offers Light, Dark or Device. Bangla copy for the site's own words is written into each page (`data-bn`);
posts stay in English.

## Editing content

Everything lives in the Notion page **amerhabib.com — site**:

| Notion database | Shows up as |
|---|---|
| Posts | the blog folder and `/blog/` (tick **Published**; **Featured** pins to the top) |
| Projects | the project tiles in the projects folder and the "Working on" list in welcome.txt (**Screenshot**: an image link for the tile; empty = a generated card) |
| Works | a `case-study.txt` in each portfolio folder and `/work/` |
| Portfolio | the drawings, photos, 3D models and moodboards in each portfolio folder |
| Links, Now, Settings | links.url, the now.log sticky note, status / tagline / Spotify / YouTube |

The CV's experience, education and writing list live in `content/site.js` under `cv` (edit there; syncs keep it).
Selected work, software and post titles come from Works, Projects and Posts automatically.

Then ask Claude to sync: it follows [docs/SYNC.md](docs/SYNC.md), rebuilds the files and pushes.

## Pages only

After editing `content/*.js`, `assets/site/*` or `scripts/build_pages.py`, regenerate the static pages:

```bash
python3 scripts/build_pages.py
```

## Deep links

Old desktop links still work: `/#post-copper-house-ii` opens `/writing/copper-house-ii/`, `/#work-…` opens
`/work/…`, `/#about` and `/#contact` open `/about/`, and any other window id opens on the desk (`/desk/#map`).
