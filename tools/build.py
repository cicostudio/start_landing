#!/usr/bin/env python3
"""Build the static landing page: src/template.<lang>.html + src/content/<lang>.json -> site/.

Usage:  python3 tools/build.py            (builds zh)
The template holds the approved design; every piece that changes over time
(cases, FAQ, stores, prices, links, tracking IDs) lives in the content JSON,
so edits never touch layout code. A future admin can write the same JSON (or D1)
and reuse these renderers.
"""
from urllib.parse import quote
import hashlib
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
esc = html.escape


def merge(base, over):
    """內容檔繼承：子檔只寫要改的欄位（dict 逐層合併，其餘整個取代）。"""
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def content(name):
    c = json.load(open(os.path.join(ROOT, 'src', 'content', f'{name}.json'), encoding='utf-8'))
    return merge(content(c.pop('extends')), c) if c.get('extends') else c


def load(name):
    c = content(name)
    tpl_name = c['meta'].get('template', 'zh')
    tpl = open(os.path.join(ROOT, 'src', f'template.{tpl_name}.html'), encoding='utf-8').read()
    return tpl, c


# ---------- renderers -------------------------------------------------------

def r_cases(c):
    out = []
    for i, k in enumerate([x for x in c['cases'] if x.get('visible', True)]):
        # Animated AVIF (WebP fallback): always animates, even where phones block video autoplay
        vid = lambda side: (
            f'<picture><source type="image/avif" srcset="assets/media/{k["id"]}-{side}.avif">'
            f'<img src="assets/media/{k["id"]}-{side}.webp" alt="" aria-hidden="true" loading="{"eager" if i == 0 else "lazy"}" decoding="async" '
            f'style="width: 100%; height: 100%; object-fit: cover; display: block"></picture>')
        tag = lambda bg, lab, when, left: (
            f'<span style="position: absolute; left: {left}; top: 12px; display: flex; align-items: center; gap: 6px; '
            f'padding: 3px 10px; border-radius: 999px; background: {bg}; font-size: 12px; font-weight: 700">{lab}'
            f'<span style="font-weight: 400; opacity: .85">{esc(when)}</span></span>')
        title = (f'<span style="color: #F2A48F">{esc(k["spot"])}</span>{esc(k["feel"])}，<br>'
                 f'問題出在<span style="color: #E2C38F">{esc(k["source"])}</span>。')
        label = f'案例 {i + 1}：{k["spot"]}{k["feel"]}，問題出在{k["source"]}。{k["caption"]}'
        out.append(f'''        <div class="case" role="group" aria-roledescription="slide" aria-label="{esc(label)}" data-case="{esc(k["id"])}" style="position: relative; flex: 0 0 100%; aspect-ratio: 4 / 5; color: #F5F4F1; background: #2C2B28">
          <div style="position: absolute; inset: 0; display: flex; gap: 2px"><div style="flex: 1; overflow: hidden">{vid('before')}</div><div style="flex: 1; overflow: hidden">{vid('after')}</div></div>
          {tag('rgba(28,27,25,0.6)', '前', k['before_label'], '10px')}
          {tag('rgba(47,107,85,0.92)', '後', k['after_label'], 'calc(50% + 9px)')}
          <div aria-hidden="true" style="position: absolute; left: 0; right: 0; bottom: 0; height: 50%; background: linear-gradient(180deg, rgba(28,27,25,0) 0%, rgba(28,27,25,0.9) 72%)"></div>
          <div style="position: absolute; left: 20px; right: 20px; bottom: 20px">
            <div style="font-size: 30px; font-weight: 900; line-height: 1.2">{title}</div>
            <div style="font-size: 14px; color: #E4E0D7; margin-top: 10px; line-height: 1.5">{esc(k["caption"])}</div>
          </div>
        </div>''')
    return '\n'.join(out) + '\n      '


def r_case_dots(c):
    n = len([x for x in c['cases'] if x.get('visible', True)])
    return ''.join(
        f'<button type="button" class="case-dot" data-go="{i}" aria-label="看第 {i + 1} 個案例" '
        f'style="flex: 1; height: 36px; padding: 0; border: 0; background: transparent; display: flex; align-items: center">'
        f'<span style="display: block; width: 100%; height: 3px; border-radius: 2px; background: #DCD7CD; overflow: hidden">'
        f'<span class="bar" style="display: block; height: 100%; width: 0; background: #2C2B28"></span></span></button>'
        for i in range(n))


def r_faq(c):
    items = []
    for i, f in enumerate(c['faq']):
        ans = '<br><br>'.join('<br>'.join(esc(l) for l in p.split('\n')) for p in f['a'].split('\n\n'))
        items.append(f'''      <div style="border-top: 1px solid #E4E0D7">
        <button type="button" class="faq-q" id="faq-q{i}" aria-expanded="false" aria-controls="faq-a{i}" style="display: flex; width: 100%; align-items: center; gap: 12px; min-height: 60px; padding: 14px 0; border: 0; background: transparent; text-align: left; color: #2C2B28"><span style="flex: 1; font-size: 17px; font-weight: 700; line-height: 1.45">{esc(f["q"])}</span><span class="faq-sign" aria-hidden="true" style="font-size: 22px; color: #7E6139">+</span></button>
        <div class="faq-a" id="faq-a{i}" role="region" aria-labelledby="faq-q{i}" hidden style="padding: 0 0 20px; font-size: 15px; line-height: 1.75; color: #45433E">{ans}</div>
      </div>''')
    return '<div style="margin-top: 20px; border-bottom: 1px solid #E4E0D7">\n' + '\n'.join(items) + '\n    </div>'


CH = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#7E6139" stroke-width="2" aria-hidden="true"><path d="M9 6l6 6-6 6"></path></svg>'


def r_stores(c):
    """門市卡片：點擊在頁面上展開（不跳出），展開後可直接預約這間；地圖以 iframe 內嵌（展開時才載入）。"""
    rows = []
    for i, s in enumerate(c['stores']):
        pills = ''.join(f'<span style="padding: 2px 8px; border-radius: 999px; background: {bg}; color: {fg}; font-size: 11px; font-weight: 700">{esc(n)}</span>' for n, bg, fg in s['lines'])
        border = '0' if i == 0 else '1px solid #E4E0D7'
        rows.append(f'''<details class="store" data-store="{esc(s["name"])}" style="border-top: {border}">
        <summary style="display: flex; align-items: center; gap: 12px; padding: 18px 16px; cursor: pointer; list-style: none"><span style="flex: 1"><span style="display: block; font-size: 19px; font-weight: 900">{esc(s["name"])}</span><span style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 6px; font-size: 13px; color: #5E5B55">{pills}{esc(s["station"])}・<b style="color: #2F6B55">{esc(s["walk"])}</b></span></span><svg class="store-chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#7E6139" stroke-width="2" aria-hidden="true"><path d="M6 9l6 6 6-6"></path></svg></summary>
        <div style="padding: 0 16px 18px">
          <div style="font-size: 14px; color: #45433E; line-height: 1.6">{esc(s["address"])}</div>
          <div class="store-map" data-map-src="https://www.google.com/maps?q={quote(s["address"])}&hl=zh-TW&z=16&output=embed" style="margin-top: 12px; aspect-ratio: 16 / 10; border-radius: 16px; overflow: hidden; background: #ECE8E0"></div>
          <a href="<!--@booking_url-->" data-cta="store-{esc(s["id"])}" style="display: flex; align-items: center; justify-content: center; height: 48px; margin-top: 14px; border-radius: 24px; background: #2F6B55; color: #F5F4F1; font-size: 16px; font-weight: 700">預約{esc(s["name"][:2])}店</a>
        </div>
      </details>''')
    return '<div style="margin-top: 24px; border-radius: 24px; background: #FBFAF8; border: 1px solid #E4E0D7; overflow: hidden">\n      ' + '\n      '.join(rows) + '\n    </div>'


def r_hero_extra(c):
    """首屏的「服務三步驟＋承諾」（內容檔有 hero.steps 才出現）。步驟可點，捲到體驗流程並記錄 hero_step_click。"""
    h = c.get('hero') or {}
    steps = h.get('steps') or []
    if not steps:
        return ''
    cells = ''.join(
        f'<a href="#process" class="hero-step" data-step="{esc(st["id"])}" style="display: block; padding: 10px 8px; border-radius: 14px; background: rgba(245,244,241,0.10); border: 1px solid rgba(245,244,241,0.18); color: #F5F4F1">'
        f'<span style="display: block; font-size: 11px; font-weight: 700; color: #9FC9B4">{esc(st["n"])}</span>'
        f'<span style="display: block; font-size: 15px; font-weight: 900; margin-top: 2px">{esc(st["title"])}</span>'
        f'<span style="display: block; font-size: 12px; color: #C9C5BC; margin-top: 1px">{esc(st["sub"])}</span></a>'
        for st in steps)
    out = f'\n      <div role="list" aria-label="服務流程" style="display: grid; grid-template-columns: repeat({len(steps)}, 1fr); gap: 6px; margin-top: 16px">{cells}</div>'
    if h.get('promise'):
        out += ('\n      <div style="display: flex; align-items: center; gap: 6px; margin-top: 12px; font-size: 14px; color: #E4E0D7">'
                '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#7FC3A1" stroke-width="2.5" aria-hidden="true"><path d="M5 12l5 5L20 7"></path></svg>'
                f'{esc(h["promise"])}</div>')
    return out


CMP_ICONS = {
    'timer': '<circle cx="12" cy="13" r="8"></circle><path d="M12 9v4l2.5 2M9.5 2h5M12 2v3"></path>',
    'trend': '<path d="M3 17l6-6 4 4 8-8M15 7h6v6"></path>',
    'rest': '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"></path>',
    'massage': '<path d="M8 13V5.5a1.5 1.5 0 013 0V12M11 11V4.5a1.5 1.5 0 013 0V12M14 11.5V6a1.5 1.5 0 013 0v7c0 4-2.5 7-6 7s-5-2-6.5-4.5L3 12.5a1.5 1.5 0 012.5-1.5L8 13"></path>',
    'stretch': '<circle cx="15" cy="4.5" r="2"></circle><path d="M14 8l-3.5 6 4 3v5M10.5 14L5 16M14 8l5.5 3"></path>',
    'spine': '<rect x="8" y="2.5" width="8" height="5" rx="2"></rect><rect x="8" y="9.5" width="8" height="5" rx="2"></rect><rect x="8" y="16.5" width="8" height="5" rx="2"></rect>',
}
LOOP = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#A44A33" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"></path><path d="M20 4v7h-7"></path></svg>'
CHECK = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2F6B55" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="flex: 0 0 18px; margin-top: 3px"><path d="M5 12l5 5L20 7"></path></svg>'


def r_compare(c):
    """你試過的方法 vs 凝聚：每個方法一張卡（上：試過的方法與結果，下：凝聚的做法），最後一張深色卡收在凝聚的三步驟。"""
    rows = c.get('compare') or []
    if not rows:
        return ''
    cards = ''
    for r in rows:
        ico = (f'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#7E6139" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               f'{CMP_ICONS.get(r.get("icon"), "")}</svg>')
        cards += (f'<div class="cmp-card"><div class="cmp-top"><span class="cmp-ico">{ico}</span>'
                  f'<span class="cmp-name"><small>{esc(c.get("compare_label", "你試過"))}</small><b>{esc(r["name"])}</b></span>'
                  f'<span class="cmp-res">{LOOP}{esc(r["result"])}</span></div>'
                  f'<div class="cmp-fix">{CHECK}<span><b>凝聚</b>{esc(r["fix"])}</span></div></div>')
    way = c.get('compare_way')
    if way:
        steps = ''.join(
            f'<div class="cmp-step"><span style="display: block; font-size: 11px; font-weight: 700; color: #9FC9B4">{esc(n)}</span>'
            f'<span style="display: block; font-size: 15px; font-weight: 900; margin-top: 2px">{esc(t)}</span>'
            f'<span style="display: block; font-size: 12px; color: #C9C5BC; margin-top: 1px">{esc(sub)}</span></div>'
            for n, t, sub in way['steps'])
        cards += (f'<div class="cmp-way"><div style="font-size: 12px; font-weight: 700; letter-spacing: 0.12em; color: #9FC9B4">{esc(way["eyebrow"])}</div>'
                  f'<div style="margin-top: 8px; font-size: 21px; font-weight: 900; line-height: 1.4">{way["title"]}</div>'
                  f'<div role="list" class="cmp-steps">{steps}</div></div>')
    return f'<div class="cmp">{cards}</div>'


def r_trust(c):
    t = c.get('trust') or {}
    if not t:
        return ''
    return (f'<div style="display: flex; align-items: center; justify-content: center; gap: 8px; margin-top: 14px; font-size: 13px; color: #E4E0D7">'
            f'<img src="assets/img/{esc(t["photo"])}" alt="" width="28" height="28" style="width: 28px; height: 28px; border-radius: 14px; object-fit: cover; box-shadow: 0 0 0 2px rgba(245,244,241,.35)">'
            f'{esc(t["text"])}</div>')


def r_cross_sell(c):
    """不只一對一：團班課／認證課。有「推薦課程」時做成下拉選單（點開在頁面上展開，不跳出）；沒有就是直接連結。"""
    L = c['links']
    items = c.get('cross_sell') or [
        {'id': 'group', 'name': '結構團班課', 'more_url': L['group_url']},
        {'id': 'cert', 'name': '專業認證課', 'more_url': L['cert_url']},
    ]
    chev_r = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#7E6139" stroke-width="2" aria-hidden="true"><path d="M9 6l6 6-6 6"></path></svg>'
    chev_d = '<svg class="store-chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#7E6139" stroke-width="2" aria-hidden="true"><path d="M6 9l6 6 6-6"></path></svg>'
    rows = []
    for i, it in enumerate(items):
        top = '' if i == 0 else 'border-top: 1px solid #DDD3BF; '
        picks = it.get('picks') or []
        if not picks:
            rows.append(f'<a href="{esc(it["more_url"])}" data-track="xsell_{esc(it["id"])}" target="_blank" rel="noopener" style="display: flex; align-items: center; gap: 12px; padding: 18px 20px; {top}min-height: 44px"><span style="flex: 1; font-size: 15px; font-weight: 700">{esc(it["name"])}</span>{chev_r}</a>')
            continue
        cards = ''
        for p in picks:
            note = f'<span style="display: block; margin-top: 6px; font-size: 13px; color: #5E5B55; line-height: 1.75">{esc(p["note"])}</span>' if p.get('note') else ''
            cards += (f'<a href="{esc(p["url"])}" data-track="xsell_pick" data-course="{esc(p["name"])}" target="_blank" rel="noopener" style="display: flex; align-items: center; gap: 12px; padding: 16px; margin-top: 10px; border-radius: 14px; background: #F7F2E8">'
                      f'<span style="flex: 1"><span style="display: block; font-size: 15px; font-weight: 700; line-height: 1.5">{esc(p["name"])}</span>{note}</span>{chev_r}</a>')
        label = esc(it.get('picks_label', '推薦課程'))
        more = esc(it.get('more_label', '點我看更多課程'))
        rows.append(
            f'<details class="store xsell" data-xsell="{esc(it["id"])}" style="{top}">'
            f'<summary style="display: flex; align-items: center; gap: 12px; padding: 18px 20px; min-height: 44px; cursor: pointer; list-style: none"><span style="flex: 1; font-size: 15px; font-weight: 700">{esc(it["name"])}</span>{chev_d}</summary>'
            f'<div style="padding: 2px 20px 22px"><div style="font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: #7E6139">{label}</div>{cards}'
            + (f'<a href="{esc(it["more_url"])}" data-track="xsell_{esc(it["id"])}" target="_blank" rel="noopener" style="display: inline-block; margin-top: 16px; font-size: 14px; font-weight: 700; color: #7E6139; text-decoration: underline; text-underline-offset: 3px">{more}</a>' if it.get('show_more', True) else '') + '</div>'
            f'</details>')
    return '\n      '.join(rows)


def r_trainers(c):
    if not c.get('trainers'):
        return ''
    cards = ''.join(f'<div style="flex: 0 0 200px"><img src="assets/img/{esc(t["photo"])}" alt="{esc(t["name"])}" loading="lazy" style="display: block; width: 100%; aspect-ratio: 4 / 5; object-fit: cover; border-radius: 22px"><div style="font-size: 17px; font-weight: 900; margin-top: 12px">{esc(t["name"])}</div><div style="font-size: 13px; color: #5E5B55">{esc(t["title"])}</div></div>' for t in c['trainers'])
    return f'''<section data-section="trainers" style="padding: 80px 0 0">
    <div style="padding: 0 16px"><div style="font-size: 12px; font-weight: 700; letter-spacing: 0.12em; color: #7E6139">你的訓練師</div><h2 style="margin: 8px 0 0; font-size: 30px; font-weight: 900; line-height: 1.15; letter-spacing: -0.02em">結構的專業，<br>說到你聽得懂。</h2></div>
    <div style="display: flex; gap: 12px; padding: 28px 16px 0; overflow-x: auto">{cards}</div>
  </section>
  '''


def r_testimonial(c):
    """選手證言：上方圓形頭像可點選切換，下方顯示引言（逗號後換行），自動輪替。"""
    ts = c.get('testimonials') or []
    if not ts:
        return ''
    br = lambda q: esc(q).replace('，', '，<br>')
    avs = ''.join(
        f'<button type="button" class="voice-av" data-voice="{i}" aria-pressed="{"true" if i == 0 else "false"}" aria-label="{esc(t["name"])}">'
        f'<img src="assets/img/{esc(t["photo"])}" alt="" loading="lazy"></button>'
        for i, t in enumerate(ts))
    qs = ''.join(
        f'''<figure class="voice-q" data-voice="{i}"{"" if i == 0 else " hidden"} style="margin: 0">
        <blockquote style="margin: 0; font-size: 22px; font-weight: 900; line-height: 1.5">{br(t["quote"])}</blockquote>
        <figcaption style="margin-top: 16px"><b style="display: block; font-size: 16px">{esc(t["name"])}</b><span style="display: block; font-size: 13px; color: #7E6139; margin-top: 2px">{esc(t["role"])}</span></figcaption>
      </figure>''' for i, t in enumerate(ts))
    return f'''<section data-section="testimonials" style="padding: 80px 16px 0">
    <div style="font-size: 12px; font-weight: 700; letter-spacing: 0.12em; color: #7E6139">他們怎麼說</div>
    <h2 style="margin: 8px 0 0; font-size: 30px; font-weight: 900; line-height: 1.15; letter-spacing: -0.02em">國手與冠軍，<br>也交給凝聚。</h2>
    <div class="voices" style="margin-top: 28px; padding: 28px 22px 30px; border-radius: 28px; background: #ECE4D3; text-align: center">
      <div role="group" aria-label="選擇推薦人" style="display: flex; justify-content: center; gap: 8px">{avs}</div>
      <div aria-hidden="true" style="font-size: 56px; font-weight: 900; line-height: .5; height: 24px; margin-top: 28px; color: #9C7A4B">“</div>
      <div aria-live="polite" style="margin-top: 10px; min-height: 132px">{qs}</div>
    </div>
  </section>
  '''


# ---------- 跑者賽季版（template: race） --------------------------------------

def r_race(c):
    """跑者賽季頁專用區塊（紙感 × 大地彩虹）。內容檔沒有 race 欄位時全部輸出空字串。"""
    R = c.get('race') or {}
    keys = ('race_badge', 'race_h1', 'race_sub', 'race_bar', 'check_top', 'check_mid', 'testimonial_top', 'race_timing',
            'race_offer', 'offer_pill', 'closing_h', 'closing_sub', 'race_script', 'sticky_label', 'hero_cta', 'hero_cta_small', 'hero_hook')
    if not R:
        return {k: '' for k in keys}
    bk, line = c['links']['booking_url'], c['links']['line_url']
    o, ck, cd = R['offer'], R['check'], R['countdown']
    first = esc(c['price']['first'])
    timer = '<b data-d>–</b>天<b data-h>–</b>時<b data-m>–</b>分<b data-s>–</b>秒'
    # 倒數：mode=race 依賽事切換（臺北馬→渣打馬）；mode=deadline 倒數到固定時間
    bar = (f'<div class="blk" id="cdBox"><div class="en">{esc(cd.get("en", "COUNTDOWN"))}</div>'
           f'<div class="cd-h" id="cdH">{esc(cd.get("label", ""))}</div>'
           f'<div class="cd" role="timer" aria-live="off">還剩 {timer}</div>'
           f'<div class="cd-s" id="cdS" hidden></div></div>')
    rows = ''.join(f'<label><input type="checkbox" class="chk-i" value="{esc(i["id"])}"><span>{esc(i["text"])}</span></label>' for i in ck['items'])
    check = f"""<section id="check" data-section="check" data-label="跑姿訊號清單" style="padding: {ck.get('pad', '72px')} 16px 0">
    <div style="font-size: 12px; font-weight: 600; letter-spacing: 0.32em">SELF CHECK</div>
    <h2 style="margin: 10px 0 0; font-size: 28px; font-weight: 900">{ck['title']}</h2>
    <div class="chk" role="group" aria-label="跑姿訊號">{rows}</div>
    <div class="blk" aria-live="polite"><div class="en" id="chkN">勾了 0 個</div><div class="cd-h" id="chkT" style="line-height: 1.5">{esc(ck['results'][0])}</div>
      <a href="{esc(bk)}" data-cta="check" class="btn" style="background: #F5F4F1 !important; color: #2C2B28 !important"><span>{esc(ck.get('cta', '錄下跑姿，看見卡點'))}</span><small style="color: #6F5332">首次體驗 120 分鐘・NT${first}</small></a></div>
    <p style="margin: 12px 0 0; font-size: 12px; line-height: 1.6; color: #8A857B; text-align: center">急性受傷或劇烈疼痛，請先就醫。</p>
  </section>
  """
    top = R.get('check_position') == 'top'
    st = R['stages']
    cards = ''.join(f'<div class="stg" style="--sc: {s["color"]}"><div class="en">{esc(s["en"])}</div><b>{esc(s["name"])}</b><span>{s["what"]}</span></div>' for s in st['items'])
    timing = f"""<section data-section="stages" data-label="跑者四階段" style="padding: 0 16px">
    <div style="font-size: 12px; font-weight: 600; letter-spacing: 0.32em">{esc(st['eyebrow'])}</div>
    <h2 style="margin: 10px 0 0; font-size: 28px; font-weight: 900">{st['title']}</h2>
    <div class="stgs">{cards}</div>
  </section>
  """
    def step(n, s):
        t, sub = s[0], s[1]
        btn = f'<a href="{esc(line)}" data-track="line_click" target="_blank" rel="noopener">{esc(s[2])}</a>' if len(s) > 2 else ''
        return f'<div class="ofr-step"><i>{n}</i><div><b>{esc(t)}</b>{f'<span>{esc(sub)}</span>' if sub else ''}{btn}</div></div>'
    steps = ''.join(step(n, s) for n, s in enumerate(o['steps'], 1))
    offer = f"""<section data-section="offer" data-label="號碼布方案" style="padding: 80px 16px 0">
    <div style="font-size: 12px; font-weight: 600; letter-spacing: 0.32em">RUNNER PLAN</div>
    <h2 style="margin: 10px 0 0; font-size: 28px; font-weight: 900">{o['title']}</h2>
    <div class="blk" style="margin-top: 24px; padding: 30px 18px 22px">
      <div class="scr" id="scr" tabindex="0" role="button" aria-label="刮開看跑者方案價格（按 Enter 直接顯示）">
        <div class="scr-price" aria-hidden="true"><span style="font-family: var(--fe); font-size: 44px; font-weight: 800; color: #D9C29A">NT${esc(o['price'])}</span><span style="font-size: 17px; font-weight: 700; color: #C9C5BC">／{esc(o['hours'])}</span></div>
        <canvas aria-hidden="true"></canvas>
        <div class="scr-hint" aria-hidden="true"><svg width="34" height="34" viewBox="0 0 24 24" fill="#F5F4F1" stroke="#2C2B28" stroke-width="1.3" stroke-linejoin="round"><path d="M9 11V4.8a1.6 1.6 0 013.2 0V10l.1-1.2a1.6 1.6 0 013.1.3l.1.9.2-.6a1.5 1.5 0 012.9.5V14c0 4-2.6 7-6.4 7-2.4 0-4-1-5.3-3L4.3 14a1.5 1.5 0 012.4-1.8L9 14.6z"/></svg></div>
      </div>
      <div class="ofr-steps">{steps}</div>
      <a href="{esc(bk)}" data-cta="offer" class="btn" style="background: #F5F4F1 !important; color: #2C2B28 !important"><span>先預約首次體驗</span><small style="color: #6F5332">{esc(c['price']['reschedule'])}</small></a>
      <div style="margin-top: 12px; font-size: 12px; line-height: 1.6; color: #A9A49A">{esc(o['fine'])}</div>
    </div>
  </section>
  """
    cfg = json.dumps({'cd': cd, 'events': R.get('events', []), 'res': ck['results']}, ensure_ascii=False)
    script = """<script>
(function () {
  var C = %s, DAY = 864e5, box = document.getElementById('cdBox');
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function at(s) { return new Date(s).getTime(); }
  // 每場賽事的「賽前調整最佳時機」到賽前一天 00:00 為止（賽前一天不做大調整）
  function target(now) {
    if (C.cd.mode === 'deadline') { var t = at(C.cd.until); return t > now ? { t: t, h: C.cd.label, s: C.cd.note, mini: C.cd.mini } : null; }
    for (var i = 0; i < C.events.length; i++) {
      var e = C.events[i], t = at(e.date + 'T00:00:00+08:00') - DAY;
      if (t > now) return { t: t, h: e.short + '賽前調整最佳時機！', mini: e.short + '賽前調整最佳時機' };
    }
    return null;
  }
  var miniL = document.querySelector('[data-cd-label] small'), mini = document.querySelector('[data-cd-mini]');
  function tick() {
    var now = Date.now(), T = target(now);
    if (!T) { if (box) box.hidden = true; if (mini) mini.parentNode.hidden = true; return; }
    var r = Math.max(0, Math.floor((T.t - now) / 1000)), d = Math.floor(r / 86400), h = Math.floor(r %% 86400 / 3600), m = Math.floor(r %% 3600 / 60), s = r %% 60;
    if (box) {
      document.getElementById('cdH').textContent = T.h; var S = document.getElementById('cdS'); S.textContent = T.s || ''; S.hidden = !T.s;
      box.querySelector('[data-d]').textContent = d; box.querySelector('[data-h]').textContent = pad(h);
      box.querySelector('[data-m]').textContent = pad(m); box.querySelector('[data-s]').textContent = pad(s);
    }
    if (mini) { miniL.textContent = T.mini; mini.innerHTML = d + '<i>天</i>' + pad(h) + '<i>時</i>' + pad(m) + '<i>分</i>' + pad(s) + '<i>秒</i>'; }
  }
  tick(); setInterval(tick, 1000);
  var boxes = document.querySelectorAll('.chk-i');
  function upd(e) {
    var n = 0; boxes.forEach(function (b) { if (b.checked) n++; });
    document.getElementById('chkN').textContent = '勾了 ' + n + ' 個';
    document.getElementById('chkT').textContent = C.res[n >= 3 ? 2 : n >= 1 ? 1 : 0];
    if (e && e.target.checked && window.track) track('check_tick', { signal: e.target.value, count: n });
  }
  boxes.forEach(function (b) { b.addEventListener('change', upd); });
  // 刮刮卡：抹開金箔看到跑者價
  var sc = document.getElementById('scr');
  if (sc) {
    var cv = sc.querySelector('canvas'), cx = cv.getContext('2d'), done = false, down = false, last = null, touched = false, moves = 0;
    function paint() {
      var w = sc.clientWidth, h = sc.clientHeight, r = window.devicePixelRatio || 1;
      cv.width = w * r; cv.height = h * r; cx.setTransform(r, 0, 0, r, 0, 0);
      var g = cx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#E2BE74'); g.addColorStop(.45, '#B08A55'); g.addColorStop(.55, '#D9C29A'); g.addColorStop(1, '#9C7A4B');
      cx.globalCompositeOperation = 'source-over'; cx.fillStyle = g; cx.fillRect(0, 0, w, h);
      for (var i = 0; i < w * h / 90; i++) { cx.fillStyle = 'rgba(255,255,255,' + Math.random() * .16 + ')'; cx.fillRect(Math.random() * w, Math.random() * h, 1.2, 1.2); }
      cx.fillStyle = '#4A3720'; cx.font = '900 19px "Noto Sans TC",sans-serif'; cx.textAlign = 'center'; cx.textBaseline = 'middle';
      cx.fillText('刮開看優惠', w / 2, h / 2);
    }
    function pos(e) { var b = cv.getBoundingClientRect(); return { x: e.clientX - b.left, y: e.clientY - b.top }; }
    function line(a, b) { cx.globalCompositeOperation = 'destination-out'; cx.lineWidth = 34; cx.lineCap = 'round'; cx.beginPath(); cx.moveTo(a.x, a.y); cx.lineTo(b.x, b.y); cx.stroke(); }
    function cleared() {
      var d = cx.getImageData(0, 0, cv.width, cv.height).data, n = 0, t = 0;
      for (var i = 3; i < d.length; i += 64) { t++; if (d[i] < 40) n++; }
      return n / t;
    }
    function burst() {
      var C7 = ['#A8432F', '#C77B3B', '#D2A645', '#6E8B57', '#3F7C73', '#3E5B78', '#6C5486'];
      for (var i = 0; i < 21; i++) {
        var s = document.createElement('i'), a = Math.random() * Math.PI * 2, d = 50 + Math.random() * 70;
        s.className = 'scr-dot'; s.style.background = C7[i %% 7];
        s.style.setProperty('--x', Math.cos(a) * d + 'px'); s.style.setProperty('--y', Math.sin(a) * d * .7 + 'px');
        sc.appendChild(s); setTimeout(function (n) { return function () { n.remove(); }; }(s), 900);
      }
    }
    function reveal(how) {
      if (done) return; done = true; sc.classList.add('open');
      burst(); if (window.track) track('scratch_reveal', { how: how });
    }
    function start(e) { if (done) return; down = true; last = pos(e); if (!touched) { touched = true; sc.classList.add('touched'); } cv.setPointerCapture && cv.setPointerCapture(e.pointerId); }
    function move(e) { if (!down || done) return; e.preventDefault(); var p = pos(e); line(last, p); last = p; if (++moves %% 8 === 0 && cleared() > .45) reveal('scratch'); }
    function end() { if (down && !done && cleared() > .45) reveal('scratch'); down = false; }
    cv.addEventListener('pointerdown', start); cv.addEventListener('pointermove', move);
    cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end); cv.addEventListener('pointerleave', end);
    sc.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); reveal('key'); } });
    paint();
    window.addEventListener('resize', function () { if (!done && !touched) paint(); });
  }
})();
</script>""" % cfg
    return {
        'race_badge': esc(R['badge']), 'race_h1': R['h1'], 'race_sub': R['sub'], 'race_bar': bar,
        'check_top': check if top else '', 'check_mid': '' if top else check,
        'testimonial_top': r_testimonial(c) if c['meta'].get('testimonial_position') == 'after_hero' else '',
        'race_timing': timing, 'race_offer': offer, 'offer_pill': esc(o['pill']),
        'closing_h': R['closing'][0], 'closing_sub': R['closing'][1], 'race_script': script,
        'sticky_label': esc(cd.get('mini', '')),
        'hero_cta': esc(R.get('cta') or f"預約首次體驗 NT${first}"),
        'hero_cta_small': R.get('cta_small') or f"<s>原價 NT${esc(c['price']['regular'])}</s>・120 分鐘・{esc(c['price']['reschedule'])}",
        'hero_hook': (f'<a href="#{esc(R["hook"]["to"])}" class="hook">{esc(R["hook"]["text"])}<span aria-hidden="true">↓</span></a>' if R.get('hook') else ''),
    }


def r_head(c):
    m, t = c['meta'], c['tracking']
    url = m['site_url'].rstrip('/') + m['path']
    og = m['site_url'].rstrip('/') + '/one/' + m['og_image']   # 素材都放在主版 /one/ 底下
    robots = '' if m.get('indexable') else '<meta name="robots" content="noindex">\n'
    ld = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'Organization', '@id': '#org', 'name': '凝聚運動顧問', 'alternateName': 'Cohesion Sports Consulting', 'foundingDate': '2018', 'url': url},
            {'@type': 'Service', 'name': '一對一結構調整 × 功能整合', 'provider': {'@id': '#org'},
             'offers': {'@type': 'Offer', 'name': '首次體驗 120 分鐘', 'price': c['price']['first'].replace(',', ''), 'priceCurrency': 'TWD'}},
        ] + [
            {'@type': 'SportsActivityLocation', 'name': f'凝聚運動顧問 {s["name"]}', 'parentOrganization': {'@id': '#org'},
             'hasMap': s['map_url'], 'address': {'@type': 'PostalAddress', 'addressLocality': s['city'], 'addressCountry': 'TW'}}
            for s in c['stores']
        ] + [
            {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': f['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': f['a'].replace('\n', '')}} for f in c['faq']]}
        ]}
    cfg = {'ga4': t['ga4'], 'pixel': t['meta_pixel'], 'lineTag': t['line_tag'], 'page': m['page_id'], 'booking': c['links']['booking_url']}
    return f'''<!doctype html>
<html lang="{m['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(m['title'])}</title>
<meta name="description" content="{esc(m['description'])}">
{robots}<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="zh_TW">
<meta property="og:title" content="{esc(m['title'])}">
<meta property="og:description" content="{esc(m['description'])}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(og)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#2C2B28">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;700;900&family=Noto+Sans+TC:wght@400;700;900&display=swap" rel="stylesheet">
<link rel="preload" as="image" href="assets/img/{c['images']['hero_images'][0]}" fetchpriority="high">
<link rel="stylesheet" href="assets/site.css">
<script>window.SITE={json.dumps(cfg)};</script>
<script async src="https://www.googletagmanager.com/gtag/js?id={t['ga4']}"></script>
<script src="assets/track.js"></script>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'''


def r_hero_slides(c):
    imgs = c['images']['hero_images']
    return ''.join(
        f'<img class="hero-slide{" on" if i == 0 else ""}" src="assets/img/{esc(f)}" alt=""'
        + (' fetchpriority="high"' if i == 0 else ' loading="lazy"') + '>'
        for i, f in enumerate(imgs))


def r_foot(c):
    return '<script src="assets/app.js" defer></script>\n</body>\n</html>\n'


def version_assets(text):
    """Append ?v=<content hash> to every local asset URL so browsers never keep a stale copy."""
    def sub(m):
        path = m.group(2)
        f = os.path.join(ROOT, 'site', 'one', path.replace('/one/', '', 1) if path.startswith('/one/') else path)
        if not os.path.isfile(f):
            return m.group(0)
        h = hashlib.sha1(open(f, 'rb').read()).hexdigest()[:8]
        return f'{m.group(1)}{path}?v={h}'
    return re.sub(r'((?:src|srcset|href|poster|data-src|data-anim)="|og:image" content="[^"]*?/)((?:/one/)?assets/[^"?#]+)', sub, text)


def apply_overrides(out, c):
    """分支頁的文案覆寫：只換文字，版面與模組完全共用主版。"""
    for old, new in c.get('text_overrides', []):
        assert old in out, f'override not found: {old[:40]}'
        out = out.replace(old, new)
    # 「是不是你」泡泡：依原句找到那一則，換掉身份與句子（重複的動畫副本一起換）
    for old_text, role, text in c.get('bubbles', []):
        pat = r'>[^<]{1,12}(</div><div style="font-size: 18px[^"]*">)' + re.escape(old_text) + '<'
        out, n = re.subn(pat, lambda m: '>' + esc(role) + m.group(1) + esc(text) + '<', out)
        assert n, f'bubble not found: {old_text}'
    return out


def build(name='zh'):
    tpl, c = load(name)
    # 選手證言位置：after_wall（是不是你之後）／after_cases（案例之後）／預設（價格之後）
    pos = c['meta'].get('testimonial_position', 'after_cases' if c['meta'].get('testimonial_after_cases') else 'after_price')
    vals = {
        'head': r_head(c), 'foot': r_foot(c),
        'cases': r_cases(c), 'case_dots': r_case_dots(c), 'faq': r_faq(c), 'stores': r_stores(c), 'cross_sell': r_cross_sell(c), 'hero_extra': r_hero_extra(c),
        'hero_class': (' class="hero-compact"' if (c.get('hero') or {}).get('steps') else ''),
        'trainers': r_trainers(c), 'hero_slides': r_hero_slides(c),
        'compare': r_compare(c), 'trust': r_trust(c),
        'price_first': esc(c['price']['first']),
        'testimonial': r_testimonial(c) if pos == 'after_price' else '',
        'testimonial_early': r_testimonial(c) if pos == 'after_cases' else '',
        'testimonial_after_wall': r_testimonial(c) if pos == 'after_wall' else '',
        'price_regular': esc(c['price']['regular']), 'reschedule': esc(c['price']['reschedule']),
        **r_race(c),
        **{k: esc(v) for k, v in c['links'].items()},
        **{k: esc(v) for k, v in c['images'].items() if isinstance(v, str)},
    }
    out = re.sub(r'<!--@(\w+)-->', lambda m: vals[m.group(1)], tpl)
    out = out.replace('<!--@booking_url-->', esc(c['links']['booking_url']))   # 模組內的預約連結
    out = apply_overrides(out, c)
    page_dir = c['meta']['path'].strip('/')          # one / run / …
    if page_dir != 'one':
        # 共用主版的素材與隱私權頁，不複製檔案
        out = re.sub(r'((?:src|srcset|href|poster|data-src|data-anim)=")(assets/|favicon\.svg|privacy\.html)', r'\1/one/\2', out)
    out = version_assets(out)
    left = re.findall(r'<!--@\w+-->', out)
    assert not left, left
    rel = f'{page_dir}/index.html'
    os.makedirs(os.path.dirname(os.path.join(ROOT, 'site', rel)), exist_ok=True)
    open(os.path.join(ROOT, 'site', rel), 'w', encoding='utf-8').write(out)
    print('built site/' + rel, len(out), 'bytes')
    # 不開放索引的頁（廣告測試頁）不放進 sitemap
    return c['meta']['site_url'].rstrip('/') + c['meta']['path'] if c['meta'].get('indexable') else None


# 線上版已直接改在 site/ 的頁面：不從 src/ 重新產生，否則會把線上內容蓋回舊版。
# /race/ 從「台北馬賽後恢復版」（#11）起屬於這一類；zh-race.json 仍是 race-check、race-pb 的母版。
HAND_EDITED = {'zh-race'}


def build_all():
    names = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'src', 'content'))
                   if f.endswith('.json') and f[:-5] not in HAND_EDITED)
    urls = [u for u in (build(n) for n in names) if u]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += ''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n'
    open(os.path.join(ROOT, 'site', 'sitemap.xml'), 'w', encoding='utf-8').write(sm)


def stamp_handwritten():
    """手寫頁（/yuanli/、/rejoin/、/certification/…）引用的共用 JS 也加上 ?v=，
    否則 /one/assets/* 有一年的瀏覽器快取，追蹤碼改了也不會生效。"""
    def sub(m):
        f = os.path.join(ROOT, 'site', m.group(2).lstrip('/'))
        h = hashlib.sha1(open(f, 'rb').read()).hexdigest()[:8]
        return f'{m.group(1)}{m.group(2)}?v={h}"'
    for d in sorted(os.listdir(os.path.join(ROOT, 'site'))):
        f = os.path.join(ROOT, 'site', d, 'index.html')
        if not os.path.isfile(f):
            continue
        t = open(f, encoding='utf-8').read()
        n = re.sub(r'(src=")(/one/assets/(?:track|app)\.js)(?:\?v=[0-9a-f]+)?"', sub, t)
        if n != t:
            open(f, 'w', encoding='utf-8').write(n)


if __name__ == '__main__':
    build_all()
    stamp_handwritten()
    # 後台「在哪裡跳出？」的區塊清單跟著頁面一起更新
    import subprocess, sys
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'sections.py')], check=True)
