/**
 * 把 Meta 廣告的數字歸到頁面
 * ---------------------------------------------------------------------------
 * metaReport 會給每支廣告的 page（照廣告的到達網址對應；對應不到是空字串）。
 * 這裡依「目前看的頁面」挑出該算進漏斗的廣告：
 *   - 選了單一頁面：只算連到這一頁的廣告
 *   - 全部頁面：算連到這條產品線任一頁的廣告
 *   - 連到站外、短網址、多個頁面或讀不到網址的廣告 → unmatched，不進任何頁面的漏斗
 */
export function sumAds(list) {
  const t = { impressions: 0, reach: 0, clicks: 0, spend: 0, n: 0 };
  (list || []).forEach((x) => { t.impressions += x.impressions; t.reach += x.reach; t.clicks += x.clicks; t.spend += x.spend; t.n++; });
  return t;
}

export function adsForPage(m, pages, page, camp) {
  const inScope = (x) => (page ? x.page === page : pages.includes(x.page)) && (!camp || x.camp === camp);
  const cur = (m && m.ads) || [], prev = (m && m.ads_prev) || [];
  return {
    cur: sumAds(cur.filter(inScope)),
    prev: sumAds(prev.filter(inScope)),
    unmatched: sumAds(cur.filter((x) => !x.page && (!camp || x.camp === camp))),
    otherPages: sumAds(cur.filter((x) => x.page && !inScope(x) && (!camp || x.camp === camp))),
  };
}
