# Emails: single source of truth

`otp.js` is the only place the sign-up code email is designed. Everything else is generated from it:

| Output | Where it lives |
|---|---|
| `n8n/prepare-code.js` | n8n workflow "Prayer App API", node **Prepare Code** (paste the whole file) |
| `canvas/Otp*.dc.html` | design canvas "Prayer times: minimal direction", page **v5**, same file names under `project/` |
| `preview/*.html` | open in a browser |

## Changing the email
1. Edit `otp.js` (colours/type must stay in step with `apps/prayer/index.html` and the reminder email in n8n "Prayer Reminders").
2. `node emails/build.js`
3. Push `n8n/prepare-code.js` to the node, publish the workflow, publish the three canvas files (ask Claude: "sync the sign-up code email").
4. `node emails/build.js --check` after writing the new hash into `.synced.json` (Claude does this at step 3).

`node emails/build.js --check` fails when `otp.js` changed since the last push, so drift is visible.
When the website's look changes (palette, type), the canvas pages and both emails change with it: ask Claude to re-sync all three.
