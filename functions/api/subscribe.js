// Step 1 of sign-up: email in, 6-digit code out (plus a one-click confirm link in the same email).
// Step 2 is /api/verify. The confirm link (/api/confirm) still works for people who open the mail elsewhere.
import { json, validEmail, token, now, db, limited, SITE, sha } from '../../lib/news.js';
import { sendMail, shell, mailer } from '../../lib/mail.js';
import { codesTable, codeHash } from '../../lib/codes.js';

const CODE_MIN = 10;            // code lifetime in minutes
const PER_EMAIL_HOUR = 3;       // codes per address per hour

export async function onRequestPost({ request, env }) {
  let b = {};
  try { b = await request.json(); } catch (_) { return json({ message: 'Bad request.' }, 400); }
  const email = String(b.email || '').trim().toLowerCase();
  if (b.website) return json({ ok: true, step: 'code', message: 'Check your inbox for a code.' });   // honeypot: pretend
  if (b.t && Date.now() - Number(b.t) < 2500) return json({ ok: true, step: 'code', message: 'Check your inbox for a code.' });
  if (!validEmail(email)) return json({ message: 'That email doesn’t look right.' }, 400);
  if (!mailer(env)) return json({ message: 'Sign-up is being set up. Please try again soon.' }, 503);
  if (await limited(env, request, 'sub', 8)) return json({ message: 'Too many tries. Please wait a bit.' }, 429);

  const D = await db(env); await codesTable(D);
  const row = await D.prepare('SELECT status, token FROM subscribers WHERE email = ?').bind(email).first();
  if (row && row.status === 'active') return json({ ok: true, step: 'done', message: 'You’re already subscribed. Thanks!' });

  const t = row ? row.token : token();
  const source = String(b.source || '').slice(0, 80);
  if (row) await D.prepare("UPDATE subscribers SET status = 'pending', source = ? WHERE email = ?").bind(source, email).run();
  else await D.prepare("INSERT INTO subscribers (email, status, token, source, created_at, ip) VALUES (?, 'pending', ?, ?, ?, ?)")
    .bind(email, t, source, now(), await sha(request.headers.get('cf-connecting-ip') || '')).run();

  // per-address limit, so nobody can flood someone's inbox with codes
  const c = await D.prepare('SELECT sent_count, window_start FROM codes WHERE email = ?').bind(email).first();
  const hourAgo = Date.now() - 3600e3;
  const inWindow = c && c.window_start > hourAgo;
  if (inWindow && c.sent_count >= PER_EMAIL_HOUR) return json({ message: 'We’ve sent a few codes already. Check your inbox (and spam), or try again in an hour.' }, 429);

  const code = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1000000).padStart(6, '0');
  await D.prepare(`INSERT INTO codes (email, hash, expires, tries, sent_count, window_start) VALUES (?, ?, ?, 0, 1, ?)
    ON CONFLICT(email) DO UPDATE SET hash = excluded.hash, expires = excluded.expires, tries = 0,
      sent_count = CASE WHEN codes.window_start > ? THEN codes.sent_count + 1 ELSE 1 END,
      window_start = CASE WHEN codes.window_start > ? THEN codes.window_start ELSE excluded.window_start END`)
    .bind(email, await codeHash(env, email, code), Date.now() + CODE_MIN * 60e3, Date.now(), hourAgo, hourAgo).run();

  const link = `${SITE}/api/confirm?t=${t}`;
  try {
    await sendMail(env, {
      kind: 'signup-code', to: email,
      subject: `${code} is your code for Amer Habib’s letters`,
      html: shell({
        pre: `Your code is ${code}. It works for ${CODE_MIN} minutes.`,
        body: `<h1 style="margin:0 0 8px;font:700 26px/1.2 'Space Grotesk',Inter,Arial,sans-serif">Your code</h1>
<p class="mut" style="margin:0 0 18px;color:#5e5d57">Type this on amerhabib.com to finish signing up for letters.</p>
<div class="box" style="background:#f6f5f1;border:1px solid #d6d4cc;border-radius:12px;padding:20px;text-align:center;font:600 40px/1 'JetBrains Mono',Menlo,monospace;letter-spacing:10px">${code}</div>
<p class="mut" style="margin:14px 0 0;font-size:13px;color:#5e5d57">It works for ${CODE_MIN} minutes. On another device? <a class="acc" href="${link}" style="color:#c4231c">Confirm with one click</a> instead.</p>`,
        foot: 'Didn’t ask for this? Ignore this email and you won’t hear from me.',
      }),
      text: `Your code: ${code}\n\nType it on amerhabib.com to finish signing up. It works for ${CODE_MIN} minutes.\nOr confirm with one click: ${link}\n\nDidn't ask for this? Ignore this email.`,
    });
  } catch (e) {
    console.log('subscribe send error', e.message);
    return json({ message: 'Couldn’t send the code just now. Please try again in a minute.' }, 502);
  }
  return json({ ok: true, step: 'code', message: `We sent a 6-digit code to ${email}.` });
}
