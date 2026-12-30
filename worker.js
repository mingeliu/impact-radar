// 點擊計數 Worker（2026-12-26）：只數 /etf-calendar/go/<通路>/ 進站與 xlsx／csv 下載（含題材代號 topic）；一律 fail-open，計數出錯也照常回靜態檔。
// 儲存＝Durable Object(SQLite)；讀取＝GET /_stats?t=<token>（env.STATS_HASH＝token 的 sha256 hex，token 本體只存本機 ~/work/analytics/.click_token）。
// 不存 IP／完整 UA；只存 日期、事件、通路、題材代號、是否疑似機器人 的計數。
// 題材表 c2（2026-12-30）：舊表 c 原樣保留（舊資料 topic 空白），讀取時合併。
export class Counter {
  constructor(state) { this.sql = state.storage.sql; this.sql.exec('CREATE TABLE IF NOT EXISTS c(d TEXT, ev TEXT, ch TEXT, bot INTEGER, n INTEGER, PRIMARY KEY(d,ev,ch,bot))'); this.sql.exec('CREATE TABLE IF NOT EXISTS c2(d TEXT, ev TEXT, ch TEXT, topic TEXT, bot INTEGER, n INTEGER, PRIMARY KEY(d,ev,ch,topic,bot))'); }
  async fetch(req) {
    const u = new URL(req.url);
    if (u.pathname === '/hit') { const { ev, ch, bot, topic } = await req.json(); const d = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10); this.sql.exec('INSERT INTO c2 VALUES(?,?,?,?,?,1) ON CONFLICT(d,ev,ch,topic,bot) DO UPDATE SET n=n+1', d, ev, ch, topic || '', bot ? 1 : 0); return new Response('ok'); }
    const rows = this.sql.exec("SELECT d,ev,ch,topic,bot,SUM(n) AS n FROM (SELECT d,ev,ch,'' AS topic,bot,n FROM c UNION ALL SELECT d,ev,ch,topic,bot,n FROM c2) GROUP BY d,ev,ch,topic,bot ORDER BY d,ev,ch,topic,bot").toArray();
    return Response.json({ rows });
  }
}
const BOT = /bot|crawl|spider|preview|facebookexternalhit|slurp|headless|curl|python|wget/i;
const TOPIC = /^[MT]\d{4}(-E\d{1,2})?$/;
// 題材與來源：先看本次網址參數，沒有再看同站 Referer（落地頁 go/<通路>/?topic=…，或晨報／深度／新趨勢頁路徑）。舊連結沒有參數照常計數，topic 空白。
export function attribution(u, referer) {
  let r = null;
  try { r = referer ? new URL(referer) : null; } catch (e) { r = null; }
  const same = r && r.host === u.host ? r : null;
  const go = same && same.pathname.match(/^\/etf-calendar\/go\/(yt|fb|ig|threads)\/?$/);
  const page = same && same.pathname.match(/^\/(deep\/|trend\/)?\d{4}-(\d\d)-(\d\d)(?:\.html)?$/);
  let topic = u.searchParams.get('topic') || (same && same.searchParams.get('topic')) || (page ? `${page[1] === 'trend/' ? 'T' : 'M'}${page[2]}${page[3]}` : '');
  if (!TOPIC.test(topic)) topic = '';
  return { topic, from: go ? go[1] : page ? 'site' : '' };
}
async function sha256(s) { const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)); return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join(''); }
export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url);
    try {
      const stub = env.COUNTER.get(env.COUNTER.idFromName('main'));
      if (u.pathname === '/_stats') {
        const t = u.searchParams.get('t') || '';
        if (!env.STATS_HASH || (await sha256(t)) !== env.STATS_HASH) return new Response('forbidden', { status: 403 });
        return stub.fetch('https://do/stats');
      }
      if (req.method === 'GET') {
        let ev = null, ch = '';
        const ref = req.headers.get('referer') || '', a = attribution(u, ref);
        const m = u.pathname.match(/^\/etf-calendar\/go\/(yt|fb|ig|threads)\/?$/);
        if (m) { ev = 'landing'; ch = m[1]; }
        else if (/^\/etf-calendar\/etf-dividend-calendar\.xlsx$/.test(u.pathname)) { ev = 'xlsx'; ch = u.searchParams.get('utm_source') || a.from || ref.replace(/^https?:\/\/([^/]+).*/, '$1').slice(0, 40) || 'direct'; }
        else if (/^\/etf-calendar\/etf-dividend-history\.csv$/.test(u.pathname)) { ev = 'csv'; ch = u.searchParams.get('utm_source') || a.from || 'direct'; }
        if (ev) ctx.waitUntil(stub.fetch('https://do/hit', { method: 'POST', body: JSON.stringify({ ev, ch, topic: a.topic, bot: BOT.test(req.headers.get('user-agent') || '') }) }).catch(() => {}));
      }
    } catch (e) { /* fail-open */ }
    return env.ASSETS.fetch(req);
  },
};
