-- D1 database "amerhabib-stats" (binding STATS_DB on the amerhabib-com Pages project).
-- Site statistics for every app. Written by functions/api/stats/collect.js,
-- read by functions/api/admin (the /admin/stats/ page).

-- One row per page view. Later beacons from the same page update it.
CREATE TABLE IF NOT EXISTS views (
  pv TEXT PRIMARY KEY,                -- random id of this page view
  site TEXT NOT NULL,                 -- amernews, site, prayer, chalan, family
  ts INTEGER NOT NULL,                -- start, ms since epoch
  seen INTEGER NOT NULL,              -- last sign of life, ms
  vid TEXT NOT NULL,                  -- visitor: anonymous daily hash, or hash of the id a reader agreed to
  sid TEXT NOT NULL,                  -- visit: 30 minutes without activity starts a new one
  known INTEGER NOT NULL DEFAULT 0,   -- 1 = the reader agreed to a visitor id (amer.news only)
  is_new INTEGER,                     -- known readers only: 1 = first visit
  entry INTEGER NOT NULL DEFAULT 0,   -- 1 = first page of the visit
  path TEXT, channel TEXT, ref TEXT,
  utm_source TEXT, utm_medium TEXT, utm_campaign TEXT,
  country TEXT, region TEXT, city TEXT, network TEXT,
  device TEXT, browser TEXT, os TEXT, screen TEXT, lang TEXT, theme TEXT,
  engaged INTEGER NOT NULL DEFAULT 0, -- ms in front of an active reader
  scroll INTEGER NOT NULL DEFAULT 0,  -- deepest point, percent
  ttfb INTEGER, lcp INTEGER, inp INTEGER, cls REAL
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS views_site ON views(site, ts);
CREATE INDEX IF NOT EXISTS views_vid ON views(vid, ts);

-- What people do on the page.
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  site TEXT NOT NULL,
  ts INTEGER NOT NULL,
  pv TEXT NOT NULL,
  vid TEXT NOT NULL,
  type TEXT NOT NULL,                 -- see TYPES in lib/stats.js
  item TEXT, title TEXT, source TEXT, -- for a story: short code, headline, publisher
  value REAL
);
CREATE INDEX IF NOT EXISTS events_site ON events(site, ts);

-- Clicks on amer.news/a/ links, written by the amernews-links Worker.
CREATE TABLE IF NOT EXISTS clicks (
  id INTEGER PRIMARY KEY,
  ts INTEGER NOT NULL,
  code TEXT NOT NULL,
  title TEXT, source TEXT,
  medium TEXT NOT NULL,               -- share, email-daily, email-weekly
  country TEXT, ref TEXT
);
CREATE INDEX IF NOT EXISTS clicks_ts ON clicks(ts);

-- Random daily salts for the anonymous hash. Deleted within two days, so old hashes can't be
-- traced back to an address.
CREATE TABLE IF NOT EXISTS salts (day TEXT PRIMARY KEY, salt TEXT NOT NULL) WITHOUT ROWID;
-- Rows accepted per day, to stay inside D1's free daily writes.
CREATE TABLE IF NOT EXISTS budget (day TEXT PRIMARY KEY, n INTEGER NOT NULL) WITHOUT ROWID;
