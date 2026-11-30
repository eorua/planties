"""시연 백업 영상 만들기 (대회 규정: 2분 이내, 핵심 기능이 작동하는 화면 녹화).

실행: python src/record_demo.py  → demo/backup_demo.mp4 (Playwright Chromium, Pillow, ffmpeg 필요)

만드는 방식: 시연 화면(demo/index.html)을 장면마다 2배 가까운 해상도로 캡처하고, 그 위에
장면 표시(왼쪽 위), 강조 테두리(볼 곳 외에는 살짝 어둡게), 마우스 커서와 클릭 표시를 그린 뒤,
아래 자막 띠와 함께 1920×1080(16:9), 25fps 영상으로 이어 붙인다. 장면이 바뀔 때는 0.3초 겹쳐 넘긴다.
순서는 본선 대본의 시연과 같다: 실시간 예보 → 2025-11-02(맞힌 날) → 2025-09-20(놓친 날) → 2025년 10월.
자막의 숫자는 outputs/ 결과·화면과 같아야 한다. 숫자가 바뀌면 자막도 고친다.
실시간 장면은 data/live 와 outputs/live_days.csv 가 있는 컴퓨터에서 만든 화면 기준이다.
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = next((d for d in [Path.home() / ".fonts" / "pretendard", Path("C:/Windows/Fonts")] if (d / "Pretendard-Bold.otf").exists()), None)
def font(w, size): return ImageFont.truetype(str(FONT_DIR / f"Pretendard-{w}.otf"), size)

W, H, FPS = 1920, 1080, 25
PAGE_H, BAND = 960, 120                    # 위 56(장면 표시) + 화면 1808×904 + 자막 띠 120
TOP, PW, PH = 56, 1808, 904
STEPS = ["① 실시간 예보", "② 맞힌 날", "③ 놓친 날", "④ 한 달 보기"]
VW, VH, DSF = 1280, 640, 1.5               # 브라우저 1280×640 을 1.5배로 캡처 → 1920×960
INK, PAPER, SIG = (21, 22, 26), (246, 244, 239), (228, 87, 46)
GO = "([d,y,m])=>{sel=d;cur=new Date(y,m-1,1);reveal=false;cal();show()}"
CPS = 6.3                                  # 자막 읽는 속도(초당 글자, 공백 제외)

def cap_secs(t, extra=0.6): return max(3.0, len(t.replace(" ", "")) / CPS) + extra


class Film:
    def __init__(self, path):
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                   "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                   "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
        self.last, self.n = None, 0

    def put(self, im):
        self.p.stdin.write(im.convert("RGB").tobytes()); self.last = im; self.n += 1

    def hold(self, im, secs, fade_in=True):
        k = 0
        if fade_in and self.last is not None:
            for k in range(1, 8):              # 0.3초 겹쳐 넘기기
                self.put(Image.blend(self.last, im, k / 8))
        for _ in range(max(1, int(secs * FPS) - k)):
            self.put(im)

    def close(self):
        self.p.stdin.close(); self.p.wait(); return self.n / FPS


def band(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, PAGE_H, W, H], fill=INK)
    if text:
        f = font("SemiBold", 36)
        lines, cur = [], ""
        for w in text.split(" "):                  # 한 줄 최대 약 1700px
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) > 1700: lines.append(cur); cur = w
            else: cur = t
        lines.append(cur)
        y = PAGE_H + (BAND - 46 * len(lines)) / 2 - 2
        for ln in lines:
            d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=(255, 255, 255)); y += 46
    return im


def compose(page, text, ch):
    """위: 장면 단계 표시, 가운데: 화면(1808×904), 아래: 자막 띠."""
    im = Image.new("RGB", (W, H), PAPER); im.paste(page.resize((PW, PH)), ((W - PW) // 2, TOP))
    d = ImageDraw.Draw(im); x = (W - PW) // 2
    for st in STEPS:
        on = ch and ch.startswith(st[0])
        f = font("Bold" if on else "Medium", 24); w = d.textlength(st, font=f)
        if on: d.rounded_rectangle([x - 14, 10, x + w + 14, 46], radius=18, fill=INK)
        d.text((x, 14), st, font=f, fill=(255, 255, 255) if on else (150, 150, 150)); x += w + 44
    return band(im, text)


def spotlight(page, rects, a=1.0):
    """볼 곳(rects) 밖을 살짝 어둡게 하고 주황 테두리."""
    if not rects: return page
    dim = Image.new("RGBA", page.size, (21, 22, 26, int(95 * a)))
    m = Image.new("L", page.size, 255); md = ImageDraw.Draw(m)
    for x0, y0, x1, y1 in rects: md.rounded_rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], radius=14, fill=0)
    out = page.convert("RGBA"); out.paste(dim, (0, 0), Image.composite(dim, Image.new("RGBA", page.size), m).split()[3])
    d = ImageDraw.Draw(out)
    for x0, y0, x1, y1 in rects:
        d.rounded_rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], radius=14, outline=SIG + (int(255 * a),), width=5)
    return out.convert("RGB")


def cursor(page, xy, ripple=None):
    out = page.convert("RGBA"); d = ImageDraw.Draw(out)
    x, y = xy
    if ripple is not None:
        r = 14 + 40 * ripple
        d.ellipse([x - r, y - r, x + r, y + r], outline=SIG + (int(255 * (1 - ripple)),), width=5)
    pts = [(0, 0), (0, 34), (9, 26), (15, 40), (21, 37), (15, 24), (27, 24)]
    d.polygon([(x + a * 1.2, y + b * 1.2) for a, b in pts], fill=(255, 255, 255), outline=INK, width=3)
    return out.convert("RGB")


def card(lines):
    im = Image.new("RGB", (W, H), PAPER); d = ImageDraw.Draw(im)
    tot = sum(s + g for _, s, _, g in lines); y = (H - tot) / 2
    for t, s, w, g in lines:
        f = font(w, s); color = SIG if w == "Bold" and s < 60 else INK
        d.text(((W - d.textlength(t, font=f)) / 2, y), t, font=f, fill=color); y += s + g
    return im


def main():
    out = ROOT / "demo" / "backup_demo.mp4"
    film = Film(out)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": VW, "height": VH}, device_scale_factor=DSF)
        pg.goto((ROOT / "demo" / "index.html").as_uri()); pg.wait_for_timeout(600)

        def shot():
            pg.wait_for_timeout(250); pg.screenshot(path=str(ROOT / "demo" / "_f.png"))
            return Image.open(ROOT / "demo" / "_f.png").convert("RGB").resize((W, PAGE_H))

        def rect(sel, frac=None):
            r = pg.evaluate(f"(()=>{{const e=document.querySelector('{sel}');const b=e.getBoundingClientRect();return [b.left,b.top,b.right,b.bottom]}})()")
            r = [v * DSF for v in r]
            if frac: r[0] = r[0] + (r[2] - r[0]) * frac
            return r

        def center(sel):
            x0, y0, x1, y1 = rect(sel); return ((x0 + x1) / 2, (y0 + y1) / 2)

        def view(sel=None, block="start", dy=0):
            if sel: pg.evaluate(f"document.querySelector('{sel}').scrollIntoView({{block:'{block}'}})")
            else: pg.evaluate("window.scrollTo(0,0)")
            if dy: pg.evaluate(f"window.scrollBy(0,{dy})")
            pg.wait_for_timeout(150)

        def go(d): pg.evaluate(GO, [d, int(d[:4]), int(d[5:7])]); pg.wait_for_timeout(300)

        def scene(ch, text, rects=(), secs=None):
            base = shot(); secs = secs or cap_secs(text)
            if rects:
                film.hold(compose(base, text, ch), 0.4)
                for k in range(1, 9): film.put(compose(spotlight(base, rects, k / 8), text, ch))
                film.hold(compose(spotlight(base, rects), text, ch), secs - 0.75, fade_in=False)
            else:
                film.hold(compose(base, text, ch), secs)

        def click(ch, text, sel, then, secs=1.6):
            """커서가 sel 위에서 클릭 → then() 실행."""
            base = shot(); xy = center(sel)
            def fr(r): return compose(cursor(base, xy, r), text, ch)
            film.hold(fr(None), secs * 0.5)
            for k in range(12): film.put(fr(k / 11))
            film.hold(fr(None), max(0.2, secs * 0.5 - 0.48), fade_in=False)
            then()

        # ── 0. 표지
        film.hold(card([("출력제어 예보 AI", 96, "Black", 28), ("재생에너지가 멈출 날을, 전날 알려 드립니다", 44, "Medium", 60),
                        ("시연 백업 영상 · 플랜티즈 (AI26-014)", 34, "Bold", 0)]), 3.0, fade_in=False)

        # ── 1. 실시간 예보
        C1 = "① 실시간 예보"
        view("#go25", "start", -20)
        click(C1, "‘내일 예보 (실시간)’을 누릅니다", "#golive", lambda: pg.click("#golive"))
        view()
        scene(C1, "11월 19일부터 매일 17시 20분, 노트북이 기상청 17시 예보와 전력수요를 받아 다음 날을 자동으로 예보합니다", secs=7.5)
        scene(C1, "12월 1일(화) 예보: 출력제어 확률 약 10%, 위험도 ‘낮음’", [rect(".hero")])
        view(".chartbox", "start", -10)
        scene(C1, "지난 2주 한낮 전력수요와 실제 출력제어. 최근 실적은 게시판에 아직 안 올라와 ‘미확인’입니다", [rect("#ch")])
        view("#up", "center")
        scene(C1, "위험을 낮춘 원인 1위는 ‘겨울(12월)’. 올린 원인과 낮춘 원인을 날마다 함께 보여 줍니다", [rect("#downbox")])
        view(".mnav", "start", -20)
        click(C1, "지난 예보도 볼 수 있습니다", "#prev", lambda: pg.click("#prev"), secs=1.2)
        click(C1, "지난 예보도 볼 수 있습니다", 'button[data-d="2026-11-22"]', lambda: pg.click('button[data-d="2026-11-22"]'), secs=1.2)
        view()
        scene(C1, "11월 22일(일)은 약 40%, ‘높음’으로 예보했습니다. 실제 결과는 게시판에 1일~11주 뒤 올라와, 올라오는 대로 대조합니다", [rect(".hero")])

        # ── 2. 맞힌 날: 2025-11-02
        C2 = "② 맞힌 날"
        view("#go25", "start", -20)
        click(C2, "과거 날짜로 확인해 봅니다", "#go25", lambda: (pg.click("#go25"), go("2025-11-02")))
        view()
        scene(C2, "2025년 11월 2일(일)을 그 전날 17시에 예보하면 — 확률 70% 이상, ‘매우 높음’", [rect(".hero")])
        view(".chartbox", "start", -10)
        scene(C2, "지난 2주 실제 기록: 출력제어(빨간 점·블록) 5일 중 4일이 쉬는 날(회색 띠)이었습니다", [rect("#ch", frac=None)])
        view("#up", "center")
        scene(C2, "확률을 올린 원인: 쉬는 날(일요일), 최근 출력제어, 낮은 전력수요", [rect("#up")])
        view("#reveal", "center")
        click(C2, "‘실제 결과 보기’를 누르면", "#reveal", lambda: pg.click("#reveal"))
        view(".chartbox", "start", -10)
        scene(C2, "실제로 10~17시 출력제어가 있었습니다. 전력거래소 전망 공지가 없던 날입니다", [rect("#ch", frac=0.80)])

        # ── 3. 놓친 날: 2025-09-20
        C3 = "③ 놓친 날"
        go("2025-09-20"); view()
        scene(C3, "틀린 날도 그대로 보여 줍니다. 2025년 9월 20일(토)은 약 10%, ‘주의’로 봤는데", [rect(".hero")])
        view("#reveal", "center")
        click(C3, "‘실제 결과 보기’", "#reveal", lambda: pg.click("#reveal"), secs=1.2)
        view(".chartbox", "start", -10)
        scene(C3, "실제로는 10~17시 출력제어. 게시판 사유는 전력망 제약 — 공개되지 않는 송전망 사정은 모델이 알 수 없습니다", [rect("#ch", frac=0.80)])

        # ── 4. 한 달: 2025년 10월
        C4 = "④ 한 달 보기"
        go("2025-10-25"); view(".mnav", "start", -20)
        click(C4, "‘달력에 실제 출력제어 표시’를 켜면", "#showact", lambda: pg.check("#showact"))
        scene(C4, "2025년 10월 출력제어 14일 중 13일이 ‘매우 높음’으로 예보한 날이었습니다", [rect("#cal")])
        b.close()
    (ROOT / "demo" / "_f.png").unlink(missing_ok=True)

    # ── 5. 끝
    film.hold(card([("2026년 1~10월 출력제어 82일 중", 44, "Medium", 16), ("69일을 전날 알렸습니다", 92, "Black", 40),
                    ("가정: 출력제어를 지시받는 쪽은 전날까지의 출력제어 여부와 전력거래소의 전날 전망을 안다", 28, "Regular", 50),
                    ("재생에너지가 멈출 날을 하루 전에 — 팀 플랜티즈", 36, "Bold", 0)]), 5.0)
    secs = film.close()
    print(f"demo/backup_demo.mp4  {secs:.1f}초")
    assert secs <= 120, "대회 규정: 2분 이내"


if __name__ == "__main__":
    main()
