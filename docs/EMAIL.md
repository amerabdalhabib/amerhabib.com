# Email on amerhabib.com

All site email goes out through **Oracle Email Delivery** (already set up for amerhabib.com, DKIM-signed)
via two n8n workflows on n8n.creo.com.bd. No paid email service is needed.

| Email | Sent by | How |
|---|---|---|
| Sign-up code (6 digits, 10 min) | `POST /api/subscribe` | Pages Function → n8n **Site Mailer** webhook → Oracle SMTP |
| Welcome email (after the code is confirmed) | `POST /api/verify` | same |
| Contact form → Amer | `POST /api/contact` | same |
| Newsletters | `/admin` → D1 `broadcasts` queue | n8n **Broadcast Sender** (every minute) → Oracle SMTP |

## Sign-up flow (double opt-in with a code)
1. Visitor enters an email. `/api/subscribe` saves them as `pending`, stores a hashed 6-digit code
   (table `codes`, 10 minutes, max 5 tries, max 3 codes per address per hour, 8 sign-ups per IP per hour)
   and emails the code. The email also has a one-click confirm link (`/api/confirm?t=…`) for people
   who open it on another device.
2. The form turns into a code box (`autocomplete=one-time-code`, so phones offer the code from the email).
   `/api/verify` checks it, marks the subscriber `active` and sends the welcome email.
3. Honeypot field and too-fast submits get a fake success, so bots learn nothing.

## Setup (one time)
1. In n8n, open **Site Mailer (amerhabib.com sign-up codes, welcome, contact)** and **publish/activate** it.
   Its production URL is `https://n8n.creo.com.bd/webhook/site-mail`.
2. Open its **Check request** node and copy the value of `SECRET`.
3. Cloudflare → Workers & Pages → **amerhabib-com** → Settings → Variables and secrets (Production):
   - `MAIL_WEBHOOK` = `https://n8n.creo.com.bd/webhook/site-mail`
   - `MAIL_WEBHOOK_SECRET` (type **Secret**) = the value from step 2
   - `FROM_EMAIL` = `Amer Habib <letters@amerhabib.com>`
   - optional `CODE_PEPPER` (Secret) = any long random string
4. Redeploy. Until `MAIL_WEBHOOK` is set, sign-up answers "being set up" (HTTP 503) instead of
   pretending to work.

`lib/mail.js` also supports Cloudflare Email Service (`CF_EMAIL_TOKEN` + `CF_ACCOUNT_ID`, Workers Paid)
and Resend (`RESEND_API_KEY`) if you ever switch; `MAIL_DRY=1` logs mail instead of sending.

## Deliverability findings (23 Dec 2026), not yet applied
DNS is read-only checked; nothing below has been changed.

**Good already**
- SPF includes Oracle (`rp.oracleemaildelivery.com` + regional) and Cloudflare routing; `~all`.
- Oracle DKIM `ah-bd-20241218._domainkey` is valid. Keep it.
- DMARC `p=quarantine` with reports to Cloudflare and MXToolbox.

**Recommended**
1. **Send as letters@, not noreply@.** Change the Broadcast Sender's From to
   `Amer Habib <letters@amerhabib.com>` with reply-to hello@. Replies are a positive signal to Gmail.
   (letters@ must be an approved sender in Oracle Email Delivery.)
2. **Drop the creo.com.bd and Brevo fallbacks** in Broadcast Sender, or set up Brevo DKIM first.
   Mail from noreply@creo.com.bd to amerhabib.com subscribers fails DMARC alignment, and Brevo has no
   DKIM for amerhabib.com, so with `p=quarantine` those fallback sends land in spam.
3. **Send text + HTML** (`emailFormat: both`) in Broadcast Sender, as Site Mailer already does.
4. **Unsubscribe**: every newsletter must carry the footer unsubscribe link (`/api/unsubscribe?t=…`).
   n8n's SMTP node can't add `List-Unsubscribe` headers, which Gmail and Yahoo want from bulk senders
   (over ~5,000 a day). At today's list size that's fine. If the list grows, switch broadcasts to an
   HTTP send API that accepts headers (Cloudflare Email Service or Resend); `lib/mail.js` already
   builds the RFC 8058 one-click headers.
5. **Remove stale DKIM records** (after confirming nothing sends with them): `mailpoet1._domainkey`,
   `mailpoet2._domainkey` (old WordPress MailPoet), `default._domainkey`, `mail._domainkey` (1024-bit, likely Sendinblue).
6. **Later, DMARC `p=reject`** once a month of DMARC reports shows only Oracle and Cloudflare passing.
7. Warm up: send the first big letter to engaged people first; keep complaint rate under 0.3%.

The prayer app admin (`functions/api/prayer-admin`) still calls Resend directly and has no key; move it
to `sendMail()` too when that app is next touched.
