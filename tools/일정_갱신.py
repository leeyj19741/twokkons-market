#!/usr/bin/env python3
"""
주요 일정에 '이전 값 → 결과 값'을 채우고, 공식 발표 날짜를 일주일에 한 번 다시 확인하는 도구 (2026-12-23)

    python3 tools/일정_갱신.py            # data.json 의 cal 갱신
    python3 tools/일정_갱신.py --점검      # 파일은 바꾸지 않고 결과만 보기
    python3 tools/일정_갱신.py --날짜확인   # 일주일이 안 됐어도 날짜까지 확인

data.json cal 항목에 쓰는 칸:  vl 무엇의 값인지, pv 이전 값, rs 결과 값
  - 이전 값: 발표 전까지 계속 최신으로 두고, 발표 시각이 지나면 그대로 고정
  - 결과 값: 발표 시각이 지났고, 공식 자료에 그 달(분기·날짜) 값이 올라왔을 때만 넣는다. 없으면 비워 둔다(추측하지 않음)
  - 무료 공식 자료가 없는 일정(ISM, 일본은행, 기업 실적)은 값 없이 일정만
날짜 확인: PCE·GDP = 미국 경제분석국(BEA) 파일, 나머지 미국 지표 = FRED 발표 일정(다음 해 날짜는 올라온 뒤부터).
  바뀐 날짜는 고치고, 목록에 없는 다음 발표는 앞으로 75일 치까지 더한다. FOMC·금통위·ECB·일본은행·한국 지표·실적은 손으로 넣는다.
인증키는 시장지표_가져오기.py 와 같은 것을 쓴다.
"""
import os, re, sys, json, argparse, datetime as dt, urllib.parse, importlib.util
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data.json")
_s = importlib.util.spec_from_file_location("base", os.path.join(HERE, "tools", "시장지표_가져오기.py"))
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)
KST, ET = ZoneInfo("Asia/Seoul"), ZoneInfo("America/New_York")
BEA = "https://apps.bea.gov/API/signup/release_dates.json"
AHEAD, KEEP, NEAR = 75, 30, 14   # 앞으로 며칠 치를 더할지 / 지난 일정을 며칠 둘지 / 같은 발표로 볼 날짜 차이

# (나라, 이름에 든 말, 라벨, 종류, 자료, 날짜 확인처, 미국 발표 시각, 새로 더할 때 이름)
#   종류: yoy·mom·lvl·qoq = 달·분기 자료, gdp = 같은 분기를 세 번 발표, rate = 정책금리(날짜 자료)
SPEC = [
    ("us", "PCE", "1년 전 대비", "yoy", ("fred", "PCEPI"), ("bea", "Personal Income and Outlays"), "08:30", ("미국 %d월 개인소비지출 물가(PCE)", 3, None)),
    ("us", "GDP", "연율", "gdp", ("fred", "A191RL1Q225SBEA"), ("bea", "Gross Domestic Product"), "08:30", ("미국 %d분기 GDP %s", 2, None)),
    ("us", "CPI", "1년 전 대비", "yoy", ("fred", "CPIAUCSL"), ("fred", 10), "08:30", ("미국 %d월 소비자물가(CPI)", 3, "uscpi")),
    ("us", "PPI", "1년 전 대비", "yoy", ("fred", "PPIFIS"), ("fred", 46), "08:30", ("미국 %d월 생산자물가(PPI)", 2, None)),
    ("us", "소매판매", "전월 대비", "mom", ("fred", "RSAFS"), ("fred", 9), "08:30", ("미국 %d월 소매판매", 2, None)),
    ("us", "고용", "실업률", "lvl", ("fred", "UNRATE"), ("fred", 50), "08:30", ("미국 %d월 고용(비농업 고용·실업률)", 3, "usunemp")),
    ("us", "JOLTS", "구인", "jobs", ("fred", "JTSJOL"), ("fred", 192), "10:00", ("미국 %d월 구인 건수(JOLTS)", 1, None)),
    ("us", "금리 결정", "기준금리 상단", "rate", ("fred", "DFEDTARU"), None, None, None),
    ("eu", "금리 결정", "예금금리", "rate", ("fred", "ECBDFR"), None, None, None),
    ("kr", "금리 결정", "기준금리", "rate", ("ecos", "722Y001", "D", "0101000"), None, None, None),
    ("kr", "소비자물가", "1년 전 대비", "yoy", ("ecos", "901Y009", "M", "0"), None, None, None),
    ("kr", "수출입", "수출, 1년 전 대비", "yoy", ("ecos", "901Y118", "M", "T002"), None, None, None),
    ("kr", "산업활동", "전산업생산, 전월 대비", "mom", ("ecos", "901Y033", "M", "A00/2"), None, None, None),
    ("kr", "GDP", "전 분기 대비", "qoq", ("ecos", "200Y102", "Q", "10111"), None, None, None),
]
STAGE = ["속보치", "잠정치", "확정치"]
DOW = "월화수목금토일"


def spec_of(e):
    for s in SPEC:
        if e["c"] == s[0] and s[1] in e["t"]:
            return s


def when(e):
    """발표 시각(한국). 시각을 모르면 그날 저녁 6시로 본다"""
    h, m = (e.get("tm") or "18:00").split(":")
    return dt.datetime.combine(dt.date.fromisoformat(e["ymd"]), dt.time(int(h), int(m)), KST)


def ref_of(e, kind):
    """무엇에 대한 발표인지: 달이면 (해, 달), 분기면 (해, 분기의 첫 달)"""
    y, mon = int(e["ymd"][:4]), int(e["ymd"][5:7])
    if kind in ("gdp", "qoq"):
        m = re.search(r"(\d)분기", e["t"])
        if not m:
            return None
        q = int(m.group(1))
        return (y - 1 if q * 3 > mon else y, q * 3 - 2)
    m = re.search(r"(\d+)월", e["t"])
    return (y - 1 if int(m.group(1)) > mon else y, int(m.group(1))) if m else None


def add(ref, n):
    k = ref[0] * 12 + ref[1] - 1 + n
    return (k // 12, k % 12 + 1)


def show(kind, v):
    if kind == "rate":
        return "%.2f%%" % v
    if kind == "jobs":
        return "%d만 건" % round(v / 10)
    return "%.1f%%" % (round(v, 1) + 0.0)


class Source:
    """자료 받는 곳. 같은 자료는 한 번만 받는다"""

    def __init__(self, keys, now):
        self.k, self.now, self.c = keys, now, {}

    def rows(self, src):
        if src not in self.c:
            start = "%d-01-01" % (self.now.year - 2)
            if src[0] == "fred":
                r = base.fetch_fred(self.k["FRED_API_KEY"], src[1], start)
            elif src[2] == "Q":
                d = base.get_json("https://ecos.bok.or.kr/api/StatisticSearch/%s/json/kr/1/100/%s/Q/%dQ1/%dQ4/%s" % (
                    urllib.parse.quote(self.k["ECOS_API_KEY"]), src[1], self.now.year - 2, self.now.year, src[3]))
                r = [("%s-%02d-01" % (x["TIME"][:4], int(x["TIME"][5]) * 3 - 2), float(x["DATA_VALUE"])) for x in d["StatisticSearch"]["row"]]
            else:
                r = base.fetch_ecos(self.k["ECOS_API_KEY"], src[1], src[2], src[3], start)
            self.c[src] = sorted(r)
        return self.c[src]

    def updated(self, sid):
        """FRED가 이 자료를 마지막으로 고친 시각"""
        d = base.get_json("https://api.stlouisfed.org/fred/series?" + urllib.parse.urlencode({"series_id": sid, "api_key": self.k["FRED_API_KEY"], "file_type": "json"}))
        return dt.datetime.strptime(d["seriess"][0]["last_updated"] + "00", "%Y-%m-%d %H:%M:%S%z")

    def gdp_out(self, ref, v, t):
        """잠정·확정치가 나왔는지. 성장률이 앞 발표와 같으면 FRED가 성장률 자료의 고친 시각을 그대로 두므로(2026.12.23 확정치),
        발표 때마다 바뀌는 실질 GDP 금액(GDPC1)의 고친 시각을 보고, 그 금액으로 계산한 연율이 성장률과 맞는지도 확인한다"""
        by = {(int(d[:4]), int(d[5:7])): x for d, x in self.rows(("fred", "GDPC1"))}
        a, b = by.get(ref), by.get(add(ref, -3))
        return bool(a and b) and self.updated("GDPC1") >= t and abs(((a / b) ** 4 - 1) * 100 - v) < 0.1

    def dates(self, where, hhmm):
        """앞으로의 공식 발표 시각 목록 (한국 시간)"""
        if where[0] == "bea":
            if "bea" not in self.c:
                self.c["bea"] = base.get_json(BEA)
            out = [dt.datetime.fromisoformat(x) for x in self.c["bea"][where[1]]["release_dates"]]
        else:
            a, b = self.now.date(), self.now.date() + dt.timedelta(days=200)
            d = base.get_json("https://api.stlouisfed.org/fred/release/dates?" + urllib.parse.urlencode({
                "release_id": where[1], "api_key": self.k["FRED_API_KEY"], "file_type": "json", "realtime_start": a.isoformat(),
                "realtime_end": b.isoformat(), "include_release_dates_with_no_data": "true"}))
            t = dt.time(*map(int, hhmm.split(":")))
            out = [dt.datetime.combine(dt.date.fromisoformat(x["date"]), t, ET) for x in d["release_dates"]]
        return sorted({x.astimezone(KST) for x in out if x > self.now})


def put_when(e, t):
    e["ymd"], e["tm"] = t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
    e["d"] = "%s (%s)" % (t.strftime("%m.%d"), DOW[t.weekday()])


def fill(cal, src, now, log):
    """이전 값·결과 값 채우기. 실패한 일정 이름을 돌려준다"""
    bad, upcoming = [], set()
    for e in sorted(cal, key=lambda e: when(e)):
        s = spec_of(e)
        if not s or e.get("rs"):
            continue
        kind, t, out = s[3], when(e), now >= when(e)
        try:
            rows = src.rows(s[4])
            if kind == "rate":
                # 연준은 한국 날짜 기준 그날부터, ECB는 엿새 뒤부터 새 금리가 적용된다
                eff = dt.date.fromisoformat(e["ymd"]) + dt.timedelta(days=6 if s[0] == "eu" else 0)
                pv = [v for d, v in rows if d < e["ymd"]][-1]
                rs = next((v for d, v in rows if d >= eff.isoformat()), None) if out else None
                if not out:
                    if s in upcoming:   # 다다음 회의의 이전 값은 아직 모른다
                        e.pop("pv", None)
                        continue
                    upcoming.add(s)
            else:
                ref = ref_of(e, kind)
                if not ref:
                    continue
                by = {(int(d[:4]), int(d[5:7])): v for d, v in rows}

                def val(r):
                    if kind not in ("yoy", "mom"):
                        return by.get(r)
                    b = by.get(add(r, -12 if kind == "yoy" else -1))
                    return (by[r] / b - 1) * 100 if r in by and b else None
                if kind == "gdp" and "속보" not in e["t"]:
                    pv = val(ref)    # 잠정·확정치의 이전 값은 같은 분기의 앞 발표
                    rs = pv if out and pv is not None and src.gdp_out(ref, pv, t) else None
                    if out:
                        pv = None    # 발표 뒤에는 앞 발표 값을 알 수 없으므로 저장해 둔 값만 쓴다
                else:
                    pv, rs = val(add(ref, -3 if kind in ("gdp", "qoq") else -1)), val(ref) if out else None
        except Exception as x:
            bad.append("%s (%s)" % (e["t"], type(x).__name__))
            continue
        if pv is not None and not (out and e.get("pv")):
            e["vl"], e["pv"] = s[2], show(kind, pv)
        elif pv is None and not out:
            e.pop("pv", None)
        if rs is not None:
            e["vl"], e["rs"] = s[2], show(kind, rs)
            log.append("결과  %s %s: %s → %s" % (e["d"], e["t"], e.get("pv", "-"), e["rs"]))
    return bad


def check_dates(cal, src, now, log):
    """공식 날짜와 맞추고 다음 발표를 더한다. 실패한 이름을 돌려준다"""
    bad = []
    for s in SPEC:
        if not s[5]:
            continue
        try:
            ds = src.dates(s[5], s[6])
        except Exception as x:
            bad.append("%s 날짜 (%s)" % (s[1], type(x).__name__))
            continue
        mine = sorted((e for e in cal if spec_of(e) is s), key=when)
        used = {when(e) for e in mine}
        for e in mine:
            t = when(e)
            if t <= now or t in ds:
                continue
            near = [d for d in ds if abs((d - t).days) <= NEAR and d not in used]
            if near:
                d = min(near, key=lambda d: abs(d - t))
                old = e["d"] + " " + e.get("tm", "")
                put_when(e, d)
                used.add(d)
                log.append("날짜  %s: %s → %s %s" % (e["t"], old, e["d"], e["tm"]))
        if not mine:
            continue
        last = max(mine, key=when)
        name, imp, link = s[7]
        for d in ds:
            if (d - when(last)).days < 20 or d > now + dt.timedelta(days=AHEAD):
                continue
            ref = ref_of(last, s[3])
            if not ref:
                break
            if s[3] == "gdp":
                i = next((i for i, w in enumerate(STAGE) if w in last["t"]), None)
                if i is None:
                    break
                ref, st = (add(ref, 3), STAGE[0]) if i == 2 else (ref, STAGE[i + 1])
                title, imp = name % ((ref[1] + 2) // 3, st), 3 if st == STAGE[0] else 2
            else:
                title = name % add(ref, 1)[1]
            e = {"d": "", "t": title, "c": s[0], "imp": imp, "k": "eco", "ymd": "", "tm": ""}
            put_when(e, d)
            if link:
                e["id"] = link
            cal.append(e)
            last = e
            log.append("추가  %s %s %s" % (e["d"], e["tm"], title))
    return bad


def run(data, src, now, force=False):
    cal, log = data["cal"], []
    bad, today = [], now.date()
    chk = data.get("calchk")
    if force or not chk or (today - dt.date.fromisoformat(chk)).days >= 6:
        miss = check_dates(cal, src, now, log)
        if not miss:
            data["calchk"] = today.isoformat()
        else:
            print("날짜 확인 못 함:", ", ".join(miss))
            if chk and (today - dt.date.fromisoformat(chk)).days >= 21:
                bad += miss      # 3주 넘게 확인을 못 하면 실패로 알린다
    bad += fill(cal, src, now, log)
    old = (today - dt.timedelta(days=KEEP)).isoformat()
    data["cal"] = sorted((e for e in cal if e["ymd"] >= old), key=lambda e: (e["ymd"], e.get("tm", "")))
    return log, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--점검", dest="check", action="store_true")
    ap.add_argument("--날짜확인", dest="force", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(KST)
    data = json.load(open(DATA, encoding="utf-8"))
    log, bad = run(data, Source(base.load_keys(), now), now, a.force)
    print("\n".join(log) or "새 결과 값·바뀐 날짜 없음")
    for e in data["cal"]:
        print("  ", e["d"], e.get("tm", "     "), e["t"], "|", e.get("vl", ""), e.get("pv", ""), "→ " + e["rs"] if e.get("rs") else "")
    if not a.check:
        with open(DATA, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    if bad:
        print("실패:", ", ".join(bad))
        sys.exit(1)


if __name__ == "__main__":
    main()
