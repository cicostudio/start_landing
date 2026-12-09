"""
產生後台「在哪裡跳出？」用的區塊清單：site/admin/sections.json
---------------------------------------------------------------------------
後台不再手寫每一頁的區塊順序，而是直接從已經建好的頁面讀：
  - 每一頁的 page_id：取自 window.SITE 的 "page"
  - 區塊：<section> 或 <article> 上的 data-section，依頁面上的出現順序
  - 名稱：該元素的 data-label；沒有就用裡面第一個 <h2>／<h3> 的文字；再沒有就用代號
  - 分頁式的頁面（例如 /certification/ 的 data-view）另外列成「view-xxx」

改了頁面（新增、刪除、調換區塊）之後跑：
    python3 tools/sections.py          # 重寫 sections.json
    python3 tools/sections.py --check  # 只檢查，有缺漏就失敗（給 build.py 用）
tools/build.py 結束時會自動跑一次。
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'admin', 'sections.json')
WORKER = os.path.join(ROOT, 'worker', 'index.js')


class P(HTMLParser):
    """只記：區塊開始（含巢狀深度）與區塊內第一個標題文字。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []      # [{k, label, sub}]
        self.stack = []      # 目前開著的元素：(tag, item or None)
        self.want = None     # 正在收標題字的 item
        self.buf = ''
        self.hdepth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        item = None
        if a.get('data-section') and (tag in ('section', 'article') or 'data-block' in a):
            k = a['data-section']
            if not any(x['k'] == k for x in self.items):
                parent = next((it for _, it in reversed(self.stack) if it), None)
                # 分頁式頁面：分頁裡的區塊，到達率以「打開這個分頁的人」為分母
                base = parent['k'] if parent and parent['k'].startswith('view-') and parent['k'] != 'view-home' else None
                item = {'k': k, 'label': (a.get('data-label') or '').strip(), 'sub': bool(base) or (bool(parent) and not parent['k'].startswith('view-')),
                        'explicit': bool(a.get('data-label')), 'base': base}
                self.items.append(item)
        elif tag == 'section' and a.get('data-view'):
            k = 'view-' + a['data-view']
            if not any(x['k'] == k for x in self.items):
                item = {'k': k, 'label': (a.get('data-label') or '').strip(), 'sub': False, 'explicit': bool(a.get('data-label')), 'view': True}
                self.items.append(item)
        if tag in ('br', 'img', 'input', 'meta', 'link', 'hr', 'source', 'wbr'):
            return
        self.stack.append((tag, item))
        if tag in ('h1', 'h2', 'h3') and self.want is None:
            owner = next((it for _, it in reversed(self.stack) if it), None)
            if owner and not owner['label']:
                self.want, self.buf, self.hdepth = owner, '', len(self.stack)

    def handle_startendtag(self, tag, attrs):
        if tag == 'br' and self.want is not None:
            self.buf += ' '

    def handle_endtag(self, tag):
        while self.stack:
            t, _ = self.stack.pop()
            if self.want is not None and len(self.stack) < self.hdepth:
                txt = re.sub(r'\s+', ' ', self.buf).strip()
                if txt:
                    self.want['label'] = txt
                self.want = None
            if t == tag:
                break

    def handle_data(self, data):
        if self.want is not None:
            self.buf += data


# 常見區塊代號的短名稱（後台欄位窄，標題太長看不完）。沒列到的才用頁面上的標題。
SHORT = {
    'hero': '首屏', 'pain': '痛點', 'pain_wall': '痛點牆', 'gain': '好處', 'compare': '方法對照',
    'what': '結構調整說明', 'method': '方法', 'process': '體驗流程', 'tight_tangled': '緊與卡',
    'cases': '真實案例', 'testimonials': '選手證言', 'team': '團隊', 'fit': '適合誰', 'after': '體驗之後',
    'price': '價格', 'stores': '門市', 'cross_sell': '其他課程', 'faq': '常見問題', 'closing': '結尾',
    'offer': '超早鳥方案', 'outcome': '三階成果', 'levels': 'L1–L3 介紹', 'group': '團報與報名流程',
    'how': '預約步驟', 'rules': '活動說明',
}


def page_id(html):
    m = re.search(r'window\.SITE\s*=\s*\{[^<]*?"page"\s*:\s*"([^"]+)"', html)
    return m.group(1) if m else None


def known_pages():
    js = open(WORKER, encoding='utf-8').read()
    m = re.search(r'const PAGES = \{([^}]*)\}', js)
    return dict(re.findall(r"'([^']+)':\s*'([^']+)'", m.group(1))) if m else {}


def scan():
    out = {}
    site = os.path.join(ROOT, 'site')
    for d in sorted(os.listdir(site)):
        f = os.path.join(site, d, 'index.html')
        if d == 'admin' or not os.path.isfile(f):
            continue
        html = open(f, encoding='utf-8').read()
        pid = page_id(html)
        if not pid:
            continue
        p = P()
        p.feed(html)
        items = []
        for it in p.items:
            title = it['label'] or it['k']
            label = title if it['explicit'] else SHORT.get(it['k']) or (title if len(title) <= 12 else title[:11] + '…')
            row = {'k': it['k'], 'label': label}
            if title != label:
                row['title'] = title
            if it['sub']:
                row['sub'] = True
            if it.get('base'):
                row['base'] = it['base']
            if it.get('view'):
                if it['k'] == 'view-home':
                    continue          # 總覽就是首頁，不另列
                row['label'] = '▸ ' + label + ' 分頁'
                row['view'] = True
            items.append(row)
        out[pid] = {'path': '/' + d + '/', 'sections': items}
    return out


def main():
    check = '--check' in sys.argv
    data = scan()
    pages = known_pages()
    missing = [p for p in pages if p not in data]
    empty = [p for p, v in data.items() if not v['sections']]
    body = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    if check:
        cur = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
        problems = []
        if cur != body:
            problems.append('site/admin/sections.json 跟頁面不同步，請跑 python3 tools/sections.py')
        if missing:
            problems.append('worker 的 PAGES 有、但找不到頁面：' + ', '.join(missing))
        if empty:
            problems.append('這些頁面沒有任何 data-section 區塊：' + ', '.join(empty))
        for x in problems:
            print('✗', x)
        sys.exit(1 if problems else 0)
    open(OUT, 'w', encoding='utf-8').write(body)
    for pid, v in data.items():
        print(f"{pid:16} {v['path']:18} {len(v['sections'])} 區塊：" + '、'.join(s['label'] for s in v['sections']))
    if missing:
        print('⚠ worker 的 PAGES 有、但找不到頁面：', ', '.join(missing))


if __name__ == '__main__':
    main()
