// Sign-up codes (OTP): one row per address, hashed, with expiry and a per-hour send counter.
import { sha } from './news.js';

export async function codesTable(D) {
  await D.prepare('CREATE TABLE IF NOT EXISTS codes (email TEXT PRIMARY KEY COLLATE NOCASE, hash TEXT NOT NULL, expires INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0, sent_count INTEGER NOT NULL DEFAULT 0, window_start INTEGER NOT NULL DEFAULT 0)').run();
}
export const codeHash = (env, email, code) => sha(`${String(email).toLowerCase()}|${code}|${env.CODE_PEPPER || 'amerhabib'}`);

