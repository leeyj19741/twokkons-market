#!/usr/bin/env python3
"""twokkons.com 매일 점검 (GitHub Actions .github/workflows/site-check.yml 이 하루 한 번 돌림, 2026-12-27 운영자 요청)

    python3 tools/사이트_점검.py            # 읽기만 한다. 아무것도 고치거나 올리지 않는다

- [고장] 화면이 안 열림, 금리·지표가 안 나옴, 책 QR 시트가 안 열림 → 바로 실패(GitHub가 메일을 보냄)
- [늦음] 뉴스·순위·분배금·대출금리가 제때 안 바뀜 → 날마다 메일이 가지 않게 월요일에만 실패로 알림
- 크롬으로 화면을 그려 볼 때는 주소에 ?me=1 을 붙여 방문 통계에 들어가지 않게 한다
"""
import datetime as D, json, os, re, shutil, subprocess as sp, sys, tempfile, time, unicodedata, urllib.error, urllib.request as U
from concurrent.futures import ThreadPoolExecutor

S = 'https://twokkons.com'
QR = 'https://docs.google.com/spreadsheets/d/e/2PACX-1vSXT1AugUAFlteBiZ38S3pt-khFTog28Gjz7LXMkvBd1p1VKtJ2yxqelInGBoFO6kYmIiGw8nlMX9TS/pubhtml'
T = D.datetime.now(D.timezone(D.timedelta(hours=9))).date()
bad, late = [], []


def get(u, n=3):
    for i in range(n):
        try:
            with U.urlopen(U.Request(u, headers={'User-Agent': 'Mozilla/5.0 (twokkons site check)'}), timeout=60) as r:
                return r.read()
        except Exception as e:
            if i == n - 1:
                raise RuntimeError(getattr(e, 'code', None) or getattr(e, 'reason', None) or e)
            time.sleep(15)


def step(name, f):
    try:
        r = f()
        print('정상 |', name, '|', r if r else '')
    except Exception as e:
        bad.append(f'{name}: {e}')
        print('고장 |', name, '|', e)


def need(ok, t):
    if not ok:
        raise RuntimeError(t)


def old(name, d, days):
    n = (T - d).days
    print('늦음 |' if n > days else '정상 |', name, '|', d, f'({n}일 전)')
    if n > days:
        late.append(f'{name}: 마지막 자료가 {d} ({n}일 전)')


def ymd(s):
    return D.date(*map(int, re.findall(r'\d+', s)[:3]))


def months(y, m):
    return T.year * 12 + T.month - y * 12 - m


# 1. 주소마다 열리는지, 화면이 부르는 파일이 다 있는지
def pages():
    ps = ['/', '/etf/360750/', '/etf/schd/', '/rank/', '/dist/', '/dist/mid/', '/dist/end/', '/bank/', '/market/', '/book/', '/table/', '/award/', '/about', '/privacy/',
          '/google90a7cae37b2a9a46.html', '/naverae158a435639783889e6f29077baa0cc.html', '/robots.txt', '/og.png', '/og/360750.png']
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda p: (p, safe(S + p)), ps))
    miss = [f'{p} ({b})' for p, b in res if isinstance(b, str)]
    need(not miss, '안 열림: ' + ', '.join(miss))
    H = dict(res)
    fs = set()
    for p in ('/', '/bank/', '/market/'):
        for x in re.findall(r'(?:src|href)="([^"#]+\.(?:js|css|png|webp|webmanifest|ico)(?:\?[^"]*)?)"', H[p].decode('utf-8', 'replace')):
            if not re.match(r'https?:|//|data:', x):
                fs.add(x if x.startswith('/') else p + x)
    with ThreadPoolExecutor(4) as ex:
        miss = [f'{p} ({b})' for p, b in ex.map(lambda p: (p, safe(S + p)), sorted(fs)) if isinstance(b, str)]
    need(not miss, '파일이 없음: ' + ', '.join(miss))
    need(b'netlify/scripts/hud' not in H['/'], 'Powered by Netlify 배지가 다시 생김')
    return f'주소 {len(ps)}개, 파일 {len(fs)}개'


def safe(u):
    try:
        return get(u) or '빈 파일'
    except Exception as e:
        return str(e)


# 2. 크롬으로 그려 봐서 내용이 실제로 나오는지
def draw():
    c = next((x for x in ('google-chrome', 'chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome') if shutil.which(x)), None)
    need(c, '크롬이 없음')
    want = {'/': ['ETF 바로 찾기', 'ETF 순위'], '/etf/360750/': ['투꼰의 설명', '구성 종목'], '/rank/': ['순매수'], '/dist/mid/': ['연 분배율'], '/bank/': ['금리 순위', '%</'], '/market/': ['주가지수', '코스피']}

    def one(p, last=False):
        with tempfile.TemporaryDirectory() as t:
            try:
                h = sp.run([c, '--headless=new', '--disable-gpu', '--no-first-run', '--user-data-dir=' + t + '/p', '--window-size=390,844', '--virtual-time-budget=25000', '--dump-dom', f'{S}{p}?me=1'],
                           capture_output=True, text=True, timeout=90).stdout
            except sp.TimeoutExpired:
                h = ''
        h = re.sub(r'(?s)<script.*?</script>|<noscript.*?</noscript>|<head.*?</head>', '', h)
        m = [w for w in want[p] if w not in h]
        return m if last or not m else one(p, True)
    with ThreadPoolExecutor(3) as ex:
        miss = dict(zip(want, ex.map(one, want)))
    miss = [f'{p}에 {m}' for p, m in miss.items() if m]
    need(not miss, '내용이 안 나옴: ' + ', '.join(miss))
    return f'화면 {len(want)}개'


def data():
    n = len(json.loads(get(S + '/data.json'))['prod'])
    need(n >= 430, f'ETF가 {n}개뿐')
    m = get(S + '/sitemap.xml').count(b'<loc>')
    need(m >= 440, f'사이트맵 주소가 {m}개뿐')
    return f'ETF {n}개, 사이트맵 {m}개'


def bank():
    d = json.loads(get(S + '/api/bank'))
    low = {k: len(d.get(k) or []) for k, v in dict(dep_b=20, dep_s=200, sav_b=30, sav_s=150, mort_b=20, rent_b=20, cr_b=20).items() if len(d.get(k) or []) < v}
    need(not low, f'금융감독원 상품 수가 너무 적음 {low}')
    return f"예금 {len(d['dep_b']) + len(d['dep_s'])}개, 적금 {len(d['sav_b']) + len(d['sav_s'])}개"


def market():
    d = json.loads(get(S + '/market/data.json'))
    lim = dict.fromkeys('sp500 nasdaq dow ndx kospi kosdaq n225 vix usdkrw us10y kr3y cd91'.split(), 10)
    lim.update(wti=16, ngas=16)
    x = {i['id']: i for i in d['ind']}
    o = [f"{k} {x[k]['dt']}" for k, v in lim.items() if k not in x or (T - ymd(x[k]['dt'])).days > v]
    need(not o, '지표가 멈춤: ' + ', '.join(o))
    return f"지표 {len(lim)}개, 코스피 {x['kospi']['dt']}"


def qr():
    h = unicodedata.normalize('NFC', get(QR).decode('utf-8', 'replace'))   # 문서 제목의 한글이 풀어쓴 글자로 저장돼 있음
    need('ETF 쉽게 고르기' in h and '시장추종' in h, '열리지만 내용이 다름')
    return '책 QR 시트 열림'


def fresh():
    n = json.loads(get(S + '/market/news.json'))
    for k in ('etf', 'bank', 'market'):
        old(f'뉴스 {k}', max(ymd(x['d']) for x in n[k]), 4)
    old('ETF 순위', ymd(json.loads(get(S + '/rank/index.json'))['weeks'][0]['end']), 10)
    a, b = json.loads(get(S + '/market/buy.json'))['src'].split('~')
    s = ymd(a); e = D.date(s.year, *map(int, re.findall(r'\d+', b)[-2:]))
    old('서학개미 순매수', e if e >= s else e.replace(year=s.year + 1), 10)
    dist = json.loads(get(S + '/dist/data.json'))
    kfb = json.loads(get(S + '/bank/kfb.json'))['asof']['kfb']
    for name, v, ok in (('월중 분배금', dist['mid']['month'], 0 if T.day >= 24 else 1), ('월말 분배금', dist['end']['month'], 1 if T.day >= 9 else 2), ('은행 평균 대출금리', kfb, 2 if T.day >= 6 else 3)):
        y, m = map(int, re.findall(r'\d+', v)[:2]); k = months(y, m) > ok
        print('늦음 |' if k else '정상 |', name, '|', v)
        if k:
            late.append(f'{name}: 아직 {v} 자료')


if __name__ == '__main__':
    print('점검 날짜', T)
    jobs = (('화면 주소', pages), ('화면 내용', draw), ('ETF 자료', data), ('예적금·대출 금리', bank), ('시장 지표', market), ('책 QR 시트', qr), ('갱신 날짜', fresh))
    with ThreadPoolExecutor(4) as ex:   # 서로 상관없는 점검이라 함께 돌림
        list(ex.map(lambda j: step(*j), jobs))
    msg = ['[고장] ' + x for x in bad] + ['[늦음] ' + x for x in late]
    p = os.environ.get('GITHUB_STEP_SUMMARY')
    if p:
        open(p, 'a', encoding='utf-8').write('## twokkons.com 점검 ' + str(T) + '\n\n' + ('\n'.join('- ' + x for x in msg) or '모두 정상') + '\n')
    for x in msg:
        print(('::error::' if os.environ.get('GITHUB_ACTIONS') else '') + x)
    if bad or (late and T.weekday() == 0):
        sys.exit(1)
    print('끝: 고장 없음' + (f', 늦은 것 {len(late)}개(월요일에 알림)' if late else ''))
