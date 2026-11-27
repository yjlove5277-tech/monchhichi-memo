"""
블로그용 이미지 생성 — 몬치치 올인원 메모지 v1.1.0 (4모드 · 캘린더)
 · blog_thumb_monchhichi_memo.png   (1000 x 1000)  썸네일
 · blog_guide_monchhichi_memo.png    (1200 x 900)  다운로드·실행 안내

실행: python3 tools/render_blog_images.py
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = ROOT

FONT_CANDIDATES = [
    "/workspace/assets/fonts/NotoSansKR-VF.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
]
FONT = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)

INK = (58, 36, 36, 255)
RED = (200, 35, 51, 255)
RED_SOFT = (214, 52, 71, 255)
MUTED = (146, 114, 122, 255)
PINK_LINE = (246, 211, 220, 255)
PINK_SOFT = (206, 128, 144, 255)
WHITE = (255, 255, 255, 255)


def font(size, weight="Regular"):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:  # noqa: BLE001
        pass
    return f


def hexc(h, a=255):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def gradient_bg(W, H, top="FFF9FB", bottom="F9D3DE"):
    base = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(base)
    c1 = hexc(top)[:3]
    c2 = hexc(bottom)[:3]
    for y in range(H):
        t = (y / H) ** 1.05
        d.line([(0, y), (W, y)], fill=tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-260, -320, W * 0.7, H * 0.42], fill=(255, 255, 255, 210))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    base = Image.alpha_composite(base.convert("RGBA"), glow)

    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    step = 96
    for row, y in enumerate(range(-step, H + step * 2, step)):
        off = 0 if row % 2 == 0 else step // 2
        for x in range(-step + off, W + step, step):
            r = 6 if row % 2 == 0 else 4
            dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 205))
    return Image.alpha_composite(base, dots)


def center_text(d, y, text, f, fill, W, shadow=None):
    tw = d.textlength(text, font=f)
    d.text(((W - tw) / 2, y), text, font=f, fill=fill)
    return y


def pill(d, cx, y, text, f, fg=WHITE, bg=RED, pad=(26, 12), outline=None, width=2):
    tw = d.textlength(text, font=f)
    asc, desc = f.getmetrics()
    h = asc + desc + pad[1] * 2
    w = tw + pad[0] * 2
    x0 = cx - w / 2
    d.rounded_rectangle([x0, y, x0 + w, y + h], radius=h / 2,
                        fill=bg, outline=outline, width=width)
    d.text((x0 + pad[0], y + pad[1]), text, font=f, fill=fg)
    return h


def paste_char(base, size, pos):
    ch = Image.open(os.path.join(ROOT, "assets", "monchhichi_kitty.png")).convert("RGBA")
    ch = ch.resize(size, Image.LANCZOS)
    base.alpha_composite(ch, pos)


# ---------------------------------------------------------------------------
# 1. 블로그 썸네일 (1000x1000)
# ---------------------------------------------------------------------------
def thumb():
    W = H = 1000
    img = gradient_bg(W, H)
    d = ImageDraw.Draw(img)

    card = (62, 62, W - 62, H - 62)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([card[0] + 6, card[1] + 16, card[2] + 6, card[3] + 16],
                                         radius=46, fill=(176, 104, 122, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    img.alpha_composite(sh)
    d.rounded_rectangle(card, radius=46, fill=WHITE, outline=hexc("F6D3DC"), width=3)

    pill(d, W / 2, 104, "WINDOWS 위젯 무료 공유", font(30, "Bold"), pad=(30, 14))

    f_title = font(78, "ExtraBold")
    center_text(d, 210, "몬치치 올인원 메모지", f_title, INK, W)

    f_sub = font(34, "Medium")
    center_text(d, 320, "메모 · 할 일 · 캘린더 · 디데이를 한 창에", f_sub, hexc("8E6F76"), W)

    # 캐릭터 원
    cx, cy, r = W / 2, 566, 196
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hexc("FCE9EE"), outline=hexc("F3C6D2"), width=3)
    ch_h = int(r * 1.62)
    ch_w = int(709 / 964 * ch_h)
    paste_char(img, (ch_w, ch_h), (int(cx - ch_w / 2), int(cy + r * 0.94 - ch_h)))

    # 기능 칩
    chips = ["설치 없이 .exe 실행", "4가지 모드 한 창에", "캘린더 메모 NEW"]
    f_chip = font(24, "Bold")
    widths = [d.textlength(t, font=f_chip) + 2 * 22 for t in chips]
    gap = 18
    total = sum(widths) + gap * (len(chips) - 1)
    x = (W - total) / 2
    for t, w in zip(chips, widths):
        d.rounded_rectangle([x, 806, x + w, 806 + 52], radius=26,
                            fill=hexc("FFF3F6"), outline=hexc("EFBFCB"), width=2)
        d.text((x + 22, 806 + 13), t, font=f_chip, fill=hexc("C0506B"))
        x += w + gap

    center_text(d, 884, "MON CHERRY  ·  FREE DOWNLOAD  ·  v1.1.0", font(24, "Medium"),
                hexc("B99AA2"), W)

    img.convert("RGB").save(os.path.join(OUT, "blog_thumb_monchhichi_memo.png"))
    print("saved blog_thumb_monchhichi_memo.png")


# ---------------------------------------------------------------------------
# 2. 다운로드·실행 안내 (1200x900)
# ---------------------------------------------------------------------------
def guide():
    W, H = 1200, 900
    img = gradient_bg(W, H)
    d = ImageDraw.Draw(img)

    d.text((74, 44), "다운로드 및 실행 방법 안내", font=font(52, "ExtraBold"), fill=INK)
    d.text((76, 112), "파이썬 설치 없이 .exe 파일 하나만 받으면 바로 쓸 수 있어요",
           font=font(21, "Regular"), fill=hexc("8E6F76"))

    # 캐릭터 (오른쪽 위)
    paste_char(img, (118, 160), (W - 210, 34))

    cards = [
        ("01 파일 다운로드", [
            "공유된 GitHub 릴리즈 링크 또는 첨부된 .exe 파일을",
            "윈도우 PC · 노트북에 저장해 주세요",
        ]),
        ("02 보안 경고 창이 뜰 때 (중요)", [
            "개인 제작 파일이라 'Windows의 PC 보호' 창이 뜰 수 있어요",
            "왼쪽 아래 [추가 정보] 클릭 → [실행] 버튼을 누르면 바로 열려요",
        ]),
        ("03 이렇게 써요 — 네 가지 모드", [
            "· 메모 · 할 일 · 캘린더 · 디데이, 상단 탭으로 전환",
            "· 캘린더는 날짜를 눌러 메모, 저장된 날엔 작은 하트 표시",
            "· 상단 바 드래그로 이동 / 우하단 모서리로 크기 조절",
            "· 슬라이더 투명도(60~100%) · 핀 버튼으로 항상 위 고정",
        ]),
        ("04 자동 저장 & 완전 종료", [
            "· 작성한 메모는 PC에 자동 저장돼서 꺼도 그대로 남아요",
            "· × 버튼은 트레이로 숨김, 완전 종료는 트레이 아이콘 우클릭 → 종료",
        ]),
    ]

    y = 172
    pad_x, pad_y = 26, 16
    title_f = font(22, "Bold")
    body_f = font(18, "Regular")
    line_h = 27
    for title, lines in cards:
        body_h = len(lines) * line_h
        card_h = pad_y + 38 + 12 + body_h + pad_y - 4
        d.rounded_rectangle([74, y, W - 74, y + card_h], radius=24,
                            fill=(255, 255, 255, 240), outline=PINK_LINE, width=2)
        # 번호 라벨
        tw = d.textlength(title, font=title_f)
        d.rounded_rectangle([74 + pad_x, y + pad_y, 74 + pad_x + tw + 40, y + pad_y + 38],
                            radius=19, fill=hexc("FDE7EC"))
        d.text((74 + pad_x + 20, y + pad_y + 6), title, font=title_f, fill=RED)
        ty = y + pad_y + 50
        for line in lines:
            d.text((74 + pad_x, ty), line, font=body_f, fill=hexc("5F4A4F"))
            ty += line_h
        y += card_h + 24

    d.text((76, H - 38), "MON CHERRY  ·  몬치치 올인원 메모지 v1.1.0  ·  무료 공유",
           font=font(17, "Medium"), fill=hexc("B99AA2"))

    img.convert("RGB").save(os.path.join(OUT, "blog_guide_monchhichi_memo.png"))
    print("saved blog_guide_monchhichi_memo.png", "bottom y =", y)


thumb()
guide()
print("done")
