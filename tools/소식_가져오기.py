#!/usr/bin/env python3
"""세 사이트 홈의 '소식' 띠에 나올 공식 발표를 골라 news.json에 적는다 (하루 두 번, GitHub Actions).
- 출처: 금융위원회(보도자료 목록), 한국은행(보도자료 RSS), 미국 연준(RSS), 미국 상무부 BEA(RSS)
- 제목·기관·날짜·주소만 쓴다. 본문은 받지도 저장하지도 않는다.
- 언론사 기사는 넣지 않는다(기사 링크 모음은 이용규칙상 부담). 금융감독원도 뺀다(직접 링크하면 금감원에 알려야 한다는 정책).
- 못 받은 곳이 있으면 그곳 소식은 예전 것을 그대로 둔다. 새로 고른 것이 3개보다 적으면 그 칸은 바꾸지 않는다.
"""
import datetime as dt, email.utils, html, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'news.json')
KST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(KST).date()

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (news-list reader)'})
    with urllib.request.urlopen(req, timeout=25) as r:
        s = r.read().decode('utf-8', 'replace')
    time.sleep(2)
    return s

def clean(s):
    s = html.unescape(html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', s)))
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s)).strip()

def rss(url):
    out = []
    for x in re.findall(r'<item\b[^>]*>(.*?)</item>', get(url), re.S):
        t, l, d = (re.search(r'<%s>(.*?)</%s>' % (k, k), x, re.S) for k in ('title', 'link', 'pubDate'))
        if t and l and d:
            out.append((clean(t[1]), clean(l[1]), email.utils.parsedate_to_datetime(clean(d[1])).astimezone(KST).date()))
    if not out: raise ValueError('목록이 비어 있음')
    return out

# ---------- 금융위원회 ----------
def fsc():
    base, seen = 'https://www.fsc.go.kr/no010101', {}
    qs = ['?curPage=1', '?curPage=2', '?curPage=3'] + ['?srchKey=sj&srchText=' + urllib.parse.quote(w) for w in ('ETF', '가계대출', '예금', '적금', '금리', '투자자')]
    for q in qs:
        for i, t, d in re.findall(r'<a href="/no010101/(\d+)[^"]*"\s+title="([^"]*)".*?<div class="day">\s*(\d{4}-\d\d-\d\d)', get(base + q), re.S):
            seen[i] = (clean(t), base + '/' + i, dt.date.fromisoformat(d))
    if not seen: raise ValueError('목록이 비어 있음')
    return list(seen.values())

NO = re.compile(r'개최|간담회|MOU|업무협약|시상|캠페인|임명|인사|방문|참석|공모전|현장|모집|채용|설명자료|국민성장펀드|벤처|기업|보험|카드|자문단|협의체|릴레이|개소|바이오|부동산|PF|입법|규정|시행령|하위법규|구조적|논의|허위정보|코너스톤|지표금리|추진하고')
FSC_ETF = re.compile(r'ETF|상장지수|공모펀드|레버리지|공매도|퇴직연금|연금저축|ISA|배당')
FSC_BANK = re.compile(r'대출|예금|적금|금리|전세|보금자리|햇살론|서민|이자|청년미래|가계부채|상호금융|저축은행')
def tidy(t):
    t = re.sub(r'^\[[^\]]*\]\s*', '', t)
    t = re.split(r'\s+[-–]\s+|\s및\s｢[^｣]*｣\s*개최', t)[0]          # 부제목, '… 및 ｢회의｣ 개최'
    t = re.sub(r'^(20\d\d)년 (\d+월)', r'\2', t)
    t = re.sub(r'\((ETF|ETN)[^)]*\)', '', t).replace('관계기관 합동, ', '').replace('투자시', '투자 시')
    t = re.sub(r'\(잠정\)|[「」｢｣“”"]|\.+\s*금일 등록된 게시글|[➊-➓❶-❿]', '', t)
    return re.sub(r'\s+', ' ', t).strip(' .')
def pick_fsc(rows, ok):
    out = []
    for t, u, d in rows:
        t = tidy(t)
        if ok.search(t) and not NO.search(t) and 8 <= len(t) <= 40: out.append((t, '금융위원회', d, u))
    return out

# ---------- 한국은행 ----------
def bok_name(t):
    m = re.match(r'통화정책방향\((\d{4})\.(\d+)\.(\d+)\)', t)
    if m: return '한국은행 기준금리 결정 (%s월 통화정책방향)' % int(m[2])
    m = re.match(r'금융통화위원회 의사록.*\(\d{4}\.(\d+)\.(\d+)\)$', t)
    if m: return '금융통화위원회 의사록 공개 (%s.%s 회의)' % (int(m[1]), int(m[2]))
    m = re.match(r'「(금융안정보고서|금융안정 상황|통화신용정책보고서|경제전망보고서)」\s*\(\d{4}년 (\d+)월\)', t)
    if m: return '한국은행 %s월 %s 공개' % (int(m[2]), m[1])
    return None

# ---------- 미국 ----------
MON = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}
def fed_name(t):
    if re.search(r'issues FOMC statement', t): return '미국 연준 기준금리 결정 (FOMC 성명)'
    if re.search(r'^Minutes of the Federal Open Market Committee', t): return '미국 연준 FOMC 의사록 공개'
    return None
def bea_name(t):
    m = re.match(r'Personal Income and Outlays, (\w+) \d{4}$', t)
    if m and m[1] in MON: return '미국 %d월 PCE 물가·소비 발표' % MON[m[1]]
    m = re.match(r'GDP.*?\((Advance|Second|Third|Updated)[^)]*\).*?(\d)(?:st|nd|rd|th) Quarter(?: and Year)?', t)
    if m: return '미국 %s분기 GDP %s 발표' % (m[2], {'Advance': '속보치', 'Second': '잠정치', 'Third': '확정치', 'Updated': '수정치'}[m[1]])
    m = re.match(r'U\.S\. International Trade in Goods and Services, (\w+) \d{4}$', t)
    if m and m[1] in MON: return '미국 %d월 무역수지 발표' % MON[m[1]]
    return None
def named(rows, f, org): return [(f(t), org, d, u) for t, u, d in rows if f(t)]

def choose(new, old, days, orgs_ok):
    """새로 받은 것 + 이번에 못 받은 곳의 예전 것. 같은 주소·제목은 한 번만, 최신순 6개"""
    keep = [(a, b, dt.date.fromisoformat(c), u) for a, b, c, u in old if b not in orgs_ok]
    seen, out = set(), []
    for r in sorted(new + keep, key=lambda r: r[2], reverse=True):
        if r[3] in seen or r[0] in seen or (TODAY - r[2]).days > days or r[2] > TODAY or not r[3].startswith('https://'): continue
        seen |= {r[3], r[0]}; out.append([r[0], r[1], r[2].isoformat(), r[3]])
    return out[:6] if len(out) >= 3 else old

def main():
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    got, ok = {}, set()
    for org, f in (('금융위원회', fsc), ('한국은행', lambda: rss('https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690')),
                   ('미국 연준', lambda: rss('https://www.federalreserve.gov/feeds/press_monetary.xml')), ('미국 상무부', lambda: rss('https://apps.bea.gov/rss/rss.xml'))):
        try: got[org] = f(); ok.add(org); print('받음', org, len(got[org]))
        except Exception as e: got[org] = []; print('못 받음', org, e)
    F = got['금융위원회']
    bok = named(got['한국은행'], bok_name, '한국은행')
    us = named(got['미국 연준'], fed_name, '미국 연준') + named(got['미국 상무부'], bea_name, '미국 상무부')
    rate = [r for r in bok if '기준금리' in r[0]]
    new = {'etf': choose(pick_fsc(F, FSC_ETF), old.get('etf', []), 300, ok),
           'bank': choose(pick_fsc(F, FSC_BANK) + rate[:1], old.get('bank', []), 120, ok),
           'market': choose(bok + us, old.get('market', []), 60, ok)}
    # ETF만 다룬 공식 발표는 드물어서, 최근 것 2개에 시장 소식(금리·물가)을 더해 6개로 채운다
    e = [r for r in new['etf'] if r[3] not in {m[3] for m in new['market']}][:2]
    new['etf'] = sorted(e + new['market'][:6 - len(e)], key=lambda r: r[2], reverse=True)
    for k, v in new.items():
        print('\n[%s]' % k)
        for r in v: print(' ', r[2], r[1], '|', r[0])
    if new != {k: old.get(k) for k in new}:
        json.dump(new, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('\nnews.json 저장')
    else: print('\n바뀐 소식 없음')
    if not ok: sys.exit(1)
main()
