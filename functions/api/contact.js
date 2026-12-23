import { json, validEmail, now, db, limited, esc, sha } from '../../lib/news.js';
import { sendMail, shell } from '../../lib/mail.js';

export async function onRequestPost({ request, env }) {
  let b = {};
  try { b = await request.json(); } catch (_) { return json({ message: 'Bad request.' }, 400); }
  if (b.website) return json({ ok: true, message: 'Thanks!' });
  if (b.t && Date.now() - Number(b.t) < 2500) return json({ ok: true, message: 'Thanks!' });
  const name = String(b.name || '').trim().slice(0, 120), email = String(b.email || '').trim().slice(0, 254),
    subject = String(b.subject || '').trim().slice(0, 200), body = String(b.message || '').trim().slice(0, 8000);
  if (!name || !body) return json({ message: 'Please add your name and a message.' }, 400);
  if (!validEmail(email)) return json({ message: 'Please add an email I can reply to.' }, 400);
  if (await limited(env, request, 'contact', 5)) return json({ message: 'Too many messages. Please try again later.' }, 429);
  const D = await db(env);
  await D.prepare('INSERT INTO messages (at, name, email, subject, body, ip) VALUES (?, ?, ?, ?, ?, ?)')
    .bind(now(), name, email, subject, body, await sha(request.headers.get('cf-connecting-ip') || '')).run();
  try {
    await sendMail(env, {
      kind: 'contact', to: env.CONTACT_TO || env.ADMIN_EMAIL, replyTo: email,
      subject: (subject || 'Hello') + ' — from ' + name + ' via amerhabib.com',
      html: shell({ body: `<p class="mut" style="font-size:13px;color:#5e5d57;margin:0 0 12px">From <b>${esc(name)}</b> &lt;${esc(email)}&gt;${subject ? '<br>Subject: ' + esc(subject) : ''}</p><div style="white-space:pre-wrap">${esc(body)}</div>`, foot: 'Sent from the contact form on amerhabib.com. Reply to answer them directly.' }),
      text: `From: ${name} <${email}>\nSubject: ${subject || '—'}\n\n${body}`,
    });
  } catch (e) {
    return json({ message: 'Saved, but the email didn’t go out. I’ll still see it.' }, 202);
  }
  return json({ ok: true, message: 'Sent. I’ll get back to you soon.' });
}
