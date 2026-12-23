#!/usr/bin/env python3
"""세 사이트 홈의 '소식' 띠에 나올 공식 발표를 골라 news.json에 적는다 (하루 두 번, GitHub Actions).
- 출처: 금융위원회(보도자료 목록), 한국은행(보도자료 RSS), 미국 연준(RSS), 미국 상무부 BEA(RSS)
- 발표 원문에서 숫자를 읽어 우리 말로 뉴스 같은 제목을 만든다(운영자 요청 2026-12-23: 발표 이름만 쓰면 일정 같다).
  눈길은 끌되 숫자와 사실은 원문 그대로. 폭락·충격처럼 원문에 없는 말, 사라·팔라는 말은 쓰지 않는다.
  숫자를 못 읽었거나 제목 규칙이 없는 발표는 싣지 않는다. 새 종류를 더하려면 아래 '제목 규칙'에 함수를 하나 더한다.
- news.json 한 줄 = [제목, 기관, 날짜, 주소, 분류, 한 줄 요약, 그림용 숫자]. 그림용 숫자 = {k: 그림 제목, u: 단위, v: [[이름, 값], …]} 또는 {k, q: 큰 글씨}. 원문은 저장하지 않는다.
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
    qs = ['?curPage=1'] + ['?srchKey=sj&srchText=' + urllib.parse.quote(w) for w in ('ETF', '가계대출', '적금')]
    for q in qs:
        for i, t, d in re.findall(r'<a href="/no010101/(\d+)[^"]*"\s+title="([^"]*)".*?<div class="day">\s*(\d{4}-\d\d-\d\d)', get(base + q), re.S):
            seen[i] = (clean(t), base + '/' + i, dt.date.fromisoformat(d))
    if not seen: raise ValueError('목록이 비어 있음')
    return list(seen.values())


def page(url):
    t = re.sub(r'<(script|style)\b.*?</\1>', ' ', get(url), flags=re.S)
    t = html.unescape(html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    return re.sub(r'\s+', ' ', t)

def flat(t): return re.sub(r'\s+', '', t)      # 금융위 원문은 낱말 사이가 제멋대로라 붙여서 읽는다

# ---------- 제목 규칙: (제목 낱말, 함수) → {칸: 제목}, 분류, 요약, 그림용 숫자 ----------
MOVE = {}   # 한국은행 금리를 정한 날 → 인상·인하·동결 (의사록 제목에 씀)

def h_bok_rate(t, u, d):
    x = flat(page(u))
    m = re.search(r'기준금리를현재의(\d\.\d\d)%수준에서(\d\.\d\d)%로(상향|하향)조정', x)
    if m:
        w = '인상' if m[3] == '상향' else '인하'
        assert (float(m[2]) > float(m[1])) == (w == '인상')
        n = '한은, 기준금리 %s%%로 %s' % (m[2], w); MOVE[d] = w
        e = '예금 이자도 오를까?' if w == '인상' else '대출 이자도 내릴까?'
    else:
        m = re.search(r'기준금리를현재의?수준\((\d\.\d\d)%\)에서유지|기준금리를현수준\((\d\.\d\d)%\)에서유지', x)
        n = '한은, 기준금리 %s%%로 동결' % (m[1] or m[2]); MOVE[d] = '동결'; e = '예금·대출 금리는?'
    return {'market': n + '… 환율과 증시는?', 'bank': n + '… ' + e, 'etf': n + '… 채권 ETF는?'}, '금리', \
        ('기준금리를 %s%%에서 %s%%로 %s했어요.' % (m[1], m[2], w) if len(MOVE[d]) and MOVE[d] != '동결' else '기준금리를 그대로 두기로 했어요.'), \
        dict(k='한국 기준금리', u='%', v=[['이전', m[1]], ['지금', m[2]]] if MOVE[d] != '동결' else [['지금', m[1] or m[2]]])

def h_bok_min(t, u, d):
    m = re.search(r'\((\d{4})\.(\d+)\.(\d+)\)$', t); w = MOVE.get(dt.date(*map(int, m.groups())))
    if not w: return None
    n = '금리 %s 날, 금통위원들은 무슨 말을 했을까?' % {'인상': '올린', '인하': '내린', '동결': '묶은'}[w]
    return {'market': n}, '금리', '한국은행이 금통위 회의에서 나온 의견을 공개했어요.', dict(k='금융통화위원회 의사록', q='위원들의 말')

def h_bok_fsr(t, u, d): return dict.fromkeys(('market', 'bank'), '한국은행이 꼽은 우리 금융의 위험 요인은?'), '금융', '가계빚, 집값, 금융회사 상황을 점검한 보고서가 나왔어요.', dict(k='금융안정보고서', q='위험 요인 점검')

FR = {'1/4': .25, '1/2': .5, '3/4': .75}
def pct(a): return sum(FR[x] if x in FR else float(x) for x in a.split('-'))
def h_fed(t, u, d):
    x = page(u)
    m = re.search(r'(raise|lower|maintain) the target range for the federal funds rate (?:by [\d/]+ (?:of a )?percentage points? to|at) ([\d/-]+) to ([\d/-]+) percent', x)
    hi = pct(m[3]); assert abs(hi - pct(m[2]) - .25) < 1e-9
    n = '미국 기준금리 %.2f%%%s' % (hi, {'raise': '까지 올랐다', 'lower': '로 내렸다', 'maintain': '에서 멈췄다'}[m[1]])
    return {'market': n + '… 환율과 증시는?', 'etf': n + '… 미국 ETF는?', 'bank': n + '… 우리 대출금리는?'}, '미국 금리', \
        '연준이 기준금리 범위를 %.2f~%.2f%%로 정했어요.' % (hi - .25, hi), \
        dict(k='미국 기준금리(상단)', u='%', v=([['이전', '%.2f' % (hi + (.25 if m[1] == 'lower' else -.25))]] if m[1] != 'maintain' and 'by 1/4' in m[0] else []) + [['지금', '%.2f' % hi]])

def h_fed_min(t, u, d): return {'market': '미국 금리, 연준 위원들 속마음은? 회의록 공개', 'etf': '미국 금리, 연준 위원들 속마음은? 회의록 공개'}, '미국 금리', '지난 회의에서 위원들이 나눈 이야기가 공개됐어요.', dict(k='미국 연준 FOMC 의사록', q='위원들의 속마음')

def h_pce(t, u, d):
    m = re.search(r'From the same month one year ago,? the PCE price index (?:for \w+ )?(increased|decreased) (\d+\.\d) percent', page(u))
    v = float(m[2]); assert m[1] == 'increased'
    r = v / 2
    w = ('목표 2%의 두 배 넘어' if r > 2 else '목표 2%의 두 배' if r == 2 else '목표 2%의 두 배 가까이' if r >= 1.8 else '목표 2%보다 높아' if r > 1 else '목표 2%까지 내려와')
    n = '미국 물가 1년 새 %s%% 올랐다, %s' % (m[2], w)
    return {'market': n, 'etf': n}, '미국 물가', '연준이 금리를 정할 때 가장 눈여겨보는 물가예요.', dict(k='미국 PCE 물가 (1년 전 대비)', u='%', v=[['연준 목표', '2.0'], ['이번 발표', m[2]]])

BEA = {}   # 주소 → 발표 요약(RSS)
def h_gdp(t, u, d):
    x = BEA[u]; q = dict(first='1', second='2', third='3', fourth='4')
    m = re.search(r'\(GDP\) (increased|decreased) at an annual rate of (\d+\.\d) percent in the (\w+) quarter', x)
    k = re.search(r'In the \w+ quarter, real GDP (increased|decreased) (\d+\.\d) percent', x)
    a = float(m[2]) * (1 if m[1] == 'increased' else -1); b = float(k[2]) * (1 if k[1] == 'increased' else -1)
    if a < 0: n = '미국 경제 %s분기 뒷걸음, 연율 %.1f%%' % (q[m[3]], a)
    elif b > 0 and 1.9 <= a / b <= 2.1: n = '미국 경제 %.1f%% 성장, 직전 분기의 약 두 배' % a
    else: n = '미국 경제 %.1f%% 성장, 직전 분기 %.1f%%보다 %s' % (a, b, '빨라졌다' if a > b else '느려졌다' if a < b else '제자리')
    return {'market': n, 'etf': n}, '미국 경제', '%s분기 경제가 얼마나 커졌는지 1년 기준으로 바꾼 숫자예요.' % q[m[3]], dict(k='미국 경제성장률 (연율)', u='%', v=[['직전 분기', '%.1f' % b], ['%s분기' % q[m[3]], '%.1f' % a]])

def h_debt(t, u, d):
    x = flat(page(u)); m = re.search(r'(\d+)월중全금융권가계대출은([+△])(\d+\.\d)조원(증가|감소)', x)
    assert (m[2] == '+') == (m[4] == '증가')
    pv = re.search(r'(?:전월|전월대비)\(\+(\d+\.\d)조원\)', x[m.end():m.end() + 80])
    n = '%s월에만 가계대출 %s조 원 %s' % (m[1], m[3], '늘었다' if m[4] == '증가' else '줄었다')
    return {'bank': n + ('… 내 대출 한도는?' if m[4] == '증가' else ''), 'market': n}, '대출', '은행과 2금융권을 모두 더한 숫자예요.' + (' 한 달 전에는 %s조 원 늘었어요.' % pv[1] if pv else ''), \
        dict(k='가계대출, 한 달 동안 늘어난 돈', u='조 원', v=([['%d월' % ((int(m[1]) - 2) % 12 + 1), pv[1]]] if pv else []) + [['%s월' % m[1], m[3]]])

def h_young(t, u, d):
    x = flat(page(u)); m = re.search(r'신청자([\d.]+)만명중([\d.]+)만명최종계좌개설', x)
    return {'bank': '%s만 명 몰린 청년미래적금, %s만 명이 통장 열었다' % (m[1], m[2])}, '적금', '신청한 청년 가운데 심사를 거쳐 계좌를 만든 사람 수예요.', dict(k='청년미래적금 2차', u='만 명', v=[['신청', m[1]], ['통장 개설', m[2]]])

def h_lev(t, u, d):
    x = flat(page(u)); m = re.search(r'기본예탁금을(\d천만원)으로상향', x); assert '현금만기본예탁금으로인정' in x and '기본예탁금을1천만원이상' in x
    return {'etf': '단일종목 레버리지, 현금 %s 원 있어야 산다' % m[1].replace('원', '')}, 'ETF', '한 종목만 2배로 따라가는 상품을 살 때 필요한 돈이 늘었어요.', dict(k='미리 넣어 둘 돈(기본예탁금)', u='만 원', v=[['이전', '1000'], ['지금', str(int(m[1][0]) * 1000)]])

RULES = [(r'^통화정책방향\(', h_bok_rate), (r'^금융통화위원회 의사록', h_bok_min), (r'^「금융안정보고서」', h_bok_fsr),
         (r'issues FOMC statement', h_fed), (r'^Minutes of the Federal Open Market', h_fed_min),
         (r'^Personal Income and Outlays, \w+ \d{4}$', h_pce), (r'^GDP\b.*Estimate', h_gdp),
         (r'\d+월 가계대출 동향', h_debt), (r'청년미래적금 .*가입기간 운영 결과', h_young), (r'단일종목 레버리지 상품.*기본예탁금 강화', h_lev)]
DAYS = {h_lev: 240}   # 보통은 75일까지. 제도가 바뀐 소식은 더 오래 둔다

def main():
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    rows, bad = [], set()
    def bea():
        s = get('https://apps.bea.gov/rss/rss.xml'); out = []
        for x in re.findall(r'<item\b[^>]*>(.*?)</item>', s, re.S):
            t, l, e = (re.search(r'<%s>(.*?)</%s>' % (k, k), x, re.S) for k in ('title', 'link', 'description'))
            p = re.search(r'<pubDate>(.*?)</pubDate>', x, re.S)
            if t and l and p:
                BEA[clean(l[1])] = clean(e[1]) if e else ''
                out.append((clean(t[1]), clean(l[1]), email.utils.parsedate_to_datetime(clean(p[1])).astimezone(KST).date()))
        if not out: raise ValueError('목록이 비어 있음')
        return out
    for org, f in (('금융위원회', fsc), ('한국은행', lambda: rss('https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690')),
                   ('미국 연준', lambda: rss('https://www.federalreserve.gov/feeds/press_monetary.xml')), ('미국 상무부', bea)):
        try: r = f(); rows += [(t, u, d, org) for t, u, d in r]; print('받음', org, len(r))
        except Exception as e: bad.add(org); print('못 받음', org, e)
    new = {'etf': [], 'bank': [], 'market': []}
    rows.sort(key=lambda r: r[2], reverse=True)
    for pat, f in RULES:                         # 종류마다 가장 최근 것 하나
        r = next((r for r in rows if re.search(pat, r[0]) and r[1].startswith('https://') and 0 <= (TODAY - r[2]).days <= DAYS.get(f, 75)), None)
        if not r: continue
        t, u, d, org = r
        try: got = f(t, u, d)
        except Exception as e:
            print('제목 못 만듦:', t, '|', type(e).__name__, e)
            for k in new: new[k] += [x for x in old.get(k, []) if x[3] == u]
            continue
        for k, n in (got[0] if got else {}).items(): new[k].append([n, org, d.isoformat(), u, *got[1:]])
    for k in new:                                # 못 받은 곳은 예전 소식 유지
        new[k] += [x for x in old.get(k, []) if x[1] in bad and x[3] not in {y[3] for y in new[k]}]
        new[k] = sorted(new[k], key=lambda r: (r[2], len(r) > 6 and 'v' in r[6]), reverse=True)[:6]   # 같은 날이면 숫자 있는 것 먼저
        if len(new[k]) < 2 and old.get(k): new[k] = old[k]
        print('\n[%s]' % k); [print(' ', r[2], r[1], '|', r[0]) for r in new[k]]
    if new != old:
        json.dump(new, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('\nnews.json 저장')
    else: print('\n바뀐 소식 없음')
    if len(bad) == 4: sys.exit(1)
main()
