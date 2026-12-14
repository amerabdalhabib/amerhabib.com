// Regenerates everything that must match the sign-up code email:
//   preview/*.html           what recipients see (open in a browser)
//   n8n/prepare-code.js      paste-ready code for the n8n node "Prepare Code" (workflow Prayer App API)
//   canvas/Otp*.dc.html      artboards for the "Prayer times" design canvas
//   .synced.json             hash of otp.js at the time of the last push to n8n and canvas (see README)
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const { buildOtp } = require('./otp.js');
const here = (...p) => path.join(__dirname, ...p);
const src = fs.readFileSync(here('otp.js'), 'utf8');
const hash = crypto.createHash('sha256').update(src).digest('hex').slice(0, 16);

const VARIANTS = [
  { id: 'en-light', lang: 'en', theme: 'light', title: 'Sign-up code email' },
  { id: 'en-dark', lang: 'en', theme: 'dark', title: 'Sign-up code email · dark' },
  { id: 'bn-light', lang: 'bn', theme: 'light', title: 'Sign-up code email · Bangla' },
];
const sample = { code: '482913', label: 'Kuala Lumpur, Malaysia' };
for (const v of VARIANTS) {
  const { html } = buildOtp({ ...sample, lang: v.lang, theme: v.theme });
  fs.writeFileSync(here('preview', `otp-${v.id}.html`), html);
  // canvas artboard: the real markup, minus the document wrapper
  const body = html.slice(html.indexOf('<table role="presentation" width="100%"'), html.lastIndexOf('</body>'));
  const name = 'Otp' + v.id.split('-').map((x) => x[0].toUpperCase() + x.slice(1)).join('') + '.dc.html';
  const dc = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${v.title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500&family=Hind+Siliguri:wght@400;500&display=swap" rel="stylesheet">
<style>body{margin:0}a{color:inherit}</style>
</helmet>
<div style="width:640px;box-sizing:border-box;background:${v.theme === 'dark' ? '#0a0c0b' : '#efeee9'}">
${body}</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{"$preview":{"width":640,"height":560}}'>
class Component extends DCLogic {
renderVals() { return {}; }
}
</script>
</body>
</html>
`;
  fs.writeFileSync(here('canvas', name), dc);
}

// n8n node: the fixed first half of "Prepare Code" + the builder + the call
const head = fs.readFileSync(here('n8n', 'prepare-code.head.js'), 'utf8');
const fn = src.replace(/^if \(typeof module[\s\S]*$/m, '').replace(/^\/\/.*\n/gm, '');
const tail = `const theme = v.theme === 'light' || v.theme === 'dark' ? v.theme : 'auto';
const { subject, html } = buildOtp({ code, label: v.label, lang: v.lang, theme });
return [{ json: { wait: false, email: v.email, sql, params, subject, html } }];
`;
fs.writeFileSync(here('n8n', 'prepare-code.js'), head + '// ---- from emails/otp.js (do not edit here; run node emails/build.js) ----\n' + fn + '\n' + tail);
console.log('built', hash);

if (process.argv.includes('--check')) {
  const f = here('.synced.json');
  const last = fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : {};
  const bad = ['n8n', 'canvas'].filter((k) => last[k] !== hash);
  if (bad.length) { console.error('OUT OF SYNC with ' + bad.join(' and ') + '. Ask Claude to push the sign-up code email, or see emails/README.md.'); process.exit(1); }
  console.log('in sync');
}
