"""
몬치치 메모지 패턴(하트·리본·사과) 생성 — 레퍼런스 사진의 손그림 느낌을 참고해 직접 그림.
출력: assets/pattern/*.png (투명 PNG, 포인트 레드 라인아트) + assets/pattern_tile.png
"""
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "pattern")
RED = (200, 35, 51, 255)      # #C82333
RED_SOFT = (214, 52, 71, 255)  # #D63447
SS = 4  # supersample


def bez(p0, p1, p2, p3, n=60):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def stroke(d, pts, w, color, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    d.line(seq, fill=color, width=int(w), joint="curve")
    r = w / 2.0
    for p in (seq[0], seq[-1]) if not closed else []:
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)
    if closed:
        # 시작점 이음새 보정
        p = pts[0]
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)


def heart_unit():
    """정규화된 하트 외곽 좌표 (x -1..1, y -1..1) — 위가 두 봉우리, 아래가 뾰족"""
    raw = []
    for i in range(361):
        t = math.pi * i / 180.0
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        raw.append((x, y))
    xs = [p[0] for p in raw]
    ys = [p[1] for p in raw]
    w = max(xs) - min(xs)
    h = max(ys) - min(ys)
    cx = (max(xs) + min(xs)) / 2
    cy = (max(ys) + min(ys)) / 2
    k = max(w, h) / 2.0
    return [((p[0] - cx) / k, (p[1] - cy) / k) for p in raw]


HEART_UNIT = heart_unit()


def heart_path(cx, cy, s, rot=0.0):
    """하트 외곽 — s = 반지름(정규화 좌표 기준, 실제 크기는 2s)"""
    pts = []
    for ux, uy in HEART_UNIT:
        x, y = ux * s, uy * s
        if rot:
            xr = x * math.cos(rot) - y * math.sin(rot)
            yr = x * math.sin(rot) + y * math.cos(rot)
            x, y = xr, yr
        pts.append((cx + x, cy + y))
    return pts


def draw_heart(size=512, filled=False, rot=0.0, color=RED):
    S = size * SS
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = heart_path(S / 2, S * 0.50, S * 0.42, rot)
    if filled:
        d.polygon(pts, fill=color)
    else:
        stroke(d, pts, S * 0.030, color, closed=True)
    return im.resize((size, size), Image.LANCZOS)


def draw_bow(size=512, color=RED):
    """리본(나비 리본) — 레퍼런스처럼 채워진 실루엣: 두 고리 + 매듭 + 두 꼬리"""
    S = size * SS
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy, k = S * 0.5, S * 0.44, 0.95
    S2 = S * k

    for sgn in (-1, 1):
        A = (cx + sgn * 0.030 * S2, cy - 0.085 * S2)
        B = (cx + sgn * 0.030 * S2, cy + 0.085 * S2)
        loop = [A]
        loop += bez(A, (cx + sgn * 0.20 * S2, cy - 0.33 * S2),
                    (cx + sgn * 0.47 * S2, cy - 0.28 * S2),
                    (cx + sgn * 0.45 * S2, cy - 0.01 * S2))
        loop += bez((cx + sgn * 0.45 * S2, cy - 0.01 * S2),
                    (cx + sgn * 0.44 * S2, cy + 0.24 * S2),
                    (cx + sgn * 0.18 * S2, cy + 0.30 * S2), B)
        d.polygon(loop, fill=color)
        # 꼬리 (끝이 V자로 갈라진 리본 끝)
        baseL = (cx + sgn * 0.008 * S2, cy + 0.03 * S2)
        baseR = (cx + sgn * 0.080 * S2, cy + 0.045 * S2)
        tipIn = (cx + sgn * 0.088 * S2, cy + 0.395 * S2)
        notch = (cx + sgn * 0.112 * S2, cy + 0.325 * S2)
        tipOut = (cx + sgn * 0.152 * S2, cy + 0.385 * S2)
        d.polygon([baseL, tipIn, notch, tipOut, baseR], fill=color)

    # 가운데 매듭
    d.rounded_rectangle([cx - 0.070 * S2, cy - 0.130 * S2,
                         cx + 0.070 * S2, cy + 0.130 * S2],
                        radius=0.060 * S2, fill=color)
    return im.resize((size, size), Image.LANCZOS)


def draw_apple(size=512, color=RED):
    """사과 라인아트 — 둥근 몸통 + 꼭지 + 잎"""
    S = size * SS
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = S * 0.032
    cx, cy, k = S * 0.5, S * 0.60, 0.92
    body = bez((cx, cy - 0.22 * S * k), (cx - 0.30 * S * k, cy - 0.28 * S * k),
               (cx - 0.36 * S * k, cy + 0.06 * S * k), (cx - 0.23 * S * k, cy + 0.26 * S * k))
    body += bez((cx - 0.23 * S * k, cy + 0.26 * S * k), (cx - 0.11 * S * k, cy + 0.40 * S * k),
                (cx + 0.11 * S * k, cy + 0.40 * S * k), (cx + 0.23 * S * k, cy + 0.26 * S * k))
    body += bez((cx + 0.23 * S * k, cy + 0.26 * S * k), (cx + 0.36 * S * k, cy + 0.06 * S * k),
                (cx + 0.30 * S * k, cy - 0.28 * S * k), (cx, cy - 0.22 * S * k))
    stroke(d, body, w, color)
    stem = bez((cx, cy - 0.22 * S * k), (cx + 0.005 * S, cy - 0.32 * S),
               (cx + 0.02 * S, cy - 0.39 * S), (cx + 0.07 * S, cy - 0.41 * S))
    stroke(d, stem, w * 0.9, color)
    leaf = bez((cx + 0.05 * S, cy - 0.405 * S), (cx + 0.14 * S, cy - 0.49 * S),
               (cx + 0.26 * S, cy - 0.46 * S), (cx + 0.26 * S, cy - 0.395 * S))
    leaf += bez((cx + 0.26 * S, cy - 0.395 * S), (cx + 0.18 * S, cy - 0.33 * S),
                (cx + 0.08 * S, cy - 0.35 * S), (cx + 0.05 * S, cy - 0.405 * S))
    stroke(d, leaf, w * 0.85, color)
    return im.resize((size, size), Image.LANCZOS)


def draw_sparkle(size=512, color=RED_SOFT):
    S = size * SS
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = S / 2
    r1, r2 = S * 0.42, S * 0.10
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i
        r = r1 if i % 2 == 0 else r2
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=color)
    return im.resize((size, size), Image.LANCZOS)


def make_tile(size=240):
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    def put(img, xy, alpha):
        a = img.copy()
        a.putalpha(a.split()[-1].point(lambda v: int(v * alpha)))
        tile.alpha_composite(a, xy)

    put(draw_heart(58), (10, 14), 0.95)
    put(draw_bow(84), (128, 2), 0.95)
    put(draw_apple(52), (176, 108), 0.95)
    put(draw_heart(34, filled=True), (44, 104), 0.95)
    put(draw_sparkle(24), (104, 74), 0.9)
    put(draw_bow(50), (16, 158), 0.75)
    put(draw_heart(32, filled=True), (120, 168), 0.55)
    put(draw_heart(40), (176, 190), 0.55)
    put(draw_sparkle(16), (86, 148), 0.7)
    return tile


def main():
    os.makedirs(OUT, exist_ok=True)
    draw_heart(256, filled=False).save(os.path.join(OUT, "heart.png"))
    draw_heart(160, filled=True).save(os.path.join(OUT, "heart_solid.png"))
    draw_heart(96, filled=True).save(os.path.join(OUT, "heart_small.png"))
    draw_bow(320).save(os.path.join(OUT, "bow.png"))
    draw_apple(256).save(os.path.join(OUT, "apple.png"))
    draw_sparkle(96).save(os.path.join(OUT, "sparkle.png"))
    tile = make_tile(240)
    tile.save(os.path.join(OUT, "tile.png"))
    # 타일 확인용 (연핑크 배경 위)
    bg = Image.new("RGBA", (720, 480), (252, 232, 236, 255))
    for y in range(0, 480, tile.height):
        for x in range(0, 720, tile.width):
            bg.alpha_composite(tile, (x, y))
    bg.convert("RGB").save(os.path.join(HERE, "_debug", "tile_check.png"))
    # 낱개 확인용
    sheet = Image.new("RGBA", (900, 320), (252, 232, 236, 255))
    x = 10
    for nm, img in [("heart", draw_heart(120)), ("bow", draw_bow(120)), ("apple", draw_apple(120)),
                    ("sparkle", draw_sparkle(120)), ("heart_f", draw_heart(120, filled=True))]:
        sheet.alpha_composite(img, (x, 100))
        x += 170
    sheet.convert("RGB").save(os.path.join(HERE, "_debug", "shapes_check.png"))
    print("patterns done")


if __name__ == "__main__":
    main()
