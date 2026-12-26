# Moving amerhabib.com to Cloudflare Pages

The site stays in this GitHub repo. Cloudflare Pages publishes every push, and also runs the
small server parts in `functions/`:

| Path | What it does |
|---|---|
| `POST /api/subscribe` | newsletter sign-up, emails a 6-digit code (double opt-in) |
| `POST /api/verify` | checks the code, confirms the subscriber, sends the welcome email |
| `GET /api/confirm?t=…` | confirms the address, then goes to `/?subscribed=1` |
| `GET/POST /api/unsubscribe?t=…` | unsubscribe page, plus one-click unsubscribe from mail apps |
| `POST /api/contact` | contact form: saves the message and emails it to you |
| `/api/admin/*` + `/admin/` | the admin: overview, stats, broadcast, family tree |
| `POST /api/stats/collect` | site statistics for amer.news and the apps (`lib/stats.js`, page script `assets/stats.js`), shown at `/admin/stats/` |

Subscribers and messages live in a Cloudflare D1 database (tables are created automatically on
first use). Email goes out through Oracle Email Delivery via n8n (docs/EMAIL.md). Until the steps below are done, the site keeps working
on GitHub Pages and the forms fall back to email/WhatsApp links.

## 1. Email
Email goes out through Oracle Email Delivery via n8n (free). See **docs/EMAIL.md** for the setup
and the sign-up code flow.

## 2. Create the Pages project
1. Cloudflare dashboard → **Workers & Pages → Create → Pages → Connect to Git** → pick
   `amerabdalhabib/amerhabib.com`, branch `main`.
2. Build settings: framework **None**, build command **empty**, build output directory **`/`**.
3. Deploy. You get a `*.pages.dev` address to check before switching the domain.

## 3. Database and settings (Pages project → Settings)
1. **Workers & Pages → D1 → Create database** named `amerhabib`.
2. Project → **Settings → Bindings → Add → D1 database**: variable name **`DB`**, database `amerhabib`.
3. **Settings → Variables and secrets** (Production):
   - `MAIL_WEBHOOK` and `MAIL_WEBHOOK_SECRET` (secret) — see docs/EMAIL.md
   - `FROM_EMAIL` — `Amer Habib <letters@amerhabib.com>`
   - `CONTACT_TO` — `hello@amerhabib.com`
   - `ADMIN_EMAIL` — the address you'll sign in to /admin with
   - `ACCESS_TEAM` and `ACCESS_AUD` — from step 4
4. Redeploy so the settings take effect.

More D1 bindings used by the admin: `PRAYER_DB` (`prayer`), `FAMILY_DB` (`family-tree`), `STATS_DB` (`amerhabib-stats`,
created from `docs/stats-schema.sql`), `NEWS_DB` (`amernews-newsletter`) and `CHALAN_DB` (`chalan-stats`).

## 4. Lock /admin with Cloudflare Access (free)
1. **Zero Trust → Access → Applications → Add → Self-hosted**.
2. Domain `amerhabib.com`, paths `/admin` and `/api/admin`. Policy: **Allow**, include **Emails** = your address.
3. Copy the **Application Audience (AUD) tag** → `ACCESS_AUD`. Your team domain
   (e.g. `amerhabib.cloudflareaccess.com`) → `ACCESS_TEAM`.

The admin API also checks the signed Access token itself, so a request that skips Access is refused.

## 5. Switch the domain
1. Pages project → **Custom domains → Set up** → `amerhabib.com` and `www.amerhabib.com`.
   Cloudflare replaces the GitHub DNS records.
2. Check the site, then in GitHub → Settings → Pages, unpublish the site so it isn't served twice.

## Sending a newsletter
1. In Notion (Writing), tick **Newsletter** on the post.
2. Ask Claude to sync. That builds `newsletter/<slug>.json`.
3. Open **amerhabib.com/admin** → Preview → **Send test to me** → **Send to N** (click twice to confirm).

Old WordPress links (`/2016/05/…/`) redirect to the new post pages through `_redirects`.
