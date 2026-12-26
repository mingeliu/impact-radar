// 點擊計數 Worker（2026-12-26）：只數 /etf-calendar/go/<通路>/ 進站與 xlsx／csv 下載；一律 fail-open，計數出錯也照常回靜態檔。
// 儲存＝Durable Object(SQLite)；讀取＝GET /_stats?t=<token>（env.STATS_HASH＝token 的 sha256 hex，token 本體只存本機 ~/work/analytics/.click_token）。
// 不存 IP／完整 UA；只存 日期、事件、通路、是否疑似機器人 的計數。
export class Counter {
  constructor(state) { this.sql = state.storage.sql; this.sql.exec('CREATE TABLE IF NOT EXISTS c(d TEXT, ev TEXT, ch TEXT, bot INTEGER, n INTEGER, PRIMARY KEY(d,ev,ch,bot))'); }
  async fetch(req) {
    const u = new URL(req.url);
    if (u.pathname === '/hit') { const { ev, ch, bot } = await req.json(); const d = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10); this.sql.exec('INSERT INTO c VALUES(?,?,?,?,1) ON CONFLICT(d,ev,ch,bot) DO UPDATE SET n=n+1', d, ev, ch, bot ? 1 : 0); return new Response('ok'); }
    const rows = this.sql.exec('SELECT d,ev,ch,bot,n FROM c ORDER BY d,ev,ch,bot').toArray();
    return Response.json({ rows });
  }
}
const BOT = /bot|crawl|spider|preview|facebookexternalhit|slurp|headless|curl|python|wget/i;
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
        const m = u.pathname.match(/^\/etf-calendar\/go\/(yt|fb|ig|threads)\/?$/);
        if (m) { ev = 'landing'; ch = m[1]; }
        else if (/^\/etf-calendar\/etf-dividend-calendar\.xlsx$/.test(u.pathname)) { ev = 'xlsx'; ch = u.searchParams.get('utm_source') || (req.headers.get('referer') || '').replace(/^https?:\/\/([^/]+).*/, '$1').slice(0, 40) || 'direct'; }
        else if (/^\/etf-calendar\/etf-dividend-history\.csv$/.test(u.pathname)) { ev = 'csv'; ch = u.searchParams.get('utm_source') || 'direct'; }
        if (ev) ctx.waitUntil(stub.fetch('https://do/hit', { method: 'POST', body: JSON.stringify({ ev, ch, bot: BOT.test(req.headers.get('user-agent') || '') }) }).catch(() => {}));
      }
    } catch (e) { /* fail-open */ }
    return env.ASSETS.fetch(req);
  },
};
