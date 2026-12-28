/* Marketing tags + first-party attribution. Loaded in <head>; exposes window.track(). */
(function () {
  var S = window.SITE || {};
  // 本機與預覽網址（*.workers.dev）不送 GA4／Meta／LINE，測試點擊才不會混進廣告數據。
  // 第一方事件照送，但寫進各自的測試資料庫，不會進正式後台。
  var TEST = /(^localhost|^[\d.]+|\.local|\.workers\.dev)$/.test(location.hostname);
  if (TEST) {
    if (S.ga4) window['ga-disable-' + S.ga4] = true;
    S = Object.assign({}, S, { ga4: '', pixel: '', lineTag: '' });
  }
  var LS = { get: function (k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
             set: function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} } };

  // ---- attribution: first touch + last touch, 90 days -------------------
  var q = new URLSearchParams(location.search), now = Date.now(), DAY = 864e5;
  var KEYS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'fbclid', 'gclid', 'ttclid'];
  var hit = {}; KEYS.forEach(function (k) { if (q.get(k)) hit[k] = q.get(k); });
  if (!hit.utm_source && document.referrer && document.referrer.indexOf(location.host) < 0) {
    try { hit.ref = new URL(document.referrer).hostname; } catch (e) {}
  }
  var vid = LS.get('nj_vid');
  if (!vid) { vid = (crypto.randomUUID ? crypto.randomUUID() : String(now) + Math.random().toString(16).slice(2)); LS.set('nj_vid', vid); }
  var first = LS.get('nj_first');
  if (!first || now - first.t > 90 * DAY) { first = { t: now, p: hit }; LS.set('nj_first', first); }
  var last = LS.get('nj_last');
  if (Object.keys(hit).length || !last || now - last.t > 90 * DAY) { last = { t: now, p: hit }; LS.set('nj_last', last); }
  window.NJ_ATTR = { vid: vid, first: first.p, last: last.p };

  // ---- GA4 ---------------------------------------------------------------
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { dataLayer.push(arguments); };
  if (S.ga4) { gtag('js', new Date()); gtag('config', S.ga4, { page_type: S.page }); }
  // GA4 client id → passed to LIFF so both pages count as the same visitor
  if (S.ga4) gtag('get', S.ga4, 'client_id', function (id) { if (id) window.NJ_ATTR.gcid = id; });

  // ---- Meta Pixel --------------------------------------------------------
  if (S.pixel) {
    !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', S.pixel, { external_id: vid });
    fbq('track', 'PageView');
  }

  // ---- LINE Tag ----------------------------------------------------------
  if (S.lineTag) {
    (function(g,d,o){g._ltq=g._ltq||[];g._lt=g._lt||function(){g._ltq.push(arguments)};var h=location.protocol==='https:'?'https://d.line-scdn.net':'http://d.line-cdn.net';var s=d.createElement('script');s.async=1;s.src=o||h+'/n/line_tag/public/release/v1/lt.js';var t=d.getElementsByTagName('script')[0];t.parentNode.insertBefore(s,t);})(window,document);
    _lt('init', { customerType: 'lap', tagId: S.lineTag });
    _lt('send', 'pv', [S.lineTag]);
  }


  // ---- 第一方收集（後台 cico.tw/admin 的數據來源）--------------------------
  // 送到同網域 /api/e，不經第三方，所以廣告攔截器通常不會擋。
  // 在後台勾「這台裝置不計入」會設定 nj_optout，自己測試時不會灌水。
  var OPT = false; try { OPT = !!localStorage.getItem('nj_optout'); } catch (e) {}
  var Q = [], flushT = null;
  function flush() {
    clearTimeout(flushT); flushT = null;
    if (!Q.length || OPT) { Q = []; return; }
    var body = JSON.stringify(Q); Q = [];
    try {
      if (navigator.sendBeacon && navigator.sendBeacon('/api/e', new Blob([body], { type: 'text/plain' }))) return;
    } catch (e) {}
    try { fetch('/api/e', { method: 'POST', body: body, keepalive: true, headers: { 'Content-Type': 'text/plain' } }); } catch (e) {}
  }
  function push(ev, now) { ev.sid = SID; ev.vid = vid; ev.page = S.page; Q.push(ev); if (now) flush(); else if (!flushT) flushT = setTimeout(flush, 1500); }
  // 工作階段：同一個分頁 30 分鐘內算同一次造訪
  var SID, ss = null;
  try { ss = JSON.parse(sessionStorage.getItem('nj_sid') || 'null'); } catch (e) {}
  var newSession = !ss || now - ss.t > 30 * 60e3 || Object.keys(hit).length > 0 && ss.p !== S.page;
  SID = newSession ? (crypto.randomUUID ? crypto.randomUUID() : String(now) + Math.random().toString(16).slice(2)) : ss.id;
  function touch() { try { sessionStorage.setItem('nj_sid', JSON.stringify({ id: SID, t: Date.now(), p: S.page })); } catch (e) {} }
  touch();
  if (newSession) push({ n: 'session_start', a: hit }, true);
  // 停留時間（只算畫面在前景的時間）、10 秒標記、離開時停在哪一屏
  var shown = document.visibilityState === 'visible' ? Date.now() : 0, acc = 0, pinged = false;
  function engaged() { return acc + (shown ? Date.now() - shown : 0); }
  function currentSection() {
    var el = document.elementFromPoint(innerWidth / 2, innerHeight / 2);
    var sec = el && el.closest && el.closest('section[data-section],[data-block]');
    return sec ? sec.getAttribute('data-section') : null;
  }
  function scrollPct() { var h = document.documentElement; return Math.min(100, Math.round((h.scrollTop + innerHeight) / h.scrollHeight * 100)); }
  // ---- Meta 再行銷名單用的自訂事件（每次造訪各送一次）----------------------
  //   EngagedVisit：畫面停留滿 10 秒，或有任何點擊／展開（＝沒跳出的人）
  //   ViewPrice：  看到價格區
  // 在 Meta 用這兩個事件建自訂受眾，名單只留真的看過內容的人。後台勾「不計入」的裝置不送。
  var INTERACT = { booking_click: 1, line_click: 1, faq_open: 1, store_expand: 1, store_map_click: 1, xsell_expand: 1, xsell_pick: 1,
    case_view: 1, testimonial_view: 1, xsell_group: 1, xsell_cert: 1, hero_step_click: 1, check_tick: 1, scratch_reveal: 1, what_expand: 1,
    ui_click: 1, nav_hub: 1, bodymap_select: 1, plan_click: 1, sticky_plan_click: 1, offer_click: 1, instructor_cv_open: 1, instructor_swipe: 1 };
  var MARK = {};
  try { MARK = JSON.parse(sessionStorage.getItem('nj_mark') || '{}'); if (MARK.sid !== SID) MARK = { sid: SID }; } catch (e) { MARK = { sid: SID }; }
  function once(key, fn) {
    if (MARK[key] || OPT) return;
    MARK[key] = 1;
    try { sessionStorage.setItem('nj_mark', JSON.stringify(MARK)); } catch (e) {}
    fn();
  }
  function metaCustom(name, p) {
    if (!window.fbq) return;
    try { fbq('trackCustom', name, Object.assign({ page_type: S.page }, p || {}), { eventID: name + '_' + SID }); } catch (e) {}
  }
  function engagedVisit(trigger) {
    once('ev', function () {
      metaCustom('EngagedVisit', { trigger: trigger });
      try { gtag('event', 'engaged_visit', { trigger: trigger, page_type: S.page }); } catch (e) {}
      if (window.NJ_DEBUG) console.log('[track] EngagedVisit', trigger);
    });
  }
  setInterval(function () {
    if (!pinged && engaged() >= 10000) { pinged = true; push({ n: 'ping', ms: engaged(), scroll: scrollPct() }, true); }
    if (engaged() >= 10000) engagedVisit('time_10s');
  }, 2000);
  function leave() {
    if (shown) { acc += Date.now() - shown; shown = 0; }
    touch();
    push({ n: 'exit', ms: acc, scroll: scrollPct(), k: currentSection() }, true);
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') leave(); else shown = Date.now();
  });
  window.addEventListener('pagehide', function () { if (shown) leave(); });
  var KEYOF = { section_view: 'section', scroll_depth: 'percent', booking_click: 'cta_location', faq_open: 'question',
    store_expand: 'store', store_map_click: 'store', xsell_pick: 'course', xsell_expand: 'course_type',
    case_view: 'case_id', testimonial_view: 'name', hero_step_click: 'step', check_tick: 'signal', scratch_reveal: 'how',
    ui_click: 'el', bodymap_select: 'part', plan_click: 'cta_location', offer_click: 'cta_location', instructor_cv_open: 'instructor', instructor_swipe: 'instructor', animation_toggle: 'state' };

  // ---- one call for every event -----------------------------------------
  // opts.meta  = Meta standard event name (or 'custom:Name')
  // opts.line  = LINE conversion type
  var lastTrack = 0;
  window.track = function (name, params, opts) {
    params = params || {}; opts = opts || {};
    if (name !== 'section_view' && name !== 'scroll_depth' && name !== 'ui_click') lastTrack = Date.now();
    params.page_type = S.page;
    try { gtag('event', name, Object.assign({ transport_type: 'beacon' }, params)); } catch (e) {}
    if (opts.meta && window.fbq) {
      if (opts.meta.indexOf('custom:') === 0) fbq('trackCustom', opts.meta.slice(7), params);
      else fbq('track', opts.meta, params);
    }
    if (opts.line && window._lt && S.lineTag) _lt('send', 'cv', { type: opts.line }, [S.lineTag]);
    try { var kk = KEYOF[name]; push({ n: name, k: kk ? params[kk] : (params.link_url || null) }, name === 'booking_click'); } catch (e) {}
    if (INTERACT[name]) engagedVisit('interaction');
    if (name === 'section_view' && /^(price|signup|[a-z]+-price)$/.test(params.section || '')) once('vp', function () {
      metaCustom('ViewPrice');
      if (window.NJ_DEBUG) console.log('[track] ViewPrice');
    });
    if (window.NJ_DEBUG) console.log('[track]', name, params, opts);
  };

  // ---- 補漏：任何點擊若沒有專屬事件，記一筆 ui_click（區塊｜按鈕文字），後台「互動明細」看得到每個元素 ----
  var SEL = 'a[href],button,summary,label,input,select,[role=button],[role=tab],[data-track],[onclick],canvas';
  document.addEventListener('click', function (e) {
    var el = e.target && e.target.closest && e.target.closest(SEL);
    if (!el) return;
    if (el.matches('input[type=checkbox],input[type=radio]') && el.closest('label')) return;  // label 那次已算
    var t0 = Date.now();
    setTimeout(function () {
      if (lastTrack >= t0) return;  // 已有專屬事件
      var sec = el.closest('[data-section]');
      var s = sec ? sec.getAttribute('data-section') : (location.hash.slice(1) || 'page');
      var lab = el.getAttribute('data-track') || el.getAttribute('aria-label') || (el.innerText || el.value || el.getAttribute('alt') || el.tagName).replace(/\s+/g, ' ').trim();
      if (el.matches('summary') && el.parentElement && el.parentElement.open === false) lab += '（收合）';
      var box = el.matches('input[type=checkbox]') ? el : (el.matches('label') && el.control && el.control.type === 'checkbox' ? el.control : null);
      if (box && !box.checked) lab += '（取消）';
      window.track('ui_click', { el: (s + '｜' + lab).slice(0, 100), link_url: el.getAttribute('href') || '' });
    }, 400);
  }, true);
})();
