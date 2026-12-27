(function () {
'use strict';
var D = null, V = document.getElementById('view'), TOP = document.getElementById('top'), BACK = document.getElementById('back');
var CUR = '#/', PER = 1, I = {};
var CHEV = '<svg class="ico" viewBox="0 0 24 24"><path d="M9 5l7 7-7 7"></path></svg>';
var FREQ = { D: '매일', M: '매월', E: '결정할 때 (연 8회)' };
/* 국기는 이모지로 쓰지 않는다: 윈도우 PC에서는 국기 대신 'US'·'KR' 글자로 나온다 (2026-12-24) */
var FLAG = {}; [['kr', '한국'], ['us', '미국'], ['jp', '일본'], ['eu', '유럽']].forEach(function (x) { FLAG[x[0]] = '<img class="flg" src="i/flag_' + x[0] + '.svg" alt="' + x[1] + '" width="21" height="14">'; });
var ETF = 'https://twokkons.com/';
/* 화면에 내보내지 않는 칸 (나중에 다시 넣을 때 여기서 빼면 됨). 실제 값(live)이 아닌 지표도 숨김 */
var OFF_G = { cmd: 1 };

function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
function fmt(v, d) { return Number(v).toLocaleString('ko-KR', { minimumFractionDigits: d, maximumFractionDigits: d }); }
function unitTxt(x, v) { return x.u === '%' ? fmt(v, x.d) + '%' : x.u === 'pt' ? fmt(v, x.d) : fmt(v, x.d) + x.u; }
/* 오름·내림 색(빨강·파랑)은 주가지수에만. 금리·환율·VIX·물가 등은 그래프 선은 청록, 변화 숫자는 진한 회색 + ▲▼ (운영자 결정 2026-12-22: 오른다고 좋은 지표가 아님) */
function isPx(x) { return (x.g === 'mkt' && x.id !== 'vix') || x.id === 'sox' || x.id === 'krsemi'; }
/* 변화 없음은 'nochg'. 'eq'는 공용 app.css의 ETF 비교 상자(.eq) 이름이라 쓰지 않는다. 변화가 없으면 글자도 띄우지 않는다 (운영자 결정 2026-12-24) */
function updn(x) { var df = x.v - x.p; return Math.abs(df) < 1e-9 ? 'nochg' : !isPx(x) ? 'nt' : df > 0 ? 'up' : 'dn'; }
function chg(x) {
  var df = x.v - x.p, cls = updn(x), ar = df > 1e-9 ? '▲' : df < -1e-9 ? '▼' : '';
  var t = x.u === '%' ? ar + ' ' + fmt(Math.abs(df), x.d) + '%p'
    : ar + ' ' + fmt(Math.abs(df), x.d) + (x.u === 'pt' ? '' : x.u) + ' (' + (df >= 0 ? '+' : '-') + fmt(Math.abs(df / x.p * 100), 2) + '%)';
  if (Math.abs(df) < 1e-9) t = '';
  return { cls: cls, t: t };
}
function prevLbl(x) { return x.f === 'D' ? '전일 대비' : x.f === 'M' ? '전월 대비' : '직전 대비'; }

/* ---------- 예시 시계열 (API 연결 전 화면 확인용) ---------- */
function rng(seed) { var s = 0; for (var i = 0; i < seed.length; i++) s = (s * 31 + seed.charCodeAt(i)) >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function gauss(r) { var u = r() || 1e-9, v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
var HC = {};   /* 실제 과거 값: hist/<id>.json → { d: [날짜], v: [값] } */
function loadHist(x) {
  if (HC[x.id]) return Promise.resolve(HC[x.id]);
  return fetch('hist/' + x.id + '.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (h) { HC[x.id] = h; return h; });
}
function histSlice(x, yrs) {
  var h = HC[x.id], last = h.d[h.d.length - 1], from = (+last.slice(0, 4) - yrs) + last.slice(4), i = 0;
  while (i < h.d.length - 2 && h.d[i] < from) i++;
  return { s: h.v.slice(i), d: h.d.slice(i) };
}
function series(x, yrs) {
  if (x.live && HC[x.id]) return histSlice(x, yrs).s;
  var key = x.id + yrs; if (I[key]) return I[key];
  var r = rng(x.id), out;
  if (x.f === 'E') {
    var n = yrs * 12, a = [x.v], cur = x.v;
    for (var i = 1; i < n; i++) { var u = r(); if (u < 0.07) cur = Math.max(0.5, cur - x.step); else if (u < 0.13) cur = Math.min(5.5, cur + x.step); a.push(cur); }
    out = a.reverse();
  } else {
    var n2 = x.f === 'D' ? yrs * 250 : yrs * 12, b = [x.v, x.p], c = x.p, mul = x.u !== '%';
    for (var j = 2; j < n2; j++) { var z = gauss(r); c = mul ? c / (1 + (x.drift || 0) + x.vol * z) : c - x.vol * z * (x.f === 'D' ? 0.15 : 1); if (!mul && x.g === 'rate') c = Math.max(0.3, c); b.push(c); }
    out = b.reverse();
  }
  I[key] = out; return out;
}
function spark(x) {
  var s = x.live && x.sp && x.sp.length > 1 ? x.sp : series(x, 1), w = 96, h = 30, mn = Math.min.apply(null, s), mx = Math.max.apply(null, s), rg = mx - mn || 1, st = Math.max(1, Math.floor(s.length / 60));
  var pts = []; for (var i = 0; i < s.length; i += st) pts.push([i / (s.length - 1) * w, h - 2 - (s[i] - mn) / rg * (h - 4)]);
  pts.push([w, h - 2 - (s[s.length - 1] - mn) / rg * (h - 4)]);
  return '<svg class="spk ' + chg(x).cls + '" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" aria-hidden="true"><polyline points="' + pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ') + '"></polyline></svg>';
}
function chart(x, yrs) {
  if (x.live && !HC[x.id]) return '<div class="chart ' + chg(x).cls + '" data-yrs="' + yrs + '"><p class="cload">그래프를 불러오는 중이에요.</p></div>';
  var s = series(x, yrs), W = 640, H = 300, pl = 8, pr = 96, pt = 18, pb = 40, mn = Math.min.apply(null, s), mx = Math.max.apply(null, s);
  if (mx - mn < 1e-9) { mn -= 0.5; mx += 0.5; }
  var pad = (mx - mn) * 0.08; mn -= pad; mx += pad;
  var X = function (i) { return pl + i / (s.length - 1) * (W - pl - pr); }, Y = function (v) { return pt + (1 - (v - mn) / (mx - mn)) * (H - pt - pb); };
  var st = Math.max(1, Math.floor(s.length / 320)), d = '';
  for (var i = 0; i < s.length; i += st) d += (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(s[i]).toFixed(1);
  d += 'L' + X(s.length - 1).toFixed(1) + ' ' + Y(s[s.length - 1]).toFixed(1);
  /* 눈금은 1·2·2.5·5 단위의 딱 떨어지는 값, 아래에는 실제 날짜 (2026-12-23) */
  var grid = '', k, p10 = Math.pow(10, Math.floor(Math.log(mx - mn) / Math.LN10)), gs = [5, 2.5, 2, 1, 0.5, 0.25, 0.2, 0.1].map(function (m) { return m * p10; }).filter(function (v) { return Math.floor(mx / v + 1e-9) - Math.ceil(mn / v - 1e-9) >= 2; })[0], gd = 0;
  while (gd < 4 && Math.abs(gs * Math.pow(10, gd) - Math.round(gs * Math.pow(10, gd))) > 1e-6) gd++;
  if (x.u === '%' && gd < 1 && gs < 10) gd = 1;
  var dts = x.live && HC[x.id] ? histSlice(x, yrs).d : null, ym = function (i) { return dts[i].slice(0, 7).replace('-', '.'); }, mid = Math.round((s.length - 1) / 2);
  for (k = Math.ceil(mn / gs - 1e-9); k * gs <= mx + 1e-9; k++) { var gv = k * gs, gy = Y(gv); grid += '<line x1="' + pl + '" x2="' + (W - pr) + '" y1="' + gy.toFixed(1) + '" y2="' + gy.toFixed(1) + '"></line><text x="' + (W - pr + 8) + '" y="' + (gy + 4).toFixed(1) + '">' + fmt(Math.abs(gv) < 1e-9 ? 0 : gv, gd) + '</text>'; }
  var lx = X(s.length - 1), ly = Y(s[s.length - 1]), c = chg(x).cls;
  return '<div class="chart ' + c + '" data-yrs="' + yrs + '"><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(x.n) + ' ' + yrs + '년 추이"><g class="gr">' + grid + '</g>' +
    '<path class="ar" d="' + d + 'L' + X(s.length - 1).toFixed(1) + ' ' + (H - pb) + 'L' + pl + ' ' + (H - pb) + 'Z"></path><path class="ln" d="' + d + '"></path>' +
    '<circle cx="' + lx.toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="6"></circle><text class="xl" x="' + pl + '" y="' + (H - 8) + '">' + (dts ? ym(0) : yrs + '년 전') + '</text>' + (dts ? '<text class="xl" x="' + X(mid).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + ym(mid) + '</text>' : '') + '<text class="xl" x="' + (W - pr) + '" y="' + (H - 8) + '" text-anchor="end">' + (dts ? ym(s.length - 1) : '최근') + '</text>' +
    '<line class="hv" x1="0" x2="0" y1="' + pt + '" y2="' + (H - pb) + '" style="display:none"></line></svg><div class="tt" hidden></div></div>';
}
/* 큰 그래프 선·면이 왼쪽부터 그려지기 (2026-12-21, 운영자 요청). hold면 10년치 자료를 받는 중이라 그리지 않고 기다림 */
function drawChart(box, hold) {
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var els = box.querySelectorAll('.ln,.ar,circle');
  [].forEach.call(els, function (el) { el.classList.add('draw'); });
  if (!hold) setTimeout(function () { [].forEach.call(els, function (el) { el.classList.add('go'); }); }, 30);
}
function bindChart(x, hold) {
  var box = V.querySelector('.chart'); if (!box || !box.querySelector('svg')) return;
  drawChart(box, hold);
  var yrs = +box.dataset.yrs, s = series(x, yrs), dts = x.live && HC[x.id] ? histSlice(x, yrs).d : null, svg = box.querySelector('svg'), hv = box.querySelector('.hv'), tt = box.querySelector('.tt');
  var W = 640, pl = 8, pr = 96;
  var move = function (e) {
    var r = svg.getBoundingClientRect(), cx = (e.touches ? e.touches[0].clientX : e.clientX) - r.left, sx = cx / r.width * W;
    var i = Math.round((sx - pl) / (W - pl - pr) * (s.length - 1)); i = Math.max(0, Math.min(s.length - 1, i));
    var px = pl + i / (s.length - 1) * (W - pl - pr); hv.setAttribute('x1', px); hv.setAttribute('x2', px); hv.style.display = '';
    var ago = s.length - 1 - i, unit = x.f === 'D' ? '영업일' : '개월', when = dts ? (x.f === 'M' ? dts[i].slice(0, 7) : dts[i]).replace(/-/g, '.') : (ago ? ago + unit + ' 전' : '최근');
    tt.hidden = false; tt.innerHTML = '<b>' + unitTxt(x, s[i]) + '</b><small>' + when + '</small>';
    tt.style.left = Math.min(Math.max(px / W * 100, 12), 82) + '%';
  };
  var out = function () { hv.style.display = 'none'; tt.hidden = true; };
  svg.addEventListener('pointermove', move); svg.addEventListener('pointerleave', out); svg.addEventListener('touchmove', move, { passive: true }); svg.addEventListener('touchend', out);
}

/* ---------- 공통 ---------- */
function setNav(t) { document.querySelectorAll('.tab button').forEach(function (b) { b.setAttribute('aria-current', b.dataset.t === t ? 'true' : 'false'); }); }
function render(html, v, tab, isHome) {
  V.dataset.v = v; V.innerHTML = html; setNav(tab);
  BACK.hidden = !!isHome; TOP.classList.toggle('on-hero', !!isHome); TOP.classList.toggle('solid', !isHome);
  window.scrollTo(0, 0);
  spkWatch();
  rowAlign(); if (document.fonts && document.fonts.ready) document.fonts.ready.then(rowAlign);
}
/* 그래프선이 화면에 들어오면 왼쪽부터 그려지기 (2026-12-21, 운영자 요청). '동작 줄이기'를 켠 사람은 그대로 보여 줌 */
/* 목록의 그래프를 한 줄로: 오른쪽 숫자 칸을 그 목록에서 가장 긴 것에 맞춤 (운영자 요청 2026-12-22) */
function rowAlign() {
  V.querySelectorAll('.list').forEach(function (l) {
    l.style.removeProperty('--rw'); var w = 0;
    l.querySelectorAll('.mr .r').forEach(function (r) { w = Math.max(w, r.getBoundingClientRect().width); });
    if (w) l.style.setProperty('--rw', Math.ceil(w) + 'px');
  });
}
function spkWatch() {
  if (!('IntersectionObserver' in window) || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)) return;
  var els = V.querySelectorAll('.spk'); if (!els.length) return;
  /* 선을 감춘 상태에서는 화면에 들어온 것을 알 수 없어서, 선이 든 상자를 지켜본다 */
  var io = new IntersectionObserver(function (es) {
    var n = 0;
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      var box = e.target; io.unobserve(box);
      var sp = box.querySelectorAll('.spk.draw:not(.go)'), d = n++ * 120;
      setTimeout(function () { [].forEach.call(sp, function (el) { el.classList.add('go'); }); }, 30 + d);
    });
  }, { threshold: .3 });
  var boxes = [];
  els.forEach(function (el) { el.classList.add('draw'); var b = el.parentNode; if (boxes.indexOf(b) < 0) { boxes.push(b); io.observe(b); } });
}
function head(t, s) { return '<div class="phead"><h2>' + esc(t) + '</h2>' + (s ? '<p>' + esc(s) + '</p>' : '') + '</div>'; }
/* 주소(해시)와 브라우저 기록을 함께 씀: 휴대폰 뒤로가기·주소 공유가 사이트 안에서 동작 */
function depth() { return (history.state && history.state.d) || 0; }
function nav(h, d) { if (h === CUR) return; CUR = h; history.pushState({ d: d }, '', urlOf(h)); route(); }
function go(h) { nav(h, depth() + 1); }
/* 주요 일정만 진짜 주소 /market/calendar/ (검색용, 2026-12-27). 예전 #/cal 주소로 와도 열리고 주소만 바꿔 둔다. 틀은 tools/일정_페이지.py가 만듦 */
/* 화면 제목, 제목 아래 설명, 검색 제목 */
var CALT = ['이번 주 경제 일정', '주요 경제지표와 금리 결정, 기업 실적 발표를 한국 시간으로 정리했어요. 결과가 나오면 이전 값과 나란히 보여 드려요.', '이번 주 경제지표 발표 일정, 한국 시간'];
function urlOf(h) { return h === '#/cal' ? '/market/calendar/' : '/market/' + (h === '#/' ? '' : h); }
function fromUrl(l) { l = l || location; var h = l.hash; return /^#\/(i|g|cal|buy)/.test(h) ? h : /\/calendar\/?$/.test(l.pathname) && !/^#\//.test(h) ? '#/cal' : '#/'; }
function norm() { if (fromUrl() === '#/cal' && location.pathname + location.hash !== urlOf('#/cal')) history.replaceState(history.state, '', urlOf('#/cal') + location.search); }
norm();
function qs(h) { var o = {}; (h.split('?')[1] || '').split('&').forEach(function (kv) { if (!kv) return; var a = kv.split('='); o[a[0]] = decodeURIComponent(a[1] || ''); }); return o; }
function ind(id) { return D.ind.filter(function (x) { return x.id === id; })[0]; }
function grp(id) { return D.groups.filter(function (g) { return g.id === id; })[0]; }
/* 지표 출처(운영자 결정 2026-12-26: 다시 표시). 목록은 자료를 받은 곳, 지표 하나는 만든 기관까지 */
function srcLine(L, one) {
  if (one) { var m = /^(.*?)\s*\((.+)\)$/.exec(one.src || ''), nm = function (t) { return t.replace(/^FRED$/, '미국 세인트루이스 연준 FRED'); }; return one.src ? '<p class="bsrc">출처: ' + esc(one.n) + '_' + esc(m ? m[1] + '·' + nm(m[2]) : one.src) + '(' + esc(one.dt) + ')</p>' : ''; }
  var o = []; if (L.some(function (x) { return /ECOS/.test(x.src); })) o.push('국내 지표_한국은행 ECOS'); if (L.some(function (x) { return /FRED/.test(x.src); })) o.push('해외 지표_미국 세인트루이스 연준 FRED');
  return o.length ? '<p class="bsrc">출처: ' + o.join(', ') + '</p>' : '';
}
function footer() {
  return '<div class="notice"><b>이용 유의사항</b><ul>' +
    '<li>본 서비스에서 제공하는 정보는 시장 상황을 이해하기 위한 참고 자료이며, 투자 권유나 시장 전망이 아닙니다.</li>' +
    '<li>지표는 발표 기관의 자료를 하루 두 번(아침·저녁) 반영하며, 실시간 시세와 다를 수 있습니다.</li>' +
    '<li>정보의 정확성이나 완전성을 보장하지 않으며, 투자에 대한 최종 판단과 책임은 투자자 본인에게 있습니다.</li></ul></div>' +
    '<div class="contact"><b>문의</b><a href="mailto:twokkons@gmail.com?subject=%5Btwokkons.com%20%EB%AC%B8%EC%9D%98%5D">✉️ twokkons@gmail.com</a><a href="https://www.instagram.com/twokkons/" target="_blank" rel="noopener">📷 인스타그램 @twokkons</a></div>' +
    '<p class="legal">문의 시 제공하신 개인정보(이메일 주소)는 문의 답변 목적으로만 이용됩니다.<br><a href="https://twokkons.com/privacy/" style="color:inherit;text-decoration:underline">개인정보처리방침</a><br>© 2026 투꼰. All rights reserved.</p>';
}
function mcard(x) {
  var c = chg(x);
  return '<button class="mc" data-go="#/i?id=' + x.id + '"><span class="mn">' + esc(x.n) + '</span><b class="mv num">' + unitTxt(x, x.v) + '</b><span class="mch num ' + c.cls + '">' + (c.t || '&nbsp;') + '</span>' + spark(x) + '</button>';
}
function mrow(x) {
  var c = chg(x);
  return '<button class="mr" data-go="#/i?id=' + x.id + '"><span class="t"><b>' + esc(x.n) + '</b>' + (x.intro ? '<small>' + esc(x.intro) + '</small>' : '') + '</span>' + spark(x) + '<span class="r num"><b>' + (x.id === 'spread' ? (x.v > 0 ? '+' : x.v < 0 ? '-' : '') + fmt(Math.abs(x.v), 2) + '%p' : unitTxt(x, x.v)) + '</b>' + (c.t ? '<small class="' + c.cls + '">' + c.t + '</small>' : '') + '</span></button>';
}
var CATN = { rate: '금리 결정', eco: '경제 지표', earn: '기업 실적' };
/* 일정과 관련된 지표 화면이 있으면 '지표 보기' (data.json cal의 id) */
function calGo(e) { var x = e.id && ind(e.id); return x && x.live ? '<button class="cgo" data-go="#/i?id=' + x.id + '" aria-label="' + esc(x.n) + ' 지표 보기">지표 보기 ' + CHEV + '</button>' : ''; }
function calRow(e) { return '<li data-cat="' + e.k + '"' + (e.ymd < ymd(new Date()) && !e.rs ? ' class="past"' : '') + '><span class="cd num">' + esc(e.d) + (e.tm ? '<small class="ctm">' + esc(e.tm) + '</small>' : '') + '</span><span class="ct"><em class="ck ' + e.k + '">' + CATN[e.k] + '</em><span>' + (FLAG[e.c] || '') + ' ' + esc(e.t) + '</span>' + calVal(e, true) + calGo(e) + '</span><span class="imp" aria-label="중요도 ' + e.imp + '">' + '●●●'.slice(0, e.imp) + '<i>' + '●●●'.slice(e.imp) + '</i></span></li>'; }

/* ---------- 화면 ---------- */
var WK = 0, DOW = ['일', '월', '화', '수', '목', '금', '토'];
function ymd(dt) { return dt.getFullYear() + '-' + ('0' + (dt.getMonth() + 1)).slice(-2) + '-' + ('0' + dt.getDate()).slice(-2); }
function md(dt) { return (dt.getMonth() + 1) + '.' + dt.getDate(); }
/* 홈에서 아래로 내리면 위쪽 메뉴에 바탕색 (ETF·예적금과 같게, 2026-12-21) */
window.addEventListener('scroll', function () { if (TOP.classList.contains('on-hero')) TOP.classList.toggle('solid', window.scrollY > 40); }, { passive: true });
/* 홈 일정: 하나를 한 줄로 (2026-12-22). 휴대폰은 국기+짧은 이름, PC는 전체 이름과 분류까지 */
function calShort(t) {
  return t.replace(/^(미국|한국) /, '').replace('개인소비지출 물가(PCE)', 'PCE 물가').replace('연준(FOMC)', 'FOMC').replace('유럽중앙은행(ECB)', 'ECB').replace('한국은행 금융통화위원회', '한국은행').replace(/\([^)]*\)/g, '').replace('12월·연간', '12월').replace('의사록 공개', '의사록').replace(/(제조업|서비스업)지수/, '$1').replace(' 발표', '');
}
/* 이전 값 → 결과 값 (tools/일정_갱신.py가 채움). 홈은 한 줄: 휴대폰은 발표 뒤 결과 값만, PC는 이전 값까지 (운영자 결정 2026-12-23) */
function calVal(e, full) {
  if (!e.pv && !e.rs) return '';
  var pv = e.pv ? (full || !e.rs ? '이전 ' : '') + esc(e.pv) : '';
  return '<span class="cv num">' + (full ? esc(e.vl) + ' ' : '') + (e.rs ? (pv ? '<span class="pv">' + pv + '<i>→</i></span>' : '') + '<span class="rs">' + (full ? '결과 ' : '') + '<b>' + esc(e.rs) + '</b></span>' : pv) + '</span>';
}
function calLine(e, i, k, today) {
  var x = e.id && ind(e.id), on = x && x.live, tag = on ? 'button' : 'div';
  return '<' + tag + ' class="wl' + (i ? '' : ' f') + (e.rs ? ' done' : k < today ? ' past' : '') + (k === today ? ' on' : '') + '"' + (on ? ' data-go="#/i?id=' + x.id + '"' : '') + '><span class="ld num">' + (i ? '' : '<b>' + DOW[new Date(k + 'T00:00').getDay()] + '</b> ' + md(new Date(k + 'T00:00'))) + '</span><span class="lt num">' + esc(e.tm || '') + '</span><span class="ln">' + (FLAG[e.c] || '') + ' <span class="ls">' + esc(calShort(e.t)) + '</span><span class="lf">' + esc(e.t) + '</span></span><em class="ck ' + e.k + '">' + CATN[e.k] + '</em><span class="lv">' + calVal(e) + '</span><span class="imp" aria-label="중요도 ' + e.imp + '">' + '●●●'.slice(0, e.imp) + '<i>' + '●●●'.slice(e.imp) + '</i></span><span class="lc">' + (on ? CHEV : '') + '</span></' + tag + '>';
}
/* PC 홈: 일정이 적은 주에는 그 뒤 일정을 이어서 모두 6줄까지 (화면 폭 960px부터 보임) */
function calNext(fri, today) {
  var end = ymd(fri), mon = new Date(fri), prev = '', h = ''; mon.setDate(mon.getDate() - 4);
  var n = D.cal.filter(function (e) { return e.ymd >= ymd(mon) && e.ymd <= end; }).length; if (n > 4) return '';
  D.cal.filter(function (e) { return e.ymd > end; }).slice(0, 6 - n).forEach(function (e) { h += calLine(e, e.ymd === prev ? 1 : 0, e.ymd, today); prev = e.ymd; });
  return h && '<div class="wnx"><p>이어지는 일정</p>' + h + '</div>';
}
function week(delta) {
  var box = document.getElementById('wkv'); if (!box) return;
  var now = new Date(), base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (base.getDay() === 6) base.setDate(base.getDate() + 2); else if (base.getDay() === 0) base.setDate(base.getDate() + 1);
  WK = Math.max(-1, Math.min(5, WK + delta)); /* 지난주 결과까지 볼 수 있게 */
  var mon = new Date(base); mon.setDate(base.getDate() - (base.getDay() + 6) % 7 + WK * 7);
  var days = [0, 1, 2, 3, 4].map(function (k) { var x = new Date(mon); x.setDate(mon.getDate() + k); return x; });
  var today = ymd(now), n = WK + (now.getDay() === 6 || now.getDay() === 0 ? 1 : 0), lbl = n < 0 ? '지난주' : n === 0 ? '이번 주' : n === 1 ? '다음 주' : n + '주 뒤';
  box.innerHTML = '<div class="wnav"><button data-wk="-1" aria-label="이전 주"' + (WK > -1 ? '' : ' disabled') + '><svg class="ico" viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"></path></svg></button><span><b>' + lbl + '</b> ' + md(days[0]) + ' ~ ' + md(days[4]) + '</span><button data-wk="1" aria-label="다음 주"' + (WK < 5 ? '' : ' disabled') + '>' + CHEV + '</button></div>' +
    '<div class="wlist">' + (days.map(function (dt) { var k = ymd(dt); return D.cal.filter(function (e) { return e.ymd === k; }).map(function (e, i) { return calLine(e, i, k, today); }).join(''); }).join('') || '<p class="wn">이 주에는 주요 일정이 없어요.</p>') + calNext(days[4], today) + '</div>';
  box.querySelectorAll('[data-wk]').forEach(function (b) { b.onclick = function () { week(+b.dataset.wk); }; });
}
/* 흐르는 주요 지표 띠 (홈 맨 위, 증권사 화면처럼) */
var TICK = ['kospi', 'kosdaq', 'usdkrw', 'sp500', 'nasdaq', 'dow', 'n225', 'us10y', 'kr10y', 'bok', 'fed'];
function ticker() {
  var xs = TICK.map(ind).filter(Boolean);
  if (!xs.length) return '';
  var it = xs.map(function (x) {
    var df = x.v - x.p, cls = updn(x), ar = df > 1e-9 ? '▲ ' : df < -1e-9 ? '▼ ' : '';
    var t = Math.abs(df) < 1e-9 ? '' : x.u === '%' ? ar + fmt(Math.abs(df), x.d) + '%p' : ar + fmt(Math.abs(df / x.p * 100), 2) + '%';
    return '<button class="ti" data-go="#/i?id=' + x.id + '"><span class="tn">' + esc(x.n) + (/\d{2}\.\d{2}$/.test(x.dt || '') ? ' <small>' + x.dt.slice(-5) + '</small>' : '') + '</span><span class="tvl num">' + unitTxt(x, x.v) + (t ? ' <em class="' + cls + '">' + t + '</em>' : '') + '</span></button>';
  }).join('');
  /* 지표마다 기준일이 달라서(미국은 하루 늦음, 기준금리는 바뀐 날) 날짜는 칸마다 따로 표시 */
  return '<div class="tick" role="region" aria-label="주요 지표"><div class="tl"><i aria-hidden="true"></i>주요 지표</div>' +
    '<div class="tw"><div class="tt" style="--n:' + xs.length + '">' + it + '<span class="dup" aria-hidden="true">' + it.replace(/<button /g, '<button tabindex="-1" ') + '</span></div></div></div>';
}
function home() {
  WK = 0;
  var g = function (id) { return D.ind.filter(function (x) { return x.g === id; }); };
  var sec = function (gr, i, extra) {
    return '<section class="blk gs' + i + '"><div class="bh"><h2>' + esc(gr.name) + '</h2><button class="more" data-go="#/g?id=' + gr.id + '">전체 보기 ' + (g(gr.id).length > 4 ? '<span class="num">' + g(gr.id).length + '</span> ' : '') + CHEV + '</button></div><div class="mgrid">' + g(gr.id).slice(0, 4).map(mcard).join('') + (extra || '') + '</div></section>';
  };
  render('<section class="hero"><div class="art" aria-hidden="true"><img class="a1" src="i/h4_candle.webp" alt=""><img class="a2 usd" src="i/h4_coin_usd.webp" alt=""><img class="a3" src="i/h4_coin_won.webp" alt=""><img class="a4" src="i/h4_star.webp" alt=""></div>' +
    '<h1>시장 한눈에 보기</h1><p class="s1">투자 전에 <span class="mt">꼭 확인하세요</span></p><p class="s2">주가·금리·환율과 주요 일정을 매일 정리해요.</p></section>' +
    ticker() +
    '<p class="asof">기준일 ' + esc(D.asof) + '</p>' +
    buyAd() +
    '<section class="blk wk h2l"><div class="bh"><h2>다가오는 주요 일정</h2><a class="more" href="/market/calendar/">전체 보기 ' + CHEV + '</a></div><div id="wkv"></div></section>' + buySec() +
    D.groups.map(function (gr, i) { return sec(gr, i); }).join('') + srcLine(D.ind) +
    footer(), 'home', 'home', true);
  week(0);
}
function group(id) {
  var gr = grp(id); if (!gr) return home();
  var list = D.ind.filter(function (x) { return x.g === id; });
  render(head(gr.name) + '<div class="list">' + list.map(mrow).join('') + '</div>' + srcLine(list) + footer(), 'g', id);
}
var BACKNAV = false; // 뒤로 온 화면에서는 숫자를 다시 움직이지 않는다
function detail(id) {
  var x = ind(id); if (!x) return home();
  var c = chg(x), gr = grp(x.g);
  var rel = (x.rel || []).map(function (r) { return r[1] === 'etf' ? '<a class="rl" href="' + ETF + '" target="_blank" rel="noopener"><img src="i/chart.png" alt=""><span><b>' + esc(r[0]) + '</b><small>ETF 쉽게 고르기</small></span>' + CHEV + '</a>' : '<a class="rl" href="' + ETF + 'bank/" target="_blank" rel="noopener"><img src="i/bank_won.png" alt=""><span><b>' + esc(r[0]) + '</b><small>예적금·대출 쉽게 고르기</small></span>' + CHEV + '</a>'; }).join('');
  var val = id === 'spread' ? (x.v > 0 ? '+' : x.v < 0 ? '-' : '') + fmt(Math.abs(x.v), 2) + '%p' : unitTxt(x, x.v);
  render('<div class="dhero"><div class="tags"><span class="tg" style="--c:var(--tkd)">' + esc(gr.name) + '</span><span class="tg">' + FREQ[x.f] + ' 발표</span></div><h2>' + esc(x.n) + '</h2>' +
    '<div class="cd">' + esc(x.note ? x.note + ' · ' : '') + '기준일 ' + esc(x.dt) + '</div>' +
    '<div class="big"><b class="num">' + val + '</b>' + (c.t ? '<span class="num ' + c.cls + '">' + prevLbl(x) + ' ' + c.t + '</span>' : '') + '</div>' +
    '<div class="seg pseg">' + [1, 5, 10].map(function (y) { return '<button data-per="' + y + '" aria-pressed="' + (y === PER) + '">' + y + '년</button>'; }).join('') + '</div>' + chart(x, PER) + '</div>' +
    '<div class="card"><h3>기본 정보</h3><dl class="dl num"><dt>최근 값</dt><dd>' + val + '</dd><dt>이전 값</dt><dd>' + (id === 'spread' ? (x.p > 0 ? '+' : x.p < 0 ? '-' : '') + fmt(Math.abs(x.p), 2) + '%p' : unitTxt(x, x.p)) + '</dd><dt>기준일</dt><dd>' + esc(x.dt) + '</dd><dt>발표 주기</dt><dd>' + FREQ[x.f] + '</dd></dl></div>' +
    (rel ? '<div class="card"><h3>함께 보면 좋아요</h3><div class="rls">' + rel + '</div></div>' : '') + srcLine(null, x) + footer(), 'det', x.g);
  if (window.FX && !BACKNAV) FX.count(V.querySelector('.dhero .big b'));
  V.querySelectorAll('[data-per]').forEach(function (b) { b.onclick = function () { PER = +b.dataset.per; V.querySelector('.chart').outerHTML = chart(x, PER); V.querySelectorAll('[data-per]').forEach(function (z) { z.setAttribute('aria-pressed', z === b); }); bindChart(x); }; });
  var wait = x.live && !HC[x.id];
  bindChart(x, wait);
  if (wait) loadHist(x).then(function () { var c = V.querySelector('.chart'); if (c && CUR === '#/i?id=' + x.id) { c.outerHTML = chart(x, PER); bindChart(x); } }, function () { var c = V.querySelector('.chart'); if (c) drawChart(c); });
}
function cal() {
  /* 이번 주(월~일)·다음 주·그 뒤·지난 일정으로 나눔. 날짜는 여는 순간 기준 */
  var n = new Date(), day = function (k) { return ymd(new Date(n.getFullYear(), n.getMonth(), n.getDate() - (n.getDay() + 6) % 7 + k)); }, a = day(0), b = day(7), c = day(14);
  var sp = function (f, t) { var x = new Date(f + 'T00:00'), y = new Date(t + 'T00:00'); y.setDate(y.getDate() - 1); return md(x) + ' ~ ' + md(y); };
  var G = [['이번 주', sp(a, b), function (e) { return e.ymd >= a && e.ymd < b; }], ['다음 주', sp(b, c), function (e) { return e.ymd >= b && e.ymd < c; }], ['그 뒤 일정', '', function (e) { return e.ymd >= c; }], ['지난 일정', '', function (e) { return e.ymd < a; }]];
  render(head(CALT[0], CALT[1]) +
    '<div class="seg cseg">' + [['all', '전체'], ['rate', '금리 결정'], ['eco', '경제 지표'], ['earn', '기업 실적']].map(function (o, i) { return '<button data-k="' + o[0] + '" aria-pressed="' + (i === 0) + '">' + o[1] + '</button>'; }).join('') + '</div>' +
    G.map(function (g, i) { var L = D.cal.filter(g[2]); return !L.length && i > 1 ? '' : '<div class="card calg"><h3>' + g[0] + (g[1] ? '<small class="num">' + g[1] + '</small>' : '') + '</h3><ul class="cal">' + L.map(calRow).join('') + '</ul><p class="wn"' + (L.length ? ' hidden' : '') + '>해당하는 주요 일정이 없어요.</p></div>'; }).join('') +
    '<div class="card ex"><h3>일정 유의사항</h3><p>●이 많을수록 시장이 주목하는 발표입니다. ●●● 발표는 결과가 예상과 다르면 주가·환율·금리가 크게 움직일 수 있습니다. 날짜는 한국 시간 기준이며, 발표 기관 사정으로 변경될 수 있습니다.</p></div>' + footer(), 'cal', 'cal');
  V.querySelectorAll('[data-k]').forEach(function (b) { b.onclick = function () { var k = b.dataset.k; V.querySelectorAll('[data-k]').forEach(function (z) { z.setAttribute('aria-pressed', z === b); }); V.querySelectorAll('.calg').forEach(function (g) { var m = 0; g.querySelectorAll('li').forEach(function (li) { li.hidden = k !== 'all' && li.dataset.cat !== k; if (!li.hidden) m++; }); g.querySelector('.wn').hidden = !!m; }); }; });
}
/* 서학개미 미국 주식 순매수 (buy.json, 주 1회) */
var BUY = null, BK = 'all';
function usd(v) { return v >= 1e8 ? fmt(v / 1e8, 2) + '억 달러' : fmt(Math.round(v / 1e4), 0) + '만 달러'; }
function krw(v) { return '약 ' + fmt(Math.round(v * BUY.fx / 1e8), 0) + '억 원'; }
function brow(x) {
  var mv = !x.pr ? '<em class="bn">신규</em>' : x.pr === x.r ? '<em>–</em>' : x.pr > x.r ? '<em class="up">▲' + (x.pr - x.r) + '</em>' : '<em class="dn">▼' + (x.r - x.pr) + '</em>';
  var tg = (x.k === 'e' ? '<i class="btg etf">' + (/ETN$/.test(x.en) ? 'ETN' : 'ETF') + '</i>' : '') + (x.tag ? '<i class="btg' + (/인버스/.test(x.tag) ? ' inv' : '') + '">' + esc(x.tag) + '</i>' : '');
  var main = x.k === 'e' && x.t ? x.t : x.n, sub = x.en + (x.k === 's' && x.t && x.t !== x.en ? ' · ' + x.t : '');
  var h = '<span class="brk num"><b>' + x.r + '</b>' + mv + '</span><span class="bnm"><b>' + esc(main) + tg + '</b><small>' + esc(sub) + '</small></span><span class="bam num"><b>' + usd(x.a) + '</b><small>' + krw(x.a) + '</small></span><span class="bgo">' + (x.on ? CHEV : '') + '</span>';
  return x.on ? '<a class="brw" href="/etf/' + x.t + '/">' + h + '</a>' : '<div class="brw">' + h + '</div>';
}
/* 홈 서학개미 배너. '지난주'는 자료가 정말 지난주(월~일) 것일 때만 쓰고, 아니면 날짜만 보여 준다. 사라고 권하는 말은 쓰지 않는다 */
function buyAd() {
  if (!BUY) return '';
  var m = /^(\d{4})\.(\d{1,2})\.(\d{1,2})/.exec(BUY.src || ''), n = new Date(), mon = new Date(n.getFullYear(), n.getMonth(), n.getDate() - (n.getDay() + 6) % 7 - 7);
  var last = m && Math.abs(new Date(+m[1], m[2] - 1, +m[3]) - mon) < 5 * 864e5 && new Date(+m[1], m[2] - 1, +m[3]) >= mon;
  return '<button class="gbad" data-go="#/buy"><span class="gt"><small class="num">' + esc(BUY.week) + ' 미국 주식 순매수</small><b>서학개미는<br> ' + (last ? '지난주 ' : '') + '뭘 샀을까?</b><span class="gp">국내 투자자가 많이 산 미국 주식과 ETF 순위예요.</span><i>순위 보기 ›</i></span><img src="i/ant_bag.webp" width="385" height="549" alt=""></button>';
}
function buySec() { return !BUY ? '' : '<section class="blk bsec h2r"><div class="bh"><h2>서학개미 미국 주식 순매수</h2><button class="more" data-go="#/buy">전체 보기 ' + CHEV + '</button></div><div class="blist"><p class="bwk num">' + BUY.week + '</p>' + BUY.rows.slice(0, 5).map(brow).join('') + '</div></section>'; }
/* 카톡으로 보내기: ETF 사이트의 /kko.js·/card.js를 함께 씀 */
var SHI = '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:17px;height:17px"><path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>';
function toast(m) { var t = document.getElementById('toast'); if (!t) { t = document.createElement('div'); t.id = 'toast'; document.body.appendChild(t); } t.textContent = m; t.classList.add('on'); clearTimeout(t._h); t._h = setTimeout(function () { t.classList.remove('on'); }, 1800); }
function buyShare() {
  var path = '/market/#/buy' + (BK === 'all' ? '' : '?k=' + BK), title = '서학개미 미국 주식 순매수 | 투꼰', url = location.origin + path;
  var more = function () { if (navigator.share) { navigator.share({ title: title, text: title, url: url }).catch(function () {}); return; } var no = function () { toast('링크를 복사하지 못했어요'); }; if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { toast('링크를 복사했어요'); }, no); else no(); };
  var rows = BUY.rows.filter(function (x) { return BK === 'all' || x.k === BK; });
  FX.kko().then(function (S) {
    S.open({ label: '카카오톡으로 보낼 이미지', toast: toast, more: more, title: title, desc: '국내 투자자가 한 주 동안 많이 산 순위를 확인해 보세요. 투자 권유가 아닌 정보 제공 목적입니다.', btn: '전체 순위 보기', path: path,
      make: function () { return FX.card().then(function (K) { return K.item({ art: [['/market/i/h4_candle.webp', 760, 212, 264], ['/market/i/h4_coin_usd.webp', 712, 356, 150], ['/market/i/h4_coin_won.webp', 952, 200, 96]], kick: '미국 주식 순매수', title: '서학개미 순위', sub: BUY.week, rh: 108, listT: { all: '주식·ETF', s: '주식', e: 'ETF' }[BK] + ' TOP3', date: '결제일 기준',
        rows: rows.slice(0, 3).map(function (x, i) { return { r: i + 1, nm: (x.k === 'e' && x.t ? x.t : x.n) + (x.tag ? ' (' + x.tag + ')' : ''), v: usd(x.a) }; }), cap: '투자 권유가 아닌 정보 제공 목적입니다.' }); }); } });
  }, more);
}
function buy() {
  render('<div class="phead"><div class="phr2"><h2>서학개미 미국 주식 순매수</h2><button class="fav" id="bsh" aria-label="공유하기">' + SHI + '<span>공유</span></button></div><p>국내 투자자가 한 주 동안 많이 산 미국 주식과 ETF 순위예요.</p></div>' +
    '<div class="seg cseg">' + [['all', '전체'], ['s', '주식'], ['e', 'ETF']].map(function (o) { return '<button data-b="' + o[0] + '" aria-pressed="' + (o[0] === BK) + '">' + o[1] + '</button>'; }).join('') + '</div>' +
    '<div class="card blist"><p class="bwk num">' + BUY.week + ' · 결제일 기준 · 순위 변화는 전주 대비</p>' + BUY.rows.filter(function (x) { return BK === 'all' || x.k === BK; }).map(brow).join('') + '</div>' +
    '<p class="bsrc">환율: 한국은행 주간 평균(' + BUY.src + ')</p>' + footer(), 'buy', 'buy');
  document.getElementById('bsh').onclick = buyShare;
  V.querySelectorAll('[data-b]').forEach(function (b) { b.onclick = function () { BK = b.dataset.b; buy(); }; });
}
function route() {
  var h = CUR || '#/', p = h.split('?')[0], q = qs(h);
  document.title = p === '#/cal' ? CALT[2] + ' | 투꼰' : '시장 한눈에 보기, 증시·금리·환율·주요 일정 | 투꼰';
  if (p === '#/g') group(q.id); else if (p === '#/i') detail(q.id); else if (p === '#/cal') cal(); else if (p === '#/buy' && BUY) { if (/^[se]$/.test(q.k)) BK = q.k; buy(); } else home();
}
document.addEventListener('click', function (e) {
  /* ☰ 전체 메뉴의 시장 링크: 새 탭으로 열기는 브라우저에 맡기고, 그냥 누르면 화면만 바꾼다 */
  var a = e.target.closest('a[href^="/market/"]');
  if (a && D && !a.target && fromUrl(a) !== '#/') { if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; e.preventDefault(); go(fromUrl(a)); return; }
  var t = e.target.closest('[data-go],.tab button'); if (!t) return;
  if (t.dataset.go) { go(t.dataset.go); return; }
  var tb = t.dataset.t; nav(tb === 'home' ? '#/' : tb === 'cal' || tb === 'buy' ? '#/' + tb : '#/g?id=' + tb, 0);
});
function toHome() { CUR = '#/'; history.replaceState({ d: 0 }, '', '/market/'); route(); }
BACK.onclick = function () { if (depth() > 0) history.back(); else toHome(); };
document.getElementById('ttl').onclick = function () { if (CUR !== '#/') nav('#/', 0); else scrollTo(0, 0); };
window.addEventListener('popstate', function () { norm(); var h = fromUrl(); if (h !== CUR) { CUR = h; BACKNAV = true; route(); BACKNAV = false; } });
window.addEventListener('hashchange', function () { norm(); var h = fromUrl(); if (h !== CUR) { CUR = h; history.replaceState({ d: depth() }, '', location.href); route(); } });
fetch('buy.json', { cache: 'no-cache' }).then(function (r) { return r.json(); }).catch(function () { return null; }).then(function (b) { BUY = b; return fetch('data.json', { cache: 'no-cache' }); }).then(function (r) { return r.json(); }).then(function (d) {
  d.ind = d.ind.filter(function (x) { return x.live && !OFF_G[x.g]; });
  /* 관심 지수가 VIX 하나뿐이면 주가지수에 합침 (운영자 요청 2026-12-23). 지표가 늘면 저절로 다시 나뉨 */
  var wl = d.ind.filter(function (x) { return x.g === 'wld'; }); if (wl.length === 1) wl[0].g = 'mkt';
  d.groups = d.groups.filter(function (g) { return !OFF_G[g.id] && d.ind.some(function (x) { return x.g === g.id; }); });
  /* 금리는 모두 소수점 2자리 (국채 3자리 자료도 화면에서는 2자리, 2026-12-22) */
  d.ind.forEach(function (x) { if (x.u === '%' && x.d > 2) { x.d = 2; ['v', 'p'].forEach(function (k) { if (typeof x[k] === 'number') x[k] = +x[k].toFixed(2); }); } });
  D = d; CUR = fromUrl(); if (!history.state) history.replaceState({ d: 0 }, '', location.href); route(); });
})();
