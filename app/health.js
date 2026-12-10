// Google Health API(歩数)。トークンはこのメモリにだけ置く(保存しない・ログに出さない)。
import { fetchRanges } from './lib.js';

const CLIENT_ID = '391373083714-nevfdutq7o3v3r7adl5j5rens3245klo.apps.googleusercontent.com';
const SCOPE = 'https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly';
const API = 'https://health.googleapis.com/v4/users/me';

let token = null, expiresAt = 0, client = null, waiting = null;

const civil = key => { const [year, month, day] = key.split('-').map(Number); return { date: { year, month, day } }; };
const keyOf = c => c?.date && `${c.date.year}-${String(c.date.month).padStart(2, '0')}-${String(c.date.day).padStart(2, '0')}`;

export const hasToken = () => token && Date.now() < expiresAt - 60000;

// GIS のスクリプトを読んでトークンの係を作る。読めなければ例外
export function initAuth() {
  return new Promise((resolve, reject) => {
    if (client) return resolve();
    const s = document.createElement('script');
    s.src = 'https://accounts.google.com/gsi/client';
    s.async = true;
    s.onerror = () => reject(new Error('Google のスクリプトを読めませんでした(オフライン?)'));
    s.onload = () => {
      client = google.accounts.oauth2.initTokenClient({
        client_id: CLIENT_ID, scope: SCOPE,
        callback: r => {
          const w = waiting; waiting = null;
          if (r.error) return w?.reject(new Error(`ログインできませんでした: ${r.error}`));
          token = r.access_token; expiresAt = Date.now() + r.expires_in * 1000;
          w?.resolve();
        },
        error_callback: e => { const w = waiting; waiting = null; w?.reject(new Error(`ログインの画面が出せませんでした: ${e.type}`)); },
      });
      resolve();
    };
    document.head.appendChild(s);
  });
}

// 開いたとき(ボタン無し)と、ボタンのときの両方で呼ぶ。ボタン無しはブラウザに止められることがある
export function login() {
  if (hasToken()) return Promise.resolve();
  return new Promise((resolve, reject) => { waiting = { resolve, reject }; client.requestAccessToken({ prompt: '' }); });
}

async function post(path, body) {
  const res = await fetch(API + path, {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const text = await res.text();
  if (!res.ok) {
    if (res.status === 401) token = null;
    throw new Error(text.includes('ACCOUNT_NOT_LINKED')
      ? 'Google Health アプリでアカウントの連携が済んでいません'
      : `歩数を読めませんでした(${res.status})`);
  }
  return JSON.parse(text);
}

// keys の日の歩数を { "YYYY-MM-DD": steps } で返す。記録の無い日(時計を着けていない日)は 0
export async function fetchSteps(keys, sourceFamily = 'all-sources') {
  const out = Object.fromEntries(keys.map(k => [k, 0]));
  for (const range of fetchRanges(keys, 90)) {
    let pageToken;
    do {
      const data = await post('/dataTypes/steps/dataPoints:dailyRollUp', {
        range: { start: civil(range.start), end: civil(range.end) },
        windowSizeDays: 1, pageSize: 90,
        dataSourceFamily: `users/me/dataSourceFamilies/${sourceFamily}`,
        ...(pageToken && { pageToken }),
      });
      for (const p of data.rollupDataPoints || []) {
        const k = keyOf(p.civilStartTime);
        if (k in out) out[k] = Number(p.steps?.countSum ?? 0); // countSum は文字列で来る
      }
      pageToken = data.nextPageToken;
    } while (pageToken);
  }
  return out;
}
