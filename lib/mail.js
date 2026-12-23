// One place that sends every email from the site's Functions (sign-up codes, welcome, contact form).
// It picks the first sender that is set up, in this order:
//   1. Cloudflare Email Service (REST):  CF_EMAIL_TOKEN (secret, "Email Sending: Edit") + CF_ACCOUNT_ID
//      Best inbox placement: DKIM-signed by Cloudflare, supports List-Unsubscribe headers. Needs Workers Paid to send to anyone.
//   2. n8n webhook:  MAIL_WEBHOOK (URL of the "Site Mailer" workflow) + MAIL_WEBHOOK_SECRET (secret)
//      n8n sends through Oracle Email Delivery as noreply/letters@amerhabib.com (already DKIM-signed for the domain). Free.
//   3. Resend (legacy): RESEND_API_KEY. Only if the domain is verified in Resend; it is not today.
// FROM_EMAIL e.g. "Amer Habib <letters@amerhabib.com>". MAIL_DRY=1 logs instead of sending.
import { SITE, esc } from './news.js';

const parseFrom = (s) => {
  const m = String(s || '').match(/^\s*(.*?)\s*<([^>]+)>\s*$/);
  return m ? { name: m[1].replace(/^"|"$/g, '') || 'Amer Habib', address: m[2] } : { name: 'Amer Habib', address: String(s || 'letters@amerhabib.com').trim() };
};

export function mailer(env) {
  if (env.MAIL_DRY === '1') return 'dry-run';
  if (env.CF_EMAIL_TOKEN && env.CF_ACCOUNT_ID) return 'cloudflare';
  if (env.MAIL_WEBHOOK && env.MAIL_WEBHOOK_SECRET) return 'n8n';
  if (env.RESEND_API_KEY) return 'resend';
  return null;
}

// msg: { to, subject, html, text, replyTo?, headers?, kind }
export async function sendMail(env, msg) {
  const from = parseFrom(env.FROM_EMAIL);
  const via = mailer(env);
  if (!via) throw new Error('No email sender is set up (see lib/mail.js)');
  if (via === 'dry-run') { console.log('[mail dry-run]', msg.kind, msg.to, msg.subject); return { via, id: 'dry-run' }; }
  let r;
  if (via === 'cloudflare') {
    r = await fetch(`https://api.cloudflare.com/client/v4/accounts/${env.CF_ACCOUNT_ID}/email/sending/send`, {
      method: 'POST',
      headers: { authorization: 'Bearer ' + env.CF_EMAIL_TOKEN, 'content-type': 'application/json' },
      body: JSON.stringify({ from, to: msg.to, subject: msg.subject, html: msg.html, text: msg.text, ...(msg.replyTo ? { reply_to: msg.replyTo } : {}), ...(msg.headers ? { headers: msg.headers } : {}) }),
    });
  } else if (via === 'n8n') {
    r = await fetch(env.MAIL_WEBHOOK, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-mail-secret': env.MAIL_WEBHOOK_SECRET },
      body: JSON.stringify({ from: `${from.name} <${from.address}>`, to: msg.to, subject: msg.subject, html: msg.html, text: msg.text, replyTo: msg.replyTo || 'hello@amerhabib.com', kind: msg.kind || 'mail' }),
    });
  } else {
    r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { authorization: 'Bearer ' + env.RESEND_API_KEY, 'content-type': 'application/json' },
      body: JSON.stringify({ from: `${from.name} <${from.address}>`, to: [msg.to], subject: msg.subject, html: msg.html, text: msg.text, reply_to: msg.replyTo, headers: msg.headers }),
    });
  }
  if (!r.ok) {
    const body = await r.text().catch(() => '');
    throw new Error(`${via} send failed (${r.status}): ${body.slice(0, 200)}`);
  }
  return { via };
}

// Unsubscribe headers for anything sent to subscribers (RFC 2369 + RFC 8058 one-click).
export const unsubHeaders = (token) => ({
  'List-Unsubscribe': `<${SITE}/api/unsubscribe?t=${token}>`,
  'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
});

// Site-styled email shell (light, with a dark-mode media query). Logo hosted on the site.
export function shell({ pre = '', body, foot = '' }) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">
<style>@media (prefers-color-scheme:dark){.pg{background:#121211!important}.cd{background:#1c1c1a!important;border-color:#2e2e2b!important}.ink{color:#ecebe6!important}.mut{color:#a3a199!important}.box{background:#181817!important;border-color:#2e2e2b!important}.acc{color:#ff7a6e!important}}</style></head>
<body class="pg" style="margin:0;background:#f6f5f1;padding:24px 12px;font-family:Inter,-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#141414">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">${esc(pre)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="cd" style="max-width:560px;background:#ffffff;border:1px solid #d6d4cc;border-radius:14px">
<tr><td style="padding:22px 30px 0"><a href="${SITE}" style="text-decoration:none;color:#141414" class="ink"><img src="${SITE}/assets/icons/logo-64.png" width="28" height="28" alt="" style="vertical-align:middle;border-radius:5px;background:#f6f5f1;padding:2px"> <b style="font-size:16px;vertical-align:middle">Amer Habib</b></a></td></tr>
<tr><td class="ink" style="padding:18px 30px 28px;font-size:16px;line-height:1.6;color:#141414">${body}</td></tr>
</table>
<p class="mut" style="max-width:560px;font-size:12px;line-height:1.5;color:#5e5d57;margin:14px auto 0">${foot}</p>
</td></tr></table></body></html>`;
}
