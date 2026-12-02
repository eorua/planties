"""시연 화면 만들기 → demo/index.html (파일 하나, 인터넷 연결 없이 열림).

시연은 본 모델(outputs/, 최근 출력제어 여부와 전날 공지를 안다고 가정)을 쓴다 (docs/MODEL_RESULTS.md 15장).
공개 자료만 쓴 결과(outputs/public/)는 성적 칸에 하한으로 한 줄 적는다. 날짜는 두 시험 기간만 보여 준다.
- 2025-07 ~ 2025-12: 2025년 하반기 시험 (본 모델, src/explain.py → demo_days.csv)
- 2026-01 ~ 2026-10: 2026년 독립 시험 (태양광·원전 입력 없는 N+C 모델, src/explain_2026.py → demo_days_2026.csv)
2025년 상반기는 검증 기간(모델을 고르는 데 쓴 기간)이고, 경보 선을 정할 직전 출력제어 사례가 적어 선이 불안정하므로 뺀다.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
PUB = OUT / "public"
d25 = pd.read_csv(OUT / "demo_days.csv")
d25 = d25[d25.date >= "2025-07-01"].assign(period="2025", label="공식")
d26 = pd.read_csv(OUT / "demo_days_2026.csv").drop(columns="label_source").assign(period="2026")
parts = [d25, d26]
# 실시간 예보 기록: live_record.csv = 저장소에 올린 기록(팀 노트북에서 매일 낸 예보를 옮겨 둔 것),
# live_days.csv = 이 컴퓨터에서 src/forecast_tomorrow.py 가 쌓는 기록(깃에 안 올림). 같은 날짜는 이 컴퓨터 것을 쓴다
# backfill_nov.csv = 11/1~11/19 사후 재현 (src/backfill_nov.py, 실시간 수집 시작 전 기간). 성적 숫자에는 넣지 않는다
bf = OUT / "backfill_nov.csv"
if bf.exists():   # 지난날처럼 결과 공개·채점 가능 (2026 기간 화면), 실적 글 이후는 "잠정"으로 미확인 표시
    b = pd.read_csv(bf, dtype=str).fillna("")
    b.loc[b.y == "", "label"] = "잠정(실적 미확인)"
    b["y"] = pd.to_numeric(b.y, errors="coerce")   # 문자열 "0"이 화면에서 참으로 읽히지 않게
    b["kpx_notice"] = b.kpx_notice.astype(int)
    parts.append(b.assign(period="2026"))
live = [pd.read_csv(OUT / f, dtype=str) for f in ("live_record.csv", "live_days.csv") if (OUT / f).exists()]
if live:
    parts.append(pd.concat(live).drop_duplicates("date", keep="last").assign(period="live"))
d = pd.concat(parts).fillna("")
for c in ("p", "thr_high", "thr_watch"):
    d[c] = d[c].astype(float)
for c in ("prob", "thr_vhigh"):
    d[c] = d[c].astype(float)
rows = d.to_dict(orient="records")


def kpis(x, s4):
    """성적 칸 숫자: 결과 파일에서 계산한다 (손으로 적지 않는다)."""
    al = x.level.isin(["높음", "매우 높음"])
    pct = lambda v: f"{v['curtailed'] / max(v['days'], 1):.0%}"
    return {"HIT": f"{int((al & (x.y == 1)).sum())} / {int(x.y.sum())}일", "FA": str(int((al & (x.y == 0)).sum())),
            "VH": pct(s4["매우 높음"]), "VH_N": f"{s4['매우 높음']['days']}일 중 {s4['매우 높음']['curtailed']}일",
            "LO": pct(s4["낮음"]), "LO_N": f"{s4['낮음']['days']}일 중 {s4['낮음']['curtailed']}일",
            "STAIR": " / ".join(f"{k} {pct(v)}" for k, v in s4.items())}


s25 = json.loads((OUT / "explain_summary.json").read_text(encoding="utf-8"))["risk_levels4"]["test"]
s26 = json.loads((OUT / "explain_2026_summary.json").read_text(encoding="utf-8"))["risk_levels4"]["합계 (1/1~10/31)"]
K = {f"K25_{k}": v for k, v in kpis(d25, s25).items()} | {f"K26_{k}": v for k, v in kpis(d26, s26).items()}
al26 = d26.level.isin(["높음", "매우 높음"]) & (d26.y == 1)
sp = (d26.date >= "2026-03-01") & (d26.date <= "2026-05-31")
K["K26_SPRING"] = f"{int((al26 & sp).sum())} / {int((sp & (d26.y == 1)).sum())}일"
nn = (d26.kpx_notice == 0) & (d26.y == 1)
K["K26_NONOTICE"] = f"{int((al26 & nn).sum())} / {int(nn.sum())}일"
tpl = (ROOT / "demo" / "template.html").read_text(encoding="utf-8")
for tag, f, a, folder in (("K25PUB", "demo_days.csv", "2025-07-01", PUB), ("K26PUB", "demo_days_2026.csv", "2026-01-01", PUB),
                          ("K25POST", "demo_days.csv", "2025-07-01", OUT / "posted"),
                          ("K26POST", "demo_days_2026.csv", "2026-01-01", OUT / "posted")):   # 하한(공개 자료만), 민감도(게시된 전망만)
    x = pd.read_csv(folder / f)
    x = x[x.date >= a]
    al = x.level.isin(["높음", "매우 높음"])
    K[f"{tag}_HIT"] = f"{int((al & (x.y == 1)).sum())} / {int(x.y.sum())}일"
    K[f"{tag}_FA"] = str(int((al & (x.y == 0)).sum()))
pre = json.loads((OUT / "prereg_2026" / "test_2026.json").read_text(encoding="utf-8"))["results"]["합계 (1/1~10/31)"]["N+C"]
K["K26_PREREG"] = f"{pre['hits']} / {pre['n_pos']}일, 헛경보 {pre['false_alarms']}번"
# 그림용 자료: 위험도 4단계별 실제 비율, 시간별 전력수요 (EPSIS 실시간 수급의 시간 평균, GW)
K["K25_LVJSON"] = json.dumps(s25, ensure_ascii=False)
K["K26_LVJSON"] = json.dumps(s26, ensure_ascii=False)
ep = pd.read_csv(ROOT / "data" / "clean" / "epsis_hourly.csv")
ep = ep[ep.date >= "2025-05-25"]
# 실시간 예보 때 받은 EPSIS 5분 값(data/live/epsis_*.csv, 깃에 안 올림)도 같은 규칙으로 시간 평균해 붙인다 → 실시간 화면의 지난 2주 그래프
lv = sorted((ROOT / "data" / "live").glob("epsis_*.csv"))
if lv:
    e5 = pd.concat([pd.read_csv(f) for f in lv]).drop_duplicates("datetime_kst")
    t = pd.to_datetime(e5.datetime_kst) - pd.Timedelta(minutes=1)
    e5 = e5.assign(date=t.dt.strftime("%Y-%m-%d"), hour=t.dt.hour + 1)
    h = e5.groupby(["date", "hour"]).agg(load_mw=("load_mw", "mean"), n=("load_mw", "count")).reset_index()
    h.loc[h.n < 6, "load_mw"] = float("nan")
    ep = pd.concat([ep, h[~h.date.isin(ep.date)][["date", "hour", "load_mw"]]])
load = {k: [round(v / 1000, 1) for v in g.sort_values("hour").load_mw] for k, g in ep.groupby("date") if len(g) == 24 and g.load_mw.notna().all()}
# 지난 날들의 실제 출력제어 (그림용): 정답 y, 게시판에 적힌 시간대, 공휴일 이름, 잠정 여부
ft = pd.read_csv(ROOT / "data" / "features" / "daily_features.csv", usecols=["date", "y"])
bd = pd.read_csv(ROOT / "data" / "clean" / "kpx_board_daily.csv").set_index("date")
hol = pd.read_csv(ROOT / "data" / "manual" / "holidays_kr.csv").set_index("date")["name"].to_dict()
act = {}
for r in ft[ft.date >= "2025-06-01"].itertuples():
    h = ""
    if r.date in bd.index and pd.notna(bd.start_h.get(r.date)):
        h = f"{int(bd.start_h[r.date])}~{int(bd.end_h[r.date])}시"
    act[r.date] = [int(r.y), h, hol.get(r.date, ""), 0]   # 10월 31일까지 실적 반영 완료 (2026-11-25)
for k in sorted(K, key=len, reverse=True):   # 긴 이름부터 (K25_VH_N 이 K25_VH 보다 먼저)
    tpl = tpl.replace(f"__{k}__", K[k])
assert "__K2" not in tpl, "채워지지 않은 성적 칸이 있다"
# 10/31 뒤: 게시판 실적 글이 올라온 마지막 날까지는 글이 있으면 출력제어 있음, 없으면 없음 (2026년 시험2와 같은 기준)
bp = set()
for f in sorted((ROOT / "data" / "live").glob("kpx_board_*.json")):
    bp |= {d for k, d in json.loads(f.read_text(encoding="utf-8")) if k == "실적"}
if bp:
    for k in pd.date_range(pd.Timestamp(max(act)) + pd.Timedelta(days=1), max(bp)).strftime("%Y-%m-%d"):
        act[k] = [int(k in bp), "", hol.get(k, ""), 0]
tpl = tpl.replace("__ACT__", json.dumps(act, ensure_ascii=False, separators=(",", ":")))
tpl = tpl.replace("__LOAD__", json.dumps(load, separators=(",", ":")))
wf = OUT / "whatif.json"   # 조건 바꿔 보기 (src/whatif.py)
tpl = tpl.replace("__WHATIF__", wf.read_text(encoding="utf-8") if wf.exists() else "{}")
# 발표 현장 계산 대기: data/live 에 원본(17시 발표분)은 받았는데 그다음 날 예보가 아직 기록에 없으면 버튼을 띄운다
pend = {}
kf = sorted((ROOT / "data" / "live").glob("kma_*_1700.json"))
if kf:
    dd = kf[-1].stem[4:12]; dd = f"{dd[:4]}-{dd[4:6]}-{dd[6:]}"
    tg = (pd.Timestamp(dd) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    if tg not in {r["date"] for r in rows}:
        pend = {"day": dd, "target": tg}
        hf = OUT / "live_hold.csv"   # 17:20에 미리 계산해 숨겨 둔 값 (현장 계산이 실패하면 이 값을 띄운다)
        if hf.exists():
            h = pd.read_csv(hf, dtype=str).fillna("")
            h = h[h.date == tg]
            if len(h):
                pend["fallback"] = h.iloc[-1].to_dict()
tpl = tpl.replace("__PENDING__", json.dumps(pend))
html = tpl.replace("__DATA__", json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
head = '<!doctype html>\n<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
# Windows에서 가끔 파일이 잠겨 쓰기가 실패한다(OSError 22) → 임시 파일에 쓴 뒤 바꿔치기, 몇 번 다시 시도
import os, time
_dst = ROOT / "demo" / "index.html"
_tmp = ROOT / "demo" / "index.tmp.html"
_tmp.write_text(head + html.replace("<style>", "</head><body>\n<style>", 1) + "\n</body></html>\n", encoding="utf-8")
for _i in range(10):
    try:
        os.replace(_tmp, _dst); break
    except OSError:
        time.sleep(1.5)
else:
    raise SystemExit("demo/index.html 을 쓰지 못했습니다 (파일이 열려 있는지 확인)")
print("demo/index.html", len(rows), "일 (2025년", len(d25), "일, 2026년", len(d26), "일, 사후 재현+실시간", sum(len(x) for x in parts[2:]), "일)")
