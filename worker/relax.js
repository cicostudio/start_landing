/**
 * 放鬆工具教學頁（cico.tw/relax/）：留 email 領示範影片
 * ---------------------------------------------------------------------------
 * 公開：
 *   POST /api/relax/lead     { email, tab?, vid?, src?, med?, camp?, hp? }  記下 email，影片已設定就馬上寄
 *   POST /api/relax/optin    { email }   燈箱裡按「把資訊寄給我，我考慮看看」＝同意收凝聚服務資訊（記下時間）
 *
 * 影片信附預約首次體驗區塊；之後的服務資訊只寄給有按同意的人（CSV「同意收服務資訊」有時間）。
 * 管理（後台登入 cookie）：
 *   GET  /api/relax/leads    名單 CSV（email、時間、來源、寄送狀態）
 *   POST /api/relax/send     把還沒寄的人補寄（影片網址補好後用；每次最多 40 人，可重複呼叫）
 *
 * 寄信用 Resend（https://resend.com），要先在 Resend 驗證 cico.tw 網域，再到 Cloudflare 新增：
 *   祕密 RESEND_API_KEY
 *   變數 RELAX_MAIL_FROM   例：凝聚運動顧問 <hello@cico.tw>
 *   變數 RELAX_REPLY_TO    （選用）回信地址
 * 沒設定、或下面的影片網址還沒填，email 只會先存起來，狀態是「待寄」。
 */

// 五支示範影片：網址填好就會自動開始寄（建議 YouTube「不公開」影片）
export const RELAX_VIDEOS = [
  { key: 'ball',   title: '腳底｜軟木按摩球',   url: '' },
  { key: 'peanut', title: '上背｜軟木花生球',   url: '' },
  { key: 'roller', title: '大腿｜軟木滾筒',     url: '' },
  { key: 'stick',  title: '小腿｜原木放鬆棍',   url: '' },
  { key: 'hook',   title: '肩膀｜多點按摩棍',   url: '' },
];
const PAGE_URL = 'https://cico.tw/relax/';
const BOOK_URL = 'https://s.cicostudio.com/a/lp-one?lp=relax-zh&cta=email&utm_source=email&utm_medium=relax_video';
const EMAIL_RE = /^[^\s@<>()",;:]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$/;
const clip = (v, n) => (typeof v === 'string' ? v.slice(0, n) : null);

// ---------------------------------------------------------------------------
// Durable Object 端（Analytics.rx(op, arg) 呼叫）
// ---------------------------------------------------------------------------
export function rxMigrate(sql) {
  sql.exec(`
    CREATE TABLE IF NOT EXISTS relax_leads(
      email TEXT PRIMARY KEY, ts INTEGER, upd INTEGER, n INTEGER DEFAULT 1,
      tab TEXT, vid TEXT, src TEXT, med TEXT, camp TEXT,
      sent INTEGER, err TEXT, mkt INTEGER);
  `);
}
export const rxOps = {
  add(sql, r) {
    const now = Date.now();
    const old = sql.exec('SELECT sent, upd FROM relax_leads WHERE email = ?', r.email).toArray()[0];
    if (old) {
      sql.exec('UPDATE relax_leads SET upd = ?, n = n + 1 WHERE email = ?', now, r.email);
      return { isNew: false, sent: old.sent, upd: old.upd };
    }
    sql.exec('INSERT INTO relax_leads(email, ts, upd, tab, vid, src, med, camp) VALUES (?,?,?,?,?,?,?,?)',
      r.email, now, now, r.tab, r.vid, r.src, r.med, r.camp);
    return { isNew: true, sent: null };
  },
  optin(sql, email) {
    const c = sql.exec('UPDATE relax_leads SET mkt = COALESCE(mkt, ?) WHERE email = ?', Date.now(), email).rowsWritten;
    return { ok: c > 0 };
  },
  mark(sql, [email, ok, err]) {
    sql.exec('UPDATE relax_leads SET sent = ?, err = ? WHERE email = ?', ok ? Date.now() : null, ok ? null : String(err || '').slice(0, 300), email);
  },
  pending(sql, n) {
    return sql.exec('SELECT email FROM relax_leads WHERE sent IS NULL ORDER BY ts LIMIT ?', n || 40).toArray().map((r) => r.email);
  },
  list(sql) {
    return sql.exec('SELECT * FROM relax_leads ORDER BY ts DESC').toArray();
  },
};

// ---------------------------------------------------------------------------
// HTTP
// ---------------------------------------------------------------------------
export async function handleRelax(req, env, url, { db, json, authed }) {
  const p = url.pathname;
  if (p === '/api/relax/lead' && req.method === 'POST') {
    let b = {};
    try { b = await req.json(); } catch (e) { return json({ error: 'bad_request' }, 400); }
    if (b.hp) return json({ ok: true });  // 防機器人欄位
    const email = String(b.email || '').trim().toLowerCase();
    if (!EMAIL_RE.test(email)) return json({ error: 'email' }, 400);
    const rec = { email, tab: clip(b.tab, 20), vid: clip(b.vid, 64), src: clip(b.src, 80), med: clip(b.med, 80), camp: clip(b.camp, 120) };
    const r = await db.rx('add', rec);
    // 同一個信箱 10 分鐘內不重寄
    const recent = r.sent && Date.now() - r.sent < 10 * 60e3;
    let status = 'saved';
    if (ready(env) && !recent) {
      const res = await sendMail(env, email);
      await db.rx('mark', [email, res.ok, res.err]);
      status = res.ok ? 'sent' : 'saved';
    } else if (recent) status = 'sent';
    return json({ ok: true, status });
  }
  if (p === '/api/relax/optin' && req.method === 'POST') {
    let b = {};
    try { b = await req.json(); } catch (e) { return json({ error: 'bad_request' }, 400); }
    const email = String(b.email || '').trim().toLowerCase();
    if (!EMAIL_RE.test(email)) return json({ error: 'email' }, 400);
    const r = await db.rx('optin', email);
    return json(r, r.ok ? 200 : 404);
  }
  if (p === '/api/relax/leads' && req.method === 'GET') {
    if (!(await authed(req, env))) return json({ error: 'unauthorized' }, 401);
    const rows = await db.rx('list');
    const t = (ms) => (ms ? new Date(ms + 8 * 3600e3).toISOString().slice(0, 16).replace('T', ' ') : '');
    const esc = (v) => '"' + String(v ?? '').replace(/"/g, '""') + '"';
    const csv = ['email,留下時間,同意收服務資訊,來源,媒介,活動,當時頁籤,影片寄出時間,錯誤']
      .concat(rows.map((r) => [r.email, t(r.ts), t(r.mkt), r.src, r.med, r.camp, r.tab, t(r.sent), r.err].map(esc).join(',')))
      .join('\n');
    return new Response('\ufeff' + csv, { headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="relax-leads.csv"', 'Cache-Control': 'no-store' } });
  }
  if (p === '/api/relax/send' && req.method === 'POST') {
    if (!(await authed(req, env))) return json({ error: 'unauthorized' }, 401);
    if (!ready(env)) return json({ error: 'not_ready', need: needs(env) }, 400);
    const list = await db.rx('pending', 40);
    let ok = 0, fail = 0;
    for (const email of list) {
      const res = await sendMail(env, email);
      await db.rx('mark', [email, res.ok, res.err]);
      res.ok ? ok++ : fail++;
    }
    return json({ ok: true, sent: ok, failed: fail, more: list.length === 40 });
  }
  return json({ error: 'not found' }, 404);
}

const videosReady = () => RELAX_VIDEOS.every((v) => /^https:\/\//.test(v.url));
const ready = (env) => !!(env.RESEND_API_KEY && env.RELAX_MAIL_FROM && videosReady());
const needs = (env) => [!env.RESEND_API_KEY && 'RESEND_API_KEY', !env.RELAX_MAIL_FROM && 'RELAX_MAIL_FROM', !videosReady() && 'RELAX_VIDEOS'].filter(Boolean);

async function sendMail(env, to) {
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const items = RELAX_VIDEOS.map((v, i) => `
    <tr><td style="padding:10px 0;border-top:1px solid #E4E0D7">
      <span style="display:inline-block;width:26px;color:#9C7A4B;font-weight:700">0${i + 1}</span>
      <a href="${esc(v.url)}" style="color:#2C2B28;font-weight:700;text-decoration:none">${esc(v.title)}</a>
      <a href="${esc(v.url)}" style="float:right;color:#2F6B55">看影片 →</a>
    </td></tr>`).join('');
  const html = `<!doctype html><html><body style="margin:0;background:#EFEEEA;font-family:-apple-system,'PingFang TC','Noto Sans TC',sans-serif;color:#2C2B28">
  <div style="max-width:520px;margin:0 auto;padding:32px 20px">
    <div style="font-size:12px;letter-spacing:.3em;color:#6F5332">SELF-RELEASE GUIDE</div>
    <h1 style="font-size:26px;margin:10px 0 6px">你的五支放鬆示範影片</h1>
    <p style="font-size:15px;line-height:1.7;color:#4A4740;margin:0 0 16px">痠哪裡，就點哪一支。跟著影片做，力道自己調。</p>
    <table style="width:100%;border-collapse:collapse;font-size:15px;background:#FBFAF7;border-radius:8px;padding:0 16px">${items}</table>
    <p style="font-size:14px;line-height:1.7;color:#4A4740;margin:16px 0 0">文字版步驟在這裡：<a href="${PAGE_URL}" style="color:#2F6B55">${PAGE_URL}</a></p>
    <div style="margin-top:28px;background:#2C2B28;color:#FBFAF7;border-radius:6px;padding:22px 20px;text-align:center">
      <div style="font-size:18px;font-weight:700">按了會鬆，過幾天又回來？</div>
      <div style="font-size:14px;color:#D9C29A;margin-top:6px">那不是你不夠努力。凝聚陪你找出，它一直回來的原因。</div>
      <a href="${BOOK_URL}" style="display:inline-block;margin-top:14px;padding:12px 28px;border-radius:24px;background:#2F6B55;color:#F5F4F1;font-weight:700;text-decoration:none">預約首次體驗</a>
    </div>
    <p style="font-size:12px;color:#8C8679;margin-top:24px">你在 cico.tw/relax/ 留下這個信箱索取影片，所以收到這封信。</p>
  </div></body></html>`;
  const text = '你的五支放鬆示範影片\n\n' + RELAX_VIDEOS.map((v, i) => `0${i + 1} ${v.title}\n${v.url}`).join('\n\n') +
    `\n\n文字版步驟：${PAGE_URL}\n\n按了會鬆，過幾天又回來？那不是你不夠努力。凝聚陪你找出，它一直回來的原因。\n預約首次體驗：${BOOK_URL}`;
  try {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + env.RESEND_API_KEY, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        from: env.RELAX_MAIL_FROM, to: [to], subject: '你的五支放鬆示範影片｜凝聚運動顧問',
        html, text, ...(env.RELAX_REPLY_TO ? { reply_to: env.RELAX_REPLY_TO } : {}),
      }),
    });
    if (!r.ok) return { ok: false, err: 'resend ' + r.status + ' ' + (await r.text()).slice(0, 200) };
    return { ok: true };
  } catch (e) {
    return { ok: false, err: String(e.message || e) };
  }
}
