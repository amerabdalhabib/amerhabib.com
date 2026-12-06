# amerhabib.com

Personal site of Amer Abdal Habib, built as a desktop OS: folders, Finder-style windows, a file tree / mind map,
search, a terminal, world clocks, and Spotify + YouTube apps. The layout adapts to macOS, Windows/Linux and phones.

Content is written in Notion and synced into plain files here; GitHub Pages serves the repo as is (no build step on
the server).

## What's where

```
index.html                 the desktop (single file: markup, styles, scripts)
content/site.js            settings, links, projects, now.log, about, CREO, portfolio, works   (generated)
content/blog.js            blog posts with their HTML                                          (generated)
content/sync-state.json    what was last synced from Notion                                    (generated)

blog/<slug>/index.html     readable page per post, with link previews                          (generated)
blog/index.html            list of posts                                                       (generated)
work/<slug>/index.html     case-study page per project                                         (generated)
work/index.html            list of case studies                                                (generated)
cv/index.html              printable CV                                                        (generated)
sitemap.xml, feed.xml, robots.txt                                                              (generated)

assets/icons/              logo, favicons, touch icon, CREO icon
assets/og/                 link-preview images: home card + one per post/project               (generated, except home.png)
media/blog/<slug>/         images for each post
media/about/               portrait
media/videos/, trash/      videos, loose notes
books/                     the bookshelf reads .epub files from here (only books you may share)

scripts/notion_sync.py     Notion dump -> content/*.js and media/, then runs build_pages.py
scripts/build_pages.py     content/*.js -> blog/, work/, previews, sitemap, RSS
scripts/import-wp.mjs      one-off WordPress import (history)
docs/SYNC.md               the Notion sync procedure
```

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

After editing `content/*.js` by hand, regenerate the static pages:

```bash
python3 scripts/build_pages.py
```

## Deep links

Any window opens from the URL hash: `/#post-copper-house-ii`, `/#dir-blog`, `/#work-vertical-village-habitat`,
`/#about`. The Share button on posts and case studies hands out their `/blog/…` or `/work/…` page instead, so
link previews work.
