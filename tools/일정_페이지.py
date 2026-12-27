"""주요 일정 화면의 검색용 페이지(calendar/index.html)를 만든다. 2026-12-27
   사용: python3 tools/일정_페이지.py <공개 폴더>   (update-data.yml이 배포할 때마다 돌림. 저장소에는 결과를 두지 않음)
   제목·첫 문장은 app.js의 CALT, 일정은 data.json의 cal 그대로. 이번 주·다음 주 목록을 HTML에 미리 넣는다."""
import html, json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(sys.argv[1])
esc = lambda s: html.escape(str(s or ''), quote=True)
js = (OUT / 'app.js').read_text(encoding='utf-8')
T, S, W = re.search(r"var CALT = \['([^']+)', '([^']+)', '([^']+)'\];", js).groups()
cal = json.loads((OUT / 'data.json').read_text(encoding='utf-8'))['cal']
note = '<div class="notice"><b>이용 유의사항</b><ul>' + ''.join(re.findall(r'<li>.*?</li>', js.split('<b>이용 유의사항</b>')[1].split('</ul></div>')[0])) + '</ul></div>'
assert note.count('<li>') >= 3, '이용 유의사항을 읽지 못함'
now = datetime.now(timezone(timedelta(hours=9))).date()
mon = now - timedelta(days=now.weekday())
K = {'rate': '금리 결정', 'eco': '경제 지표', 'earn': '기업 실적'}


def rows(a):
    b = a + timedelta(days=7)
    L = [e for e in cal if a.isoformat() <= e['ymd'] < b.isoformat()]
    li = ''.join(f'<li>{esc(e["d"])} {esc(e.get("tm"))} <b>{esc(e["t"])}</b> ({K[e["k"]]})'
                 + (f' {esc(e.get("vl"))}' if e.get('pv') or e.get('rs') else '')
                 + (f' 이전 {esc(e["pv"])}' if e.get('pv') else '') + (f' → 결과 {esc(e["rs"])}' if e.get('rs') else '') + '</li>' for e in L)
    return f'<ul>{li}</ul>' if L else '<p>해당하는 주요 일정이 없어요.</p>'


body = (f'<article class="blk calp"><h1>{esc(T)}</h1><p>{esc(S)}</p><h2>이번 주</h2>{rows(mon)}<h2>다음 주</h2>{rows(mon + timedelta(days=7))}'
        f'<nav><a href="/market/">시장 한눈에 보기</a> · <a href="/rank/">ETF 순위</a></nav></article>{note}')
url = 'https://twokkons.com/market/calendar/'
s = (OUT / 'index.html').read_text(encoding='utf-8')
for pat, new in [(r'<title>.*?</title>', f'<title>{esc(W)} | 투꼰</title>'),
                 (r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(S)}">'),
                 (r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(W)} | 투꼰">'),
                 (r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(S)}">'),
                 (r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">'),
                 (r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">'),
                 (r'<main id="view" aria-live="polite">.*?</main>', f'<main id="view" aria-live="polite">{body}</main>')]:
    s, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S)
    assert n == 1, f'index.html에서 찾을 수 없음: {pat}'
s = s.replace('class="top on-hero"', 'class="top solid"')
(OUT / 'calendar').mkdir(exist_ok=True)
(OUT / 'calendar' / 'index.html').write_text(s, encoding='utf-8')
print('일정 페이지:', body.count('<li>'), '개')
