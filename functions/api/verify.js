// Step 2 of sign-up: check the 6-digit code, mark the address active, send a short welcome.
import { json, validEmail, now, db, limited, SITE } from '../../lib/news.js';
import { sendMail, shell, unsubHeaders } from '../../lib/mail.js';
import { codesTable, codeHash } from '../../lib/codes.js';

const MAX_TRIES = 5;

export async function onRequestPost({ request, env, waitUntil }) {
  let b = {};
  try { b = await request.json(); } catch (_) { return json({ message: 'Bad request.' }, 400); }
  const email = String(b.email || '').trim().toLowerCase();
  const code = String(b.code || '').replace(/\D/g, '');
  if (!validEmail(email) || code.length !== 6) return json({ message: 'Enter the 6-digit code from the email.' }, 400);
  if (await limited(env, request, 'verify', 30)) return json({ message: 'Too many tries. Please wait a bit.' }, 429);

  const D = await db(env); await codesTable(D);
  const c = await D.prepare('SELECT hash, expires, tries FROM codes WHERE email = ?').bind(email).first();
  if (!c) return json({ message: 'No code found for that email. Ask for a new one.' }, 400);
  if (c.expires < Date.now()) return json({ message: 'That code has expired. Ask for a new one.', expired: true }, 400);
  if (c.tries >= MAX_TRIES) return json({ message: 'Too many wrong codes. Ask for a new one.', expired: true }, 429);
  if (c.hash !== await codeHash(env, email, code)) {
    await D.prepare('UPDATE codes SET tries = tries + 1 WHERE email = ?').bind(email).run();
    const left = MAX_TRIES - c.tries - 1;
    return json({ message: left > 0 ? `That code isn’t right. ${left} ${left === 1 ? 'try' : 'tries'} left.` : 'Too many wrong codes. Ask for a new one.', expired: left <= 0 }, 400);
  }
  await D.prepare('DELETE FROM codes WHERE email = ?').bind(email).run();
  const row = await D.prepare('SELECT status, token FROM subscribers WHERE email = ?').bind(email).first();
  if (!row) return json({ message: 'Something went wrong. Please sign up again.' }, 400);
  if (row.status !== 'active') {
    await D.prepare("UPDATE subscribers SET status = 'active', confirmed_at = ?, unsubscribed_at = NULL WHERE email = ?").bind(now(), email).run();
    const welcome = sendMail(env, {
      kind: 'welcome', to: email, headers: unsubHeaders(row.token),
      subject: 'You’re in: letters from Amer Habib',
      html: shell({
        pre: 'One email a month: what I built, what I read, one building worth seeing.',
        body: `<h1 style="margin:0 0 8px;font:700 26px/1.2 'Space Grotesk',Inter,Arial,sans-serif">Thanks for subscribing</h1>
<p style="margin:0 0 12px">You’ll get one email a month: what I built, what I read, and one building worth seeing. New podcast episodes come here first too.</p>
<p style="margin:0 0 12px">Recent writing is at <a class="acc" href="${SITE}/blog/" style="color:#c4231c">amerhabib.com/blog</a>. Reply to any letter and it comes straight to me.</p>
<p style="margin:0">Amer</p>`,
        foot: `You signed up on amerhabib.com. <a href="${SITE}/api/unsubscribe?t=${row.token}" style="color:#5e5d57">Unsubscribe</a> any time.`,
      }),
      text: `Thanks for subscribing.\n\nOne email a month: what I built, what I read, one building worth seeing. Recent writing: ${SITE}/blog/\n\nUnsubscribe: ${SITE}/api/unsubscribe?t=${row.token}`,
    }).catch(e => console.log('welcome send error', e.message));
    if (waitUntil) waitUntil(welcome); else await welcome;
  }
  return json({ ok: true, step: 'done', message: 'You’re subscribed. Thanks!' });
}
