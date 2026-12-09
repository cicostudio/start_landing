/**
 * 把 Meta 廣告的數字歸到頁面
 * ---------------------------------------------------------------------------
 * metaReport 給每支廣告一個 alloc：{ page_id: 比例 }。
 *   via=url          到達網址就是這一頁（最準）
 *   via=utm_content  造訪帶的 utm_content 是這支廣告的編號（準）
 *   via=campaign     讀不到網址，但同活動的造訪 90% 以上落在這一頁
 *   via=split        讀不到網址，同活動造訪分散在多頁 → 依造訪比例拆（估算）
 *   alloc 空的       完全對應不到 → 不算進任何頁面
 */
export function sumAds(list, share) {
  const t = { impressions: 0, reach: 0, clicks: 0, spend: 0, n: 0, est: 0 };
  (list || []).forEach((x) => {
    const f = share ? share(x) : 1;
    if (!f) return;
    t.impressions += x.impressions * f; t.reach += x.reach * f; t.clicks += x.clicks * f; t.spend += x.spend * f; t.n++;
    if (x.via === 'split') t.est++;
  });
  for (const k of ['impressions', 'reach', 'clicks']) t[k] = Math.round(t[k]);
  t.spend = Math.round(t.spend * 100) / 100;
  return t;
}

export function adsForPage(m, pages, page, camp) {
  const share = (x) => {
    if (camp && x.camp !== camp) return 0;
    const a = x.alloc || (x.page ? { [x.page]: 1 } : {});
    if (page) return a[page] || 0;
    return pages.reduce((s, p) => s + (a[p] || 0), 0);
  };
  const cur = (m && m.ads) || [], prev = (m && m.ads_prev) || [];
  const none = (x) => !Object.keys(x.alloc || (x.page ? { [x.page]: 1 } : {})).length && (!camp || x.camp === camp);
  return { cur: sumAds(cur, share), prev: sumAds(prev, share), unmatched: sumAds(cur.filter(none)) };
}
