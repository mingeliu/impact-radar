// node video/tools/test_click_worker.mjs — 以 node:sqlite 實跑 worker.js（不連網）
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
const src = readFileSync(new URL('../click-counter/worker.js', import.meta.url), 'utf8');
assert.equal(readFileSync(new URL('../../worker.js', import.meta.url), 'utf8'), src, '根目錄 worker.js 與鏡像不一致');
const W = await import('data:text/javascript,' + encodeURIComponent(src));
const db = new DatabaseSync(':memory:');
db.exec("CREATE TABLE c(d TEXT, ev TEXT, ch TEXT, bot INTEGER, n INTEGER, PRIMARY KEY(d,ev,ch,bot)); INSERT INTO c VALUES('2026-12-26','xlsx','impact-radar.mingeliu.workers.dev',0,2)");
const sql = { exec(q, ...a) { if (!a.length && /^CREATE/.test(q)) { db.exec(q); return; } const st = db.prepare(q); const rows = st.all(...a); return { toArray: () => rows.map(r => ({ ...r })) }; } };
const obj = new W.Counter({ storage: { sql } });
const pending = [];
const env = { COUNTER: { idFromName: () => 1, get: () => ({ fetch: (u, i) => obj.fetch(new Request(u, i)) }) }, STATS_HASH: createHash('sha256').update('k').digest('hex'), ASSETS: { fetch: async () => new Response('asset') } };
const S = 'https://site.example';
async function hit(path, referer, ua = 'Mozilla/5.0') {
  const r = await W.default.fetch(new Request(S + path, { headers: { 'user-agent': ua, ...(referer ? { referer } : {}) } }), env, { waitUntil: p => pending.push(p) });
  await Promise.all(pending);
  assert.equal(await r.text(), 'asset');
}
const rows = async () => (await (await W.default.fetch(new Request(S + '/_stats?t=k'), env, {})).json()).rows;
const has = (R, ev, ch, topic, n = 1, bot = 0) => assert.ok(R.some(r => r.ev === ev && r.ch === ch && r.topic === topic && r.n === n && r.bot === bot), `缺 ${ev}/${ch}/${topic}/${n}/${bot}: ${JSON.stringify(R)}`);
const XL = '/etf-calendar/etf-dividend-calendar.xlsx';
await hit('/etf-calendar/go/fb/?utm_source=fb&topic=M1230-E2');                          // 新連結進站
await hit('/etf-calendar/go/yt/?utm_source=yt');                                         // 舊連結進站
await hit(XL, S + '/etf-calendar/go/fb/?utm_source=fb&topic=M1230-E2');                  // 落地頁點下載：靠 Referer 帶題材與通路
await hit('/etf-calendar/etf-dividend-history.csv', S + '/etf-calendar/go/threads/?topic=T1230');
await hit(XL, S + '/2026-12-30');                                                        // 晨報頁→主落地頁後直接下載
await hit(XL, S + '/trend/2026-12-30.html');
await hit(XL, S + '/etf-calendar/');                                                     // 舊行為不變
await hit(XL + '?utm_source=test&topic=<script>');                                       // 髒值丟掉
await hit(XL, 'https://other.example/2026-12-30?topic=M1230-E1');                        // 站外 Referer 不採信
await hit('/etf-calendar/go/ig/?topic=M1230-E1', undefined, 'facebookexternalhit/1.1');
const R = await rows();
has(R, 'landing', 'fb', 'M1230-E2'); has(R, 'landing', 'yt', ''); has(R, 'xlsx', 'fb', 'M1230-E2'); has(R, 'csv', 'threads', 'T1230');
has(R, 'xlsx', 'site', 'M1230'); has(R, 'xlsx', 'site', 'T1230'); has(R, 'xlsx', 'site.example', ''); has(R, 'xlsx', 'test', ''); has(R, 'xlsx', 'other.example', '');
has(R, 'landing', 'ig', 'M1230-E1', 1, 1);
has(R, 'xlsx', 'impact-radar.mingeliu.workers.dev', '', 2);                              // 舊表資料仍讀得到
console.log('OK worker 12 項');
