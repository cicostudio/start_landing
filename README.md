# 凝聚｜一對一服務介紹 Landing Page

靜態網站，部署在 Cloudflare Pages。

## 結構

```
site/                  ← Cloudflare Pages 的輸出資料夾（直接部署這個）
  index.html           ← 由 tools/build.py 產生，不要手改
  privacy.html
  assets/site.css      ← 全站樣式（RWD、固定按鈕列）
  assets/track.js      ← GA4、Meta Pixel、LINE Tag、來源歸因
  assets/app.js        ← 互動：案例輪播、FAQ、預約連結、事件追蹤
  assets/img, media    ← 圖片與案例影片
src/
  template.zh.html     ← 定稿設計（版面）
  content/zh.json      ← 所有會變動的內容：案例、FAQ、價格、門市、連結、追蹤 ID
tools/build.py         ← template + content → site/index.html
```

改內容：編輯 `src/content/zh.json` → `python3 tools/build.py` → commit。

## Cloudflare Pages 設定

- Framework preset：None
- Build command：（留空）
- Build output directory：`site`（頁面在 `site/one/`，網址 cico.tw/one/）

## 追蹤事件（GA4 事件名稱 → Meta / LINE）

| 事件 | 觸發 | Meta | LINE Tag |
|---|---|---|---|
| booking_click（cta_location: hero / price / sticky） | 點預約按鈕 | Lead | BookingClick |
| line_click | 點 LINE 客服 | Contact | LineClick |
| store_map_click（store） | 點門市地圖 | FindLocation | — |
| section_view（section, section_index） | 每一屏第一次捲進畫面上半部（2026-12-09 前是「40% 在畫面內」，長區塊會漏算） | — | — |
| scroll_depth（percent: 25/50/75/90） | 捲動深度 | — | — |
| case_view（case_id） | 手動切換案例 | — | — |
| faq_open（question） | 展開常見問題 | — | — |
| animation_toggle | 泡泡牆暫停／播放 | — | — |
| nav_hub / xsell_group / xsell_cert | 返回集合頁、團班、認證 | — | — |

預約連結會自動帶上：`utm_*`、`fbclid`、`gclid`、`lp`（頁面）、`cta`（按鈕位置）、`vid`（訪客 ID），
LIFF 端可讀取這些參數，於預約完成時回傳 Conversions API。

除錯：在瀏覽器 console 輸入 `NJ_DEBUG=1`，之後的事件會印出來。

## 行銷後台（cico.tw/admin/）

- 介紹頁的 `track.js` 會把行為事件送到同網域 `/api/e`（第一方收集）；LIFF 預約頁（first_visit）會回報「進入預約頁」「完成預約」。
- `worker/index.js`：收集、登入、`/api/stats`；資料存在 Durable Object（SQLite），部署時自動建立。
- 後台頁面：`site/admin/index.html`（單一 HTML，資料需登入才拿得到）。
- Cloudflare → Workers → start-landing → 設定 → 變數和祕密：
  - 祕密 `ADMIN_PASSWORD`（必填，後台密碼；更換後所有人需重新登入）
  - 選用：祕密 `META_ADS_TOKEN` ＋ 各產品線廣告帳號變數 `META_AD_ACCOUNT_ID`（一對一）、`META_AD_ACCOUNT_GROUP`（團班課）、`META_AD_ACCOUNT_CERT`（認證課／工作坊／講座）
  - 產品線與頁面的對應寫在 `worker/index.js` 的 `LINES`；新增頁面時把 page_id 加進對應產品線
- 廣告怎麼歸到頁面：後台讀每支廣告的到達網址，網址是 cico.tw 上已登記的頁面（`PAGES`）就算給那一頁；
  連到站外、短網址、同時連多頁或讀不到網址的廣告列在「廣告連到哪一頁」的「未對應」，不進任何頁面的漏斗。
  要讓廣告算進某一頁，廣告網址直接用那一頁（例如 `https://cico.tw/gentle/?v=…`）。
- 「在哪裡跳出？」的區塊順序與名稱：`site/admin/sections.json`，由 `tools/sections.py` 從頁面產生
  （`tools/build.py` 結束時自動跑）。手寫的頁面（/yuanli/、/rejoin/）改完要自己跑一次 `python3 tools/sections.py`；
  `python3 tools/sections.py --check` 會檢查清單有沒有跟頁面同步、每一頁有沒有區塊。
  每個區塊用 `<section data-section="代號">`，想指定後台顯示的名稱就加 `data-label="名稱"`；
  同一頁的代號不要重複，改版時盡量沿用舊代號，前後期才比得起來。
  - 選用：祕密 `GA_SA_KEY`（服務帳戶 JSON）＋ 變數 `GA4_PROPERTY_ID`（GA4 對照）
- 本機測試：`.dev.vars` 放 `ADMIN_PASSWORD="..."`，執行 `npx wrangler dev`。

## Claude 連接器（MCP，唯讀）

- 網址：`https://cico.tw/mcp/<MCP_KEY>`；在 Cloudflare 新增祕密 `MCP_KEY`（一長串隨機字）才會開啟。
- 工具：`list_product_lines`、`get_marketing_report`、`get_ad_campaigns`（`worker/mcp.js`）。
- claude.ai → 設定 → 連接器 → 新增自訂連接器，貼上上面的網址。

## 回流客喚醒活動（cico.tw/rejoin/）

LINE 推播 → 活動頁（倒數＋剩餘名額）→ 預約系統回呼。操作手冊見 `docs/rejoin.md`。

## 2027 五大認證課落地頁（cico.tw/certification/）

- `site/certification/index.html`：單一 HTML（圖片內嵌），含選課分流、五門課、報名方式；用網址 `#yuanli`、`#anmo`、`#shunshi`、`#xunlian`、`#shoufa`、`#signup` 切換。
- 追蹤：page_id 為 `cert-zh`（歸在「認證課」產品線）；報名連結會帶 `lp=cert`、`utm_*`、`utm_content`（按鈕位置）。
- 價格、日期、報名連結由產生器寫入，不要手改這個檔；要更新請重新產生後整檔覆蓋。

## 放鬆工具教學頁（cico.tw/relax/）

留言領影片的私訊連結落地頁：五個頁籤（腳底／上背／大腿／小腿／肩膀），每個頁籤一個工具、三個步驟；
下方留 email 領示範影片，最後導到預約首次體驗（`s.cicostudio.com/a/lp-one`，帶 `lp=relax-zh`）。

- 頁面：`site/relax/index.html`（手寫；改完跑 `python3 tools/sections.py`）。網址加 `#ball` `#peanut` `#roller` `#stick` `#hook` 可直接開指定頁籤。
- 留 email：`worker/relax.js`，名單存在 Durable Object（`relax_leads`）。後台登入後 `GET /api/relax/leads` 下載 CSV。
- 寄信：Resend。驗證 cico.tw 網域後，在 Cloudflare 新增祕密 `RESEND_API_KEY`、變數 `RELAX_MAIL_FROM`（例：`凝聚運動顧問 <hello@cico.tw>`），
  並把 `worker/relax.js` 的 `RELAX_VIDEOS` 五支影片網址填好；三樣都齊了才會寄。之前留下的人用 `POST /api/relax/send`（需登入）補寄。
- 送出後跳燈箱：「影片傳送中...」→ 大按鈕「預約首次體驗」＋小字「把資訊寄給我，我考慮看看」。按小字會打 `/api/relax/optin` 記下同意時間；影片信附預約首次體驗區塊；之後的服務資訊只寄給 CSV「同意收服務資訊」有時間的人才寄服務資訊。
- 事件：切頁籤 `relax_tab`、留 email `video_request`、同意收資訊 `info_optin`、關燈箱 `video_modal_close`（Meta CompleteRegistration，不帶部位）、商城連結 `shop_click`、預約 `booking_click`。
