#!/usr/bin/env python3
"""news.json(홈 '주요 뉴스')을 올리기 전에 점검한다. 틀린 곳이 있으면 이유를 말하고 멈춘다.
고르는 기준은 twokkons-site/CLAUDE.md '홈 뉴스'에 있다. 사용: python3 tools/뉴스_점검.py"""
import datetime as dt, json, os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open(R + '/news.json', encoding='utf-8')); bad, seen = [], {}
today = dt.date.today()
for k in ('etf', 'bank', 'market'):
    if not 3 <= len(D.get(k, [])) <= 12: bad.append('%s: 뉴스는 3~12개여야 함' % k)
    for x in D.get(k, []):
        e = lambda m: bad.append('%s | %s: %s' % (k, x.get('t'), m))
        if set(x) != set('toducsp') or not all(x.values()): e('빠지거나 빈 칸이 있음'); continue
        if x['u'] in seen: e('같은 기사가 %s에도 있음' % seen[x['u']])
        seen[x['u']] = k
        if not re.match(r'https://|/(dist|rank|etf|bank|market)/', x['u']): e('주소가 이상함')
        if not os.path.exists(R + '/news/%s.jpg' % x['p']): e('사진 파일이 없음')
        n = (today - dt.date.fromisoformat(x['d'])).days
        if n < 0: e('날짜가 앞날임')
        if n > 9: e('%d일 전 소식(오래됨)' % n)
        if len(x['t']) > 40: e('제목이 40자를 넘음')
    if not any(re.search('정책|규제', x['c']) for x in D.get(k, [])): bad.append('%s: 정책·규제 소식이 없음' % k)
for x in D.get('video', []):
    if set(x) != set(('id', 't', 'o', 'd', 'k')) or not all(x.values()) or x['k'] not in D or not re.fullmatch(r'[\w-]{11}', x['id']): bad.append('영상 | %s: 빈 칸이나 틀린 값이 있음' % x.get('t'))
    elif x['id'] in seen: bad.append('영상 | %s: 두 번 들어 있음' % x['t'])
    seen[x.get('id')] = 'video'
print('\n'.join(bad) or '이상 없음: ' + ', '.join('%s %d개' % (k, len(v)) for k, v in D.items())); sys.exit(bool(bad))
