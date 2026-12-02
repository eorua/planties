"""발표 현장 계산 대기 프로그램 (집에 켜 둔 노트북에서 실행).

시연 화면의 "예보 지금 계산하기" 버튼 → ntfy.sh 채널로 "run YYYY-MM-DD" 신호 →
이 프로그램이 그날 17시에 받아 둔 원본(data/live/)으로 다음 날 예보를 처음 계산해 outputs/live_days.csv 에 기록 →
결과 한 줄을 같은 채널로 돌려줌(시연 화면이 바로 받아 표시) → 시연 화면을 다시 만들어 GitHub에 올림(공개 주소에도 반영).

실행: python src/live_trigger.py      (멈추기: Ctrl+C)
채널 이름은 demo/template.html 의 TOPIC 과 같아야 한다.
"""
import csv
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPIC = "planties-live-x7q2m9"
URL = f"https://ntfy.sh/{TOPIC}"
PY = sys.executable


def say(msg):
    try:
        req = urllib.request.Request(URL, data=msg.encode("utf-8"), method="POST",
                                     headers={"Content-Type": "text/plain; charset=utf-8"})
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:
        print("  알림 보내기 실패:", e)


def row_for(target):
    path = ROOT / "outputs" / "live_days.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["date"] == target:
                return r
    return None


def run(day):
    from datetime import date, timedelta
    target = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    t0 = time.time()
    print(f"[{time.strftime('%H:%M:%S')}] 계산 시작: {day} 17시 원본 → {target} 예보")
    say(f"status:노트북이 신호를 받았습니다. {target[5:]} 예보 계산 중")
    if row_for(target) is None:
        p = subprocess.run([PY, "src/forecast_tomorrow.py", "--replay", day, "--save"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                           env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        print(p.stdout[-1500:], p.stderr[-800:])
    r = row_for(target)
    if r is None:
        say("status:계산에 실패했습니다. 예비 화면으로 진행해 주세요")
        return
    msg = "result:" + json.dumps(r, ensure_ascii=False, separators=(",", ":"))
    if len(msg.encode("utf-8")) > 3900:
        r["known"] = r["known"][:80]
        msg = "result:" + json.dumps(r, ensure_ascii=False, separators=(",", ":"))
    say(msg)
    print(f"  결과 보냄 ({time.time() - t0:.1f}초)")
    # 공개 주소에도 반영 (실패해도 화면은 이미 결과를 받았다)
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}
    subprocess.run([PY, "src/build_demo.py"], cwd=ROOT, env=env)
    for cmd in (["git", "add", "demo/index.html"],
                ["git", "-c", "user.name=planties-laptop", "-c", "user.email=noreply@planties.local",
                 "commit", "-q", "-m", f"live: {target} forecast computed on request"],
                ["git", "pull", "-q", "--rebase"], ["git", "push", "-q"]):
        subprocess.run(cmd, cwd=ROOT)
    say("status:공개 주소에도 올렸습니다")
    print(f"  끝 ({time.time() - t0:.1f}초)")


def main():
    print(f"대기 중: {URL}  (시연 화면의 '예보 지금 계산하기' 버튼을 기다립니다. 멈추기: Ctrl+C)")
    while True:
        try:
            with urllib.request.urlopen(URL + "/json", timeout=90) as resp:
                for line in resp:
                    ev = json.loads(line.decode("utf-8"))
                    if ev.get("event") == "message" and ev.get("message", "").startswith("run "):
                        run(ev["message"][4:].strip())
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] 연결 다시 시도: {e}")
            time.sleep(3)


if __name__ == "__main__":
    main()
