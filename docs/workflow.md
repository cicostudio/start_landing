# 開發與上線流程

```
開分支 → 修改 → 開 PR → 自動檢查＋預覽網址 → cico 確認 → 合併 → 自動上線
```

## cico 要做的事
1. 說要改什麼。
2. 打開 PR 裡的預覽網址，用手機看一次。網址後面要加上頁面路徑，例如 `/one/`。PR 每次修改後，留言裡的網址會換成新的，請點最新的那個。
3. 可以就說「上線」，不行就說哪裡要改。

## 在本機開發
需要 Node.js 22 以上、Python 3.12 以上。

```bash
git clone https://github.com/cicostudio/start_landing.git   # 只有第一次
cd start_landing
npm install                     # 第一次，或 package.json 有變動時

git switch main && git pull     # 每次開始前先更新
git switch -c 這次要改的事       # 開分支，例如 update-price
npm run dev                     # 開 http://localhost:8787/one/ 預覽
npm run build                   # 改了 src/ 之後重新產生頁面
npm run check                   # 送出前檢查
git add -A && git commit -m "說明改了什麼"
git push -u origin HEAD         # 再到 GitHub 開 PR
```

要在本機登入後台，新增 `.dev.vars`，內容是 `ADMIN_PASSWORD="自訂"`。這個檔不會被 commit。

## 自動檢查（`.github/workflows/check.yml`）
- 後台統計的測試
- 後台「在哪裡跳出？」的區塊清單跟頁面一致
- Worker 能不能正常打包
- `site/` 的頁面跟 `src/` 同步，避免下次產生時把線上內容蓋掉

## 上線後出問題
1. 在 GitHub 打開剛合併的 PR，按 **Revert**，再合併產生的 PR，網站就會回到上一版。
2. 很急的話：Cloudflare → Workers → start-landing → Deployments，對上一版按 **Rollback**。之後仍要做第 1 步，否則下次合併會把問題帶回來。

兩種方式都只回復程式碼與頁面，不會回復資料庫內容。
