import { json, validEmail, token, now, db, limited, resend, mailShell, esc, SITE, sha } from '../../lib/news.js';

export async function onRequestPost({ request, env }) {
  let b = {};
  try { b = await request.json(); } catch (_) { return json({ message: 'Bad request.' }, 400); }
  const email = String(b.email || '').trim().toLowerCase();
  if (b.website) return json({ message: 'Thanks!' });                      // honeypot
  if (b.t && Date.now() - Number(b.t) < 2500) return json({ message: 'Thanks!' }); // filled in too fast
  if (!validEmail(email)) return json({ message: 'That email doesn’t look right.' }, 400);
  if (await limited(env, request, 'sub', 5)) return json({ message: 'Too many tries. Please wait a bit.' }, 429);

  const D = await db(env);
  const row = await D.prepare('SELECT status, token FROM subscribers WHERE email = ?').bind(email).first();
  if (row && row.status === 'active') return json({ message: 'You’re already subscribed. Thanks!' });
  const t = row ? row.token : token();
  if (row) await D.prepare("UPDATE subscribers SET status = 'pending', source = ? WHERE email = ?").bind(String(b.source || '').slice(0, 80), email).run();
  else await D.prepare("INSERT INTO subscribers (email, status, token, source, created_at, ip) VALUES (?, 'pending', ?, ?, ?, ?)")
    .bind(email, t, String(b.source || '').slice(0, 80), now(), await sha(request.headers.get('cf-connecting-ip') || '')).run();

  const link = `${SITE}/api/confirm?t=${t}`;
  try {
    await resend(env, '/emails', {
      from: env.FROM_EMAIL, to: [email], subject: 'Confirm your subscription to Amer Habib',
      html: mailShell(`<h1 style="font-size:20px;margin:6px 0 10px">One click to confirm</h1><p>Thanks for signing up for occasional letters from amerhabib.com: architecture, design, digital projects and the odd podcast.</p><p style="margin:22px 0"><a href="${link}" style="background:#141414;color:#fbfbf8;text-decoration:none;padding:11px 18px;border-radius:8px;display:inline-block">Confirm my email</a></p><p style="font-size:13px;color:#6b6b64">If you didn’t ask for this, ignore this email and you won’t hear from me.</p>`),
      text: `Confirm your subscription to amerhabib.com:\n${link}\n\nIf you didn't ask for this, ignore this email.`,
    });
  } catch (e) {
    return json({ message: 'Couldn’t send the confirmation email. Please try again later.' }, 502);
  }
  return json({ message: 'Almost done: check your inbox to confirm.' });
}
