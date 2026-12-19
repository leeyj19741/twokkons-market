#!/usr/bin/env python3
"""
투꼰 시장 한눈에 보기 — ECOS·FRED에서 지표를 받아 data.json 과 hist/ 를 채우는 도구

사용법 (터미널에서 market-site 폴더로 이동한 뒤):
    python3 tools/시장지표_가져오기.py            # 받을 수 있는 지표 모두 갱신
    python3 tools/시장지표_가져오기.py --점검      # 파일은 바꾸지 않고 받아지는지만 확인

인증키 (둘 중 한 곳에 넣기 — 사이트 폴더 안에는 두지 않음)
    1) 환경 변수 ECOS_API_KEY, FRED_API_KEY
    2) ~/.config/twokkons/keys.env 파일에 아래 두 줄
         ECOS_API_KEY=발급받은키
         FRED_API_KEY=발급받은키
    키가 없는 쪽 지표는 건너뛰고, 기존 값(예시)을 그대로 둠

결과
    data.json : 지표별 v(최근 값) p(이전 값) dt(기준일) sp(홈 미니 그래프용 최근 1년, 최대 60개) live(실제 값 여부)
    hist/<id>.json : 상세 화면 그래프용 최근 10년 {"d": [날짜...], "v": [값...]}

이전 값(p) 규칙
    매일(D) 지표   : 바로 전 영업일 값
    매월(M) 지표   : 전월 값
    결정(E) 지표   : 마지막으로 바뀌기 직전 값, 기준일(dt)은 바뀐 날
"""
import os, sys, json, time, argparse, datetime as dt, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # market-site 폴더
DATA = os.path.join(HERE, "data.json")
HIST = os.path.join(HERE, "hist")
KEYFILE = os.path.expanduser("~/.config/twokkons/keys.env")
YEARS = 10

# id: (출처, 통계코드, 주기, 항목코드, 변환)
#   ECOS 주기 D/M, 항목코드는 ECOS 항목 / FRED는 시리즈 ID
#   변환 yoy = 1년 전 같은 달 대비 증가율(%)
SPEC = {
    # 주가지수
    "sp500":  ("fred", "SP500", None, None, None),
    "nasdaq": ("fred", "NASDAQCOM", None, None, None),
    "ndx":    ("fred", "NASDAQ100", None, None, None),
    "dow":    ("fred", "DJIA", None, None, None),
    "n225":   ("fred", "NIKKEI225", None, None, None),
    "kospi":  ("ecos", "802Y001", "D", "0001000", None),
    "kosdaq": ("ecos", "802Y001", "D", "0089000", None),
    # 관심 지수
    "vix":    ("fred", "VIXCLS", None, None, None),
    # 금리·환율
    "fed":    ("fred", "DFEDTARU", None, None, None),   # 연방기금금리 목표 상단
    "bok":    ("ecos", "722Y001", "D", "0101000", None),
    "usdkrw": ("ecos", "731Y001", "D", "0000001", None),
    "us2y":   ("fred", "DGS2", None, None, None),
    "us10y":  ("fred", "DGS10", None, None, None),
    "us30y":  ("fred", "DGS30", None, None, None),
    "kr3y":   ("ecos", "817Y002", "D", "010200000", None),
    "kr5y":   ("ecos", "817Y002", "D", "010200001", None),
    "kr10y":  ("ecos", "817Y002", "D", "010210000", None),
    "kr30y":  ("ecos", "817Y002", "D", "010230000", None),
    "cd91":   ("ecos", "817Y002", "D", "010502000", None),
    "corp3y": ("ecos", "817Y002", "D", "010300000", None),
    # 원자재
    "wti":    ("fred", "DCOILWTICO", None, None, None),
    "ngas":   ("fred", "DHHNGSP", None, None, None),
    # 물가·경기
    "uscpi":   ("fred", "CPIAUCSL", None, None, "yoy"),
    "usunemp": ("fred", "UNRATE", None, None, None),
    "krcpi":   ("ecos", "901Y009", "M", "0", "yoy"),
    "krexp":   ("ecos", "901Y118", "M", "T002", "yoy"),
}
# 코픽스(은행연합회), 출처 확정 전 지표(러셀2000·유로스톡스50·상해종합·항셍·필라델피아 반도체·
# KRX 반도체·달러인덱스·금·은·구리·비트코인)는 여기에 없음 → 예시 값 유지


def load_keys():
    keys = {}
    if os.path.exists(KEYFILE):
        for line in open(KEYFILE, encoding="utf-8"):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                keys[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("ECOS_API_KEY", "FRED_API_KEY"):
        if os.environ.get(k):
            keys[k] = os.environ[k]
    return keys


def get_json(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def fetch_fred(key, sid, start):
    q = urllib.parse.urlencode({"series_id": sid, "api_key": key, "file_type": "json", "observation_start": start})
    d = get_json("https://api.stlouisfed.org/fred/series/observations?" + q)
    if "observations" not in d:
        raise RuntimeError(d.get("error_message", d))
    return [(o["date"], float(o["value"])) for o in d["observations"] if o["value"] not in (".", "")]


def fetch_ecos(key, stat, cyc, item, start):
    today = dt.date.today()
    s = start.replace("-", "")
    a, b = (s, today.strftime("%Y%m%d")) if cyc == "D" else (s[:6], today.strftime("%Y%m"))
    url = "https://ecos.bok.or.kr/api/StatisticSearch/%s/json/kr/1/100000/%s/%s/%s/%s/%s" % (
        urllib.parse.quote(key), stat, cyc, a, b, item)
    d = get_json(url)
    if "StatisticSearch" not in d:
        raise RuntimeError(d.get("RESULT", d))
    out = []
    for r in d["StatisticSearch"]["row"]:
        t, v = r["TIME"], r["DATA_VALUE"]
        if not v:
            continue
        date = "%s-%s-%s" % (t[:4], t[4:6], t[6:8]) if cyc == "D" else "%s-%s-01" % (t[:4], t[4:6])
        out.append((date, float(v.replace(",", ""))))
    return out


def yoy(rows):
    by = {d[:7]: v for d, v in rows}
    out = []
    for d, v in rows:
        y, m = int(d[:4]), d[5:7]
        prev = by.get("%d-%s" % (y - 1, m))
        if prev:
            out.append((d, round((v / prev - 1) * 100, 1)))
    return out


def spark(rows, last_year_from, n=60):
    s = [v for d, v in rows if d >= last_year_from] or [v for d, v in rows[-2:]]
    if len(s) <= n:
        return s
    step = (len(s) - 1) / (n - 1)
    return [s[round(i * step)] for i in range(n)]


def dotdate(d, monthly):
    return d[:7].replace("-", ".") if monthly else d.replace("-", ".")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--점검", dest="check", action="store_true")
    args = ap.parse_args()
    print("=== %s 실행" % dt.datetime.now().strftime("%Y-%m-%d %H:%M"), flush=True)

    keys = load_keys()
    today = dt.date.today()
    start = (today.replace(year=today.year - YEARS - 1)).isoformat()   # yoy 계산용으로 1년 더
    hist_from = today.replace(year=today.year - YEARS).isoformat()
    year_from = today.replace(year=today.year - 1).isoformat()

    data = json.load(open(DATA, encoding="utf-8"))
    ind = {x["id"]: x for x in data["ind"]}
    ok, skip, fail = [], [], []

    for id_, (src, code, cyc, item, tf) in SPEC.items():
        x = ind.get(id_)
        if not x:
            continue
        key = keys.get("FRED_API_KEY" if src == "fred" else "ECOS_API_KEY")
        if not key:
            skip.append(id_)
            continue
        try:
            rows = fetch_fred(key, code, start) if src == "fred" else fetch_ecos(key, code, cyc, item, start)
            if tf == "yoy":
                rows = yoy(rows)
            rows.sort()
            if len(rows) < 2:
                raise RuntimeError("값이 2개 미만")
        except Exception as e:
            fail.append("%s (%s)" % (id_, e))
            continue

        monthly = x["f"] == "M"
        last_d, last_v = rows[-1]
        if x["f"] == "E":
            i = len(rows) - 1
            while i > 0 and rows[i - 1][1] == last_v:
                i -= 1
            prev_v = rows[i - 1][1] if i > 0 else last_v
            dt_txt = dotdate(rows[i][0], False)
        else:
            prev_v = rows[-2][1]
            dt_txt = dotdate(last_d, monthly)
        x.update({"v": last_v, "p": prev_v, "dt": dt_txt, "sp": spark(rows, year_from), "live": True})

        h = [(d, v) for d, v in rows if d >= hist_from]
        if not args.check:
            os.makedirs(HIST, exist_ok=True)
            with open(os.path.join(HIST, id_ + ".json"), "w", encoding="utf-8") as f:
                json.dump({"d": [d for d, _ in h], "v": [v for _, v in h]}, f, ensure_ascii=False, separators=(",", ":"))
        ok.append("%s %s %s" % (id_, dt_txt, last_v))

    daily = [ind[i]["dt"] for i in ind if ind[i].get("live") and ind[i]["f"] == "D"]
    if daily:
        data["asof"] = max(daily)
    data["sample"] = not all(x.get("live") for x in data["ind"])

    print("갱신 %d개" % len(ok))
    for s in ok:
        print("  ", s)
    if skip:
        print("인증키가 없어 건너뜀 %d개: %s" % (len(skip), ", ".join(skip)))
    if fail:
        print("실패 %d개:" % len(fail))
        for s in fail:
            print("  ", s)
    if args.check:
        print("(점검 모드라 파일은 바꾸지 않았어요)")
        return
    if ok:
        with open(DATA, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        print("data.json 저장 완료 · 기준일", data["asof"])
    if fail or not ok:
        sys.exit(1)   # 자동 실행에서 실패로 표시 → GitHub이 이메일로 알림


if __name__ == "__main__":
    main()
