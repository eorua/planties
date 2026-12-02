"""11/1 ~ 11/19 예보를 사후 재현한다 → outputs/backfill_nov.csv.

실시간 자동 예보(11/20~)를 시작하기 전 기간이라 그날그날 낸 예보는 없다.
2026-12-03에 기상자료개방포털에서 받은 단기예보 과거 자료(k26_nov.zip, 전날 17시 발표분)로
실시간 예보와 똑같은 계산을 해서 채운다. 화면에는 "사후 재현"으로 표시한다.

- 기상: data/clean/kma_forecast_2026.csv.gz (build_forecast.py, 2026-11-19 발표분까지)
- 전력수요: data/raw/epsis/*.csv + data/live/epsis_*.csv (전날까지의 값만 쓴다)
- 최근 출력제어: 특징 표(~10/31) + 게시판 실적 글 중 예보일 전날까지
- 정답: 게시판 실적 글이 올라온 마지막 날까지만 매긴다 (글이 있으면 1, 없으면 0). 그 뒤는 비워 둔다.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import forecast_tomorrow as F  # noqa: E402

LIVE = ROOT / "data" / "live"
posts = set()
for f in sorted(LIVE.glob("kpx_board_*.json")):
    posts |= {tuple(x) for x in json.loads(f.read_text(encoding="utf-8"))}
cur = F.fetch_board()
if cur:
    posts |= {tuple(x) for x in cur}
done = sorted(d for k, d in posts if k == "실적")
last_done = done[-1] if done else "0000"
print("게시판 실적 글 마지막 날:", last_done)

table = pd.read_csv(ROOT / "data" / "features" / "daily_features.csv", usecols=["date", "y"])
ep_live = [pd.read_csv(p) for p in sorted(LIVE.glob("epsis_*.csv"))]
rows = []
for target in pd.date_range("2026-11-01", "2026-11-19").strftime("%Y-%m-%d"):
    items_main, items_d2, load = F.offline_sources(target)
    if ep_live:
        load = pd.concat([load] + [e[["datetime_kst", "supply_capacity_mw", "load_mw"]] for e in ep_live]).drop_duplicates("datetime_kst")
        load = load[load.datetime_kst <= target + " 00:00"]
    pos = set(table.date[table.y == 1]) | {d for k, d in posts if k == "실적"}
    pos = {d for d in pos if d < target}
    nt = int(any(k == "전망" and d == target for k, d in posts))
    row = F.build_row(target, items_main, items_d2, load, items_main is None, pos, nt)
    issue = (pd.Timestamp(target) - pd.Timedelta(days=1)).strftime("%m-%d")
    res = F.predict(row, f"사후 재현 (기상청 {issue} 17시 발표분, 2026-12-03 계산)")
    if target <= last_done:
        res["y"] = int(target in done)
        res["label"] = "게시판"
    res["known"] = "특징 표(~10/31) + 게시판 실적 글 (사후 재현)"
    rows.append(res)
    print(target, res["level"], round(res["prob"], 3), "y=", res["y"])
out = ROOT / "outputs" / "backfill_nov.csv"
pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8-sig")
print("→", out.relative_to(ROOT))
