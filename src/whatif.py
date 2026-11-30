"""시연용 '조건 바꿔 보기': 같은 날, 같은 모델에 조건 하나둘을 바꾼 입력을 넣어 다시 계산한다.

대상: 2025-11-02(일) — 시연의 '맞힌 날'. 그달 예측에 쓴 바로 그 모델(2025-10-31까지 자료로 학습한 본 모델)과
그달 확률 보정(직전 12개월), 위험도 기준을 그대로 쓴다. 바꾸지 않은 조합의 확률이 outputs/demo_days.csv 와 같은지 먼저 확인한다.

바꾸는 조건 (스위치 3개, 조합 8가지)
- 평일이었다면: 요일 = 수요일, 쉬는 날·앞뒤 쉬는 날·연휴 길이 = 0
- 흐리고 비 예보였다면: 하늘상태 4(흐림), 맑음 비율 0, 강수확률 평균 60·최대 70 (5개 지역 평균, 남서부 포함)
- 최근 전력수요가 높았다면: 어제 한낮·지난주 한낮·지난주 최저 수요 +10GW

결과: outputs/whatif.json (시연 화면이 읽는다). 실행: python src/whatif.py (약 1분)
"""
import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

import explain as X
import train as T

ROOT = Path(__file__).resolve().parents[1]
DAY = "2025-11-02"
TOGGLES = [
    ("weekday", "평일이었다면", "평일", {"dow": 2, "is_holiday": 0, "is_workers_day": 0, "is_offday": 0, "offday_run_len": 0, "prev_offday": 0, "next_offday": 0}),
    ("rain", "흐리고 비 예보였다면", "흐리고 비 예보", {"fc_sky_mean": 4.0, "fc_clear_share": 0.0, "fc_sw_sky_mean": 4.0, "fc_pop_mean": 60.0, "fc_pop_max": 70.0, "fc_sw_pop_mean": 60.0}),
    ("demand", "최근 전력수요가 10GW 높았다면", "최근 수요 +10GW", {"dem_mid_lag7": "+10", "dem_mid_lag1": "+10", "dem_min_lag7": "+10"}),
]


def main():
    df, feats = T.load()
    params = json.loads((T.OUT / "metrics.json").read_text(encoding="utf-8"))["chosen_params"]["hgb"]
    p, _ = X.backtest_with_attr(df, feats, params)            # 매달 재학습 예측 (보정·기준 계산용)
    m0 = DAY[:8] + "01"
    idx, w = next(X.windows(df, p, m0, (pd.Timestamp(m0) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")))
    calib = X.fit_calibration(df.y[w].values, p[w].values)
    demo = pd.read_csv(T.OUT / "demo_days.csv").set_index("date").loc[DAY]
    vh, hi, wa = demo.thr_vhigh, demo.thr_high, demo.thr_watch

    trn = df[df.date < m0]
    use = [c for c in feats if trn[c].notna().any()]
    model = T.make("hgb", **params).fit(trn[use], trn.y)
    base = df[df.date == DAY][use].iloc[[0]]

    combos = {}
    for bits in product([0, 1], repeat=len(TOGGLES)):
        x = base.copy()
        for on, (_, _, _, ch) in zip(bits, TOGGLES):
            if on:
                for c, v in ch.items():
                    if c in x:
                        x[c] = x[c] + float(v[1:]) if isinstance(v, str) else v
        s = float(model.predict_proba(x)[:, 1][0])
        prob = float(calib.predict([s])[0])
        combos["".join(map(str, bits))] = {"p": round(s, 4), "prob": round(prob, 3), "level": X.level4(s, vh, hi, wa)}
    b = combos["0" * len(TOGGLES)]
    assert abs(b["p"] - demo.p) < 1e-3 and abs(b["prob"] - demo.prob) < 2e-3, f"시연 표와 다르다: {b} vs p={demo.p}, prob={demo.prob}"
    out = {"made": "src/whatif.py", "date": DAY, "model": f"본 모델, {trn.date.max()}까지 자료로 학습(그달 예측 모델과 같음)",
           "toggles": [{"id": i, "label": l, "short": sh, "change": {k: v for k, v in ch.items()}} for i, l, sh, ch in TOGGLES], "combos": combos}
    (T.OUT / "whatif.json").write_text(json.dumps({DAY: out}, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in combos.items():
        print(k, v)


if __name__ == "__main__":
    main()
