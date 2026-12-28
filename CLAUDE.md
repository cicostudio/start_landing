# start_landing 開發規則

cico.tw 的落地頁與行銷後台（Cloudflare Worker `start-landing`）。跟 cico 用繁體中文溝通。

**合併到 `main` 就等於上線**：Cloudflare 會自動部署到 cico.tw。

## 每次修改
1. 從最新的 `main` 開分支，不要直接 push 到 `main`。
2. 改完跑 `npm run build`，把產生的檔案一起 commit，再跑 `npm run check`。
3. 開 PR，附上 Cloudflare 留言裡的預覽網址加上改動的頁面路徑（例如 `/one/`）。
4. **cico 看過預覽並說可以，才能合併。**
5. 合併後打開 cico.tw 上改動的頁面確認。出問題就 revert 那個 PR，不要在正式站上邊改邊試。

## 容易踩到的地方
- 多數頁面由 `src/` 產生，不要直接改 `site/<頁面>/index.html`。例外（直接改 `site/`）：`race`、`certification`、`yuanli`、`rejoin`、`relax`。
- `race` 列在 `tools/build.py` 的 `HAND_EDITED`。拿掉它，線上頁面會被蓋回舊版。
- 本機與 `*.workers.dev` 不送 GA4／Meta／LINE（見 `track.js` 開頭），第一方事件寫進各自的測試資料庫。所以廣告事件只能上線後在 cico.tw 驗證。
- 預覽版沒有正式的祕密（後台密碼、LINE、Meta）；`/admin/` 在預覽版登不進去是正常的。
- 預覽版的預約按鈕連到**正式**預約系統，測試時不要真的完成預約。
- 這個 repo 是公開的：祕密只放 Cloudflare，本機放 `.dev.vars`；不要 commit LINE UID 或客人資料。
- 改 Durable Object 的資料表結構前先問 cico，那是正式統計資料，revert 程式碼救不回資料。

指令與回復步驟見 `docs/workflow.md`，各頁面與後台的說明見 `README.md`。
