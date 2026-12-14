// Sign-up step 1: make a 6-digit code, keep the requested settings as pending, email the code.
const v = $('Validate Signup').first().json;
const ex = $input.all().map((i) => i.json).find((r) => r && r.email);
const now = DateTime.utc();
const SQLT = 'yyyy-LL-dd HH:mm:ss';
if (ex && ex.otp_sent_at && now.diff(DateTime.fromFormat(ex.otp_sent_at, SQLT, { zone: 'utc' }), 'seconds').seconds < 60) {
  return [{ json: { wait: true } }];
}
let n;
try { n = crypto.getRandomValues(new Uint32Array(1))[0]; } catch (e) { n = Math.floor(Math.random() * 4294967295); }
const code = String(100000 + (n % 900000));
let token = ex && ex.token;
if (!token) {
  try { token = crypto.randomUUID().replace(/-/g, ''); }
  catch (e) { token = Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2) + Date.now().toString(36); }
}
const pending = JSON.stringify({ name: v.name, lat: v.lat, lng: v.lng, tz: v.tz, label: v.label, theme: v.theme, lang: v.lang });
const expires = now.plus({ minutes: 10 }).toFormat(SQLT);
const sent = now.toFormat(SQLT);
let sql, params;
if (ex) {
  sql = "UPDATE subscribers SET pending_json = ?, otp = ?, otp_expires = ?, otp_sent_at = ?, otp_tries = 0, updated_at = datetime('now') WHERE email = ?";
  params = [pending, code, expires, sent, v.email];
} else {
  sql = "INSERT INTO subscribers (email, name, lat, lng, tz, label, theme, lang, status, token, pending_json, otp, otp_expires, otp_sent_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)";
  params = [v.email, v.name, v.lat, v.lng, v.tz, v.label, v.theme, v.lang, token, pending, code, expires, sent];
}
// ---- from emails/otp.js (do not edit here; run node emails/build.js) ----
function buildOtp({ code, label, lang, theme }) {
  const bn = lang === 'bn';
  const esc = (s) => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const SANS = bn ? "'Hind Siliguri','Noto Sans Bengali',Inter,'Helvetica Neue',Arial,sans-serif" : "Inter,'Helvetica Neue',Arial,sans-serif";
  const LIGHT = { page: '#efeee9', card: '#ffffff', border: '#e6e4dc', soft: '#fafaf7', ink: '#14171a', ink2: '#4c524d', muted: '#5f655f', accent: '#0f5c4d', scheme: 'light' };
  const DARK = { page: '#0a0c0b', card: '#171b19', border: '#262b29', soft: '#121513', ink: '#ecebe5', ink2: '#b4bab4', muted: '#9aa19b', accent: '#5fc3a5', scheme: 'dark' };
  const auto = theme !== 'light' && theme !== 'dark';
  const T = theme === 'dark' ? DARK : LIGHT;
  const scheme = auto ? 'light dark' : T.scheme;
  const L = bn ? {
    kick: 'নামাজের সময়', kickR: 'সাইন-আপ কোড', title: 'আপনার কোড',
    lead: 'প্রতি নামাজের রিমাইন্ডার চালু করতে ওয়েবসাইটে এই কোডটি লিখুন — অবস্থান: <strong class="ink" style="color:' + T.ink + ';">' + esc(label) + '</strong>।',
    exp: 'কোডটি ১০ মিনিট কার্যকর থাকবে।', foot: 'আপনি অনুরোধ না করে থাকলে এই ইমেইল উপেক্ষা করুন।',
    subject: code + ' — আপনার নামাজ রিমাইন্ডার কোড', pre: 'আপনার কোড ' + code, by: 'তৈরি করেছেন আমের হাবিব',
  } : {
    kick: 'Prayer times', kickR: 'Sign-up code', title: 'Your code',
    lead: 'Enter this code on the page to start prayer reminders for <strong class="ink" style="color:' + T.ink + ';">' + esc(label) + '</strong>.',
    exp: 'The code works for 10 minutes.', foot: 'Didn’t ask for this? Ignore this email and nothing will be sent.',
    subject: code + ' is your prayer reminder code', pre: 'Your code is ' + code, by: 'Created by Amer Habib',
  };
  const DARK_CSS = '@media (prefers-color-scheme: dark){.page{background:#0a0c0b !important}.card{background:#171b19 !important;border-color:#262b29 !important}.soft{background:#121513 !important;border-color:#262b29 !important}.ink{color:#ecebe5 !important}.muted{color:#9aa19b !important}.accent{color:#5fc3a5 !important}.rule{border-color:#262b29 !important}.headrule{border-color:#5fc3a5 !important}.link{color:#5fc3a5 !important}}[data-ogsc] .page{background:#0a0c0b !important}[data-ogsc] .card{background:#171b19 !important;border-color:#262b29 !important}[data-ogsc] .soft{background:#121513 !important}[data-ogsc] .ink{color:#ecebe5 !important}[data-ogsc] .muted{color:#9aa19b !important}[data-ogsc] .accent{color:#5fc3a5 !important}';
  const KP = bn ? 'letter-spacing:0;text-transform:none;font-size:13px;' : 'letter-spacing:2px;text-transform:uppercase;font-size:11px;';
  const MOBILE_CSS = '@media only screen and (max-width:480px){.pad{padding-left:22px !important;padding-right:22px !important}.code{font-size:38px !important;letter-spacing:6px !important}.title{font-size:30px !important;line-height:36px !important}}';
  const html = '<!DOCTYPE html>\n<html lang="' + (bn ? 'bn' : 'en') + '">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n<meta name="color-scheme" content="' + scheme + '">\n<meta name="supported-color-schemes" content="' + scheme + '">\n<title>' + esc(L.subject) + '</title>\n<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500&family=Hind+Siliguri:wght@400;500&display=swap" rel="stylesheet">\n<style>:root{color-scheme:' + scheme + ';supported-color-schemes:' + scheme + '}' + (auto ? DARK_CSS : '') + MOBILE_CSS + '</style>\n</head>\n'
    + '<body class="page" style="margin:0;padding:0;background:' + T.page + ';font-family:' + SANS + ';color:' + T.ink + ';-webkit-text-size-adjust:100%;">\n'
    + '<div style="display:none;max-height:0;overflow:hidden;opacity:0;">' + esc(L.pre) + '</div>\n'
    + '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="page" style="background:' + T.page + ';">\n<tr><td align="center" style="padding:28px 12px;">\n'
    + '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="card" style="max-width:560px;background:' + T.card + ';border:1px solid ' + T.border + ';">\n'
    + '  <tr><td class="pad" style="padding:26px 36px 0;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
    + '<td class="accent" style="font-family:' + SANS + ';' + KP + 'color:' + T.accent + ';font-weight:bold;">' + L.kick + '</td>'
    + '<td align="right" class="muted" style="font-family:' + SANS + ';' + KP + 'color:' + T.muted + ';">' + L.kickR + '</td></tr></table></td></tr>\n'
    + '  <tr><td class="pad headrule" style="padding:12px 36px 24px;border-bottom:2px solid ' + T.accent + ';"><h1 class="ink title" style="margin:0;font-family:' + SANS + ';font-size:34px;line-height:40px;font-weight:300;letter-spacing:-1px;color:' + T.ink + ';">' + L.title + '</h1></td></tr>\n'
    + '  <tr><td class="pad muted" style="padding:22px 36px 6px;font-family:' + SANS + ';font-size:15px;line-height:24px;color:' + T.muted + ';">' + L.lead + '</td></tr>\n'
    + '  <tr><td class="pad" style="padding:18px 36px 6px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" class="soft rule" style="padding:26px 12px;background:' + T.soft + ';border:1px solid ' + T.border + ';"><span class="ink code" style="font-family:Inter,\'Helvetica Neue\',Arial,sans-serif;font-size:52px;line-height:56px;font-weight:300;letter-spacing:10px;color:' + T.ink + ';">' + esc(code) + '</span></td></tr></table></td></tr>\n'
    + '  <tr><td class="pad muted" style="padding:10px 36px 28px;font-family:' + SANS + ';font-size:13px;color:' + T.muted + ';">' + L.exp + '</td></tr>\n'
    + '  <tr><td align="center" class="pad muted rule" style="padding:16px 36px;border-top:1px solid ' + T.border + ';font-family:' + SANS + ';font-size:12px;line-height:18px;color:' + T.muted + ';">' + L.foot + '<br><a href="https://amerhabib.com/apps/prayer/" class="link" style="color:' + T.accent + ';text-decoration:none;">amerhabib.com/apps/prayer</a></td></tr>\n'
    + '</table>\n'
    + '<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" class="muted" style="padding:18px 0 0;font-family:' + SANS + ';font-size:11px;color:' + T.muted + ';"><a href="https://amerhabib.com" class="muted" style="color:' + T.muted + ';text-decoration:none;"><img src="https://amerhabib.com/assets/icons/logo.png" width="16" height="16" alt="" style="vertical-align:middle;border:0;border-radius:4px;margin-right:6px;"><span style="vertical-align:middle;">' + L.by + '</span></a></td></tr></table>\n'
    + '</td></tr></table>\n</body>\n</html>';
  return { subject: L.subject, html };
}

const theme = v.theme === 'light' || v.theme === 'dark' ? v.theme : 'auto';
const { subject, html } = buildOtp({ code, label: v.label, lang: v.lang, theme });
return [{ json: { wait: false, email: v.email, sql, params, subject, html } }];
