"""시연 백업 영상 만들기 (대회 규정: 2분 이내, 핵심 기능이 작동하는 화면 녹화).

실행: python src/record_demo.py  → demo/backup_demo.mp4 (Playwright Chromium, ffmpeg 필요). 자막은 화면 위에 띄운다.
화면은 예보문 구성. 순서는 본선 대본의 시연과 같다(실시간 → 2025-11-02 → 2025-09-20 → 2025년 10월). 실시간 장면은 data/live 와 outputs/live_days.csv 가 있는 컴퓨터에서 만든 화면 기준. 자막의 숫자는 outputs/ 결과와 같아야 하므로, 숫자가 바뀌면 자막도 고친다.
"""
import subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
S = tempfile.mkdtemp()
CAP = """(t)=>{let c=document.getElementById('cap');if(!c){c=document.createElement('div');c.id='cap';
c.style.cssText='position:fixed;left:50%;bottom:16px;word-break:keep-all;transform:translateX(-50%);max-width:1120px;background:rgba(20,28,45,.92);color:#fff;font:600 21px/1.45 "Pretendard","Noto Sans CJK KR",sans-serif;padding:12px 22px;border-radius:12px;z-index:99;text-align:center;box-shadow:0 4px 18px rgba(0,0,0,.3)';document.body.appendChild(c)}c.textContent=t;c.style.display=t?'block':'none'}"""
GO = "([d,y,m])=>{sel=d;cur=new Date(y,m-1,1);reveal=false;cal();show()}"

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, record_video_dir=S + "/vid",
                        record_video_size={"width": 1280, "height": 800})
    pg = ctx.new_page(); pg.goto((ROOT / "demo" / "index.html").as_uri()); pg.wait_for_timeout(500)

    def cap(t, ms): pg.evaluate(CAP, t); pg.wait_for_timeout(ms)
    def to(sel_css, block="start"): pg.evaluate(f"document.querySelector('{sel_css}').scrollIntoView({{behavior:'smooth',block:'{block}'}})"); pg.wait_for_timeout(800)
    def top(): pg.evaluate("window.scrollTo({top:0,behavior:'smooth'})"); pg.wait_for_timeout(800)
    def go(d): pg.evaluate(GO, [d, int(d[:4]), int(d[5:7])]); pg.wait_for_timeout(300)

    def click_day(d): pg.click(f'button[data-d="{d}"]'); pg.wait_for_timeout(400)

    # 0. 제목
    pg.click("#golive"); pg.wait_for_timeout(600); top()
    cap("출력제어 예보 AI 시연 · 플랜티즈 — 전날 17시에 알 수 있는 정보로 내일을 예보합니다", 3500)
    # 1. 실시간 예보 (본선 시연 1번과 같은 순서)
    cap("실시간 예보: 11월 19일부터 매일 17시 20분, 노트북이 기상청 17시 예보와 전력수요를 받아 다음 날을 자동 예보합니다", 6500)
    cap("12월 1일(화) 예보: 약 10%, '낮음'. 그래프는 지난 2주 한낮 전력수요, 오른쪽 칸이 예보한 날입니다", 6000)
    to("#up", "center"); cap("위험을 낮춘 원인 1위는 '겨울(12월)'. 올린 원인과 낮춘 원인을 날마다 함께 보여 줍니다", 5500)
    to(".mnav"); pg.click("#prev"); pg.wait_for_timeout(300); click_day("2026-11-22"); top()
    cap("11월 22일(일)은 '높음'으로 예보했습니다. 실제 결과는 게시판에 1일~11주 뒤 올라와, 올라오는 대로 대조합니다", 6500)
    # 2. 맞힌 날: 2025-11-02
    go("2025-11-02"); top()
    cap("과거 날짜로 확인: 2025년 11월 2일(일)을 그 전날 17시에 예보하면 — 확률 70% 이상, '매우 높음'", 5500)
    cap("그래프 왼쪽은 지난 2주의 실제 기록: 출력제어(빨간 점·블록) 5일 중 4일이 쉬는 날(회색 띠)이었습니다", 6000)
    to("#up", "center"); cap("확률을 올린 원인: 쉬는 날(일요일), 최근 출력제어, 낮은 전력수요", 5000)
    pg.click("#reveal"); top()
    cap("'실제 결과 보기': 실제로 10~17시 출력제어가 있었습니다. 전력거래소 전망 공지가 없던 날입니다", 6000)
    # 3. 놓친 날: 2025-09-20
    go("2025-09-20"); top()
    cap("틀린 날도 그대로 보여 줍니다. 2025년 9월 20일(토)은 약 10%, '주의'로 봤는데", 5000)
    pg.click("#reveal"); top()
    cap("실제로는 출력제어가 있었습니다. 게시판 사유는 전력망 제약 — 공개되지 않는 송전망 사정은 모델이 알 수 없습니다", 6500)
    # 4. 한 달: 2025년 10월
    go("2025-10-25"); to(".mnav"); pg.check("#showact")
    cap("달력에 실제 출력제어(●)를 켜면: 2025년 10월 출력제어 14일 중 13일이 '매우 높음'으로 예보한 날이었습니다", 6500)
    pg.uncheck("#showact")
    # 5. 끝
    top(); cap("가정: 출력제어를 지시받는 쪽은 전날까지의 출력제어 여부와 전력거래소의 전날 전망을 안다", 5000)
    cap("재생에너지가 멈출 날을 하루 전에 — 팀 플랜티즈", 3000)
    v = pg.video.path(); ctx.close(); b.close()

subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", v, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ROOT / "demo" / "backup_demo.mp4")], check=True)
print("demo/backup_demo.mp4")
