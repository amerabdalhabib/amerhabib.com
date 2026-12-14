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
