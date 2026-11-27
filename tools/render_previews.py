"""
미리보기 이미지 렌더러 — 실제 PySide6 위젯을 offscreen 으로 그려 2배 해상도로 캡처한 뒤
바탕화면/노트북 목업 위에 합성한다. (HTML 목업이 아니라 앱 그 자체 렌더링)

실행: QT_QPA_PLATFORM=offscreen python3 tools/render_previews.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", os.path.join(ROOT, ".preview_appdata"))
os.makedirs(os.environ["APPDATA"], exist_ok=True)

import json  # noqa: E402
from datetime import date  # noqa: E402

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPainter, QPixmap  # noqa: E402

import main as app_main  # noqa: E402

FONT_CANDIDATES = [
    "/workspace/assets/fonts/NotoSansKR-VF.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
]
FONT = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
OUT = ROOT

INK = (58, 36, 36, 255)
RED = (200, 35, 51, 255)
MUTED = (146, 114, 122, 255)
PINK_SOFT = (206, 128, 144, 255)


def font(size, weight="Regular"):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:  # noqa: BLE001
        pass
    return f


# --------------------------------------------------------------------------
# 샘플 데이터
# --------------------------------------------------------------------------
MEMO_TEXT = """11월 27일 목요일

· 겨울 다이어리 스티커 정리 마무리
· 내일 알림장 초안 다듬어 보내기
· 스타벅스 키티 텀블러 재고 확인
· 저녁 7시 다이어리 표지 시안 정리

오늘도 포근하게, 하나씩 :)"""

TODOS = [
    ("겨울 다이어리 스티커 정리", True),
    ("알림장 초안 다듬어 보내기", True),
    ("스타벅스 키티 텀블러 재고 확인", True),
    ("다이어리 표지 시안 3쪽 추가", False),
    ("12월 일정 캘린더에 옮기기", False),
]

DDAYS = [
    ("겨울 환경구성 마감", "2026-12-05", ""),
    ("12월 다이어리 표지 마감", "2026-11-30", "17:00"),
    ("크리스마스", "2026-12-25", "09:00"),
]

CAL_NOTES = {
    "2026-11-03": "겨울 다이어리 표지 1차 시안",
    "2026-11-07": "주말 · 스티커 낱장 정리",
    "2026-11-12": "12월 일정표 초안",
    "2026-11-18": "텀블러 재고 확인",
    "2026-11-24": "다이어리 표지 색감 점검",
    "2026-11-27": "겨울 다이어리 스티커 마무리\n저녁 7시 표지 시안 정리",
    "2026-11-30": "12월 다이어리 표지 마감",
}
CAL_PICK = "2026-11-27"


def todos_state(todos):
    return [{"id": f"t{i}", "text": t, "done": d} for i, (t, d) in enumerate(todos)]


def ddays_state(ddays):
    return [
        {"id": f"d{i}", "label": l, "date": dt, "alarm": a, "notified": ""}
        for i, (l, dt, a) in enumerate(ddays)
    ]


def seed_state(theme="pink", tab="memo", text=MEMO_TEXT, todos=None, ddays=None,
               opacity=100, cal_notes=None, cal_date=None):
    return {
        "id": "preview-" + theme + tab,
        "title": "yooyoomemo",
        "geometry": None,
        "opacity": opacity,
        "always_on_top": True,
        "rolled": False,
        "theme": theme,
        "tab": tab,
        "memo": {"text": text, "font_size": 12},
        "todos": todos_state(todos or []),
        "ddays": ddays_state(ddays or []),
        "calendar_notes": dict(cal_notes or {}),
        "cal_month": "2026-11",
        "cal_date": cal_date or CAL_PICK,
    }


TMPDATA = os.path.join(os.environ["APPDATA"], "MonchhichiMemo")
os.makedirs(TMPDATA, exist_ok=True)
with open(os.path.join(TMPDATA, "data.json"), "w", encoding="utf-8") as f:
    json.dump({"version": 1, "notes": [seed_state()]}, f, ensure_ascii=False)

app = app_main.App(["render"])
ctrl = app.notes[0]


def prep(w, theme=None, tab=None, text=None, todos=None, ddays=None, cal_notes=None,
         cal_date=None, size=(404, 566), opacity=100):
    if theme:
        w.state["theme"] = theme
        w._apply_theme(save=False)
    if text is not None:
        w.memo.setPlainText(text)
        w.state["memo"]["text"] = text
    if todos is not None:
        w.state["todos"] = todos_state(todos)
        w._rebuild_todos()
    if ddays is not None:
        w.state["ddays"] = ddays_state(ddays)
        w._rebuild_ddays()
    if cal_notes is not None:
        w.state["calendar_notes"] = dict(cal_notes)
        w.calendar._notes = w.state["calendar_notes"]
        w.calendar.refresh_month()
    if cal_date:
        w.calendar.select_date(date.fromisoformat(cal_date), notify=False)
    w.resize(*size)
    if tab:
        idx = {"memo": 0, "todo": 1, "cal": 2, "dday": 3}[tab]
        w.tab_buttons[idx].setChecked(True)
        w.stack.setCurrentIndex(idx)
    w.setWindowOpacity(opacity / 100.0)
    w.show()
    app.qapp.processEvents()
    app.qapp.processEvents()
    return w


def grab(w, opacity=None, dpr=2):
    app.qapp.processEvents()
    pm = QPixmap(w.size() * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    w.render(pm)
    cache = os.path.join(ROOT, ".preview_cache")
    path = os.path.join(cache, f"_grab_{w.state['theme']}_{w.state['tab']}.png")
    os.makedirs(cache, exist_ok=True)
    pm.save(path)
    img = Image.open(path).convert("RGBA")
    img = img.resize((w.width(), w.height()), Image.LANCZOS)
    if opacity is not None:
        a = img.split()[3].point(lambda v: int(v * opacity))
        img.putalpha(a)
    return img


# --------------------------------------------------------------------------
# 월페이퍼 · 그림자 유틸
# --------------------------------------------------------------------------
def wallpaper(W=1600, H=1000, top="FFFCFE", bottom="F7D2DD", pattern_alpha=0.062, tile_scale=0.58):
    base = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(base)
    c1 = tuple(int(top[i:i + 2], 16) for i in (0, 2, 4))
    c2 = tuple(int(bottom[i:i + 2], 16) for i in (0, 2, 4))
    for y in range(H):
        t = (y / H) ** 1.15
        d.line([(0, y), (W, y)], fill=tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-320, -380, 760, 420], fill=(255, 255, 255, 205))
    gd.ellipse([W - 640, H - 560, W + 340, H + 400], fill=(255, 240, 244, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    base = Image.alpha_composite(base.convert("RGBA"), glow)

    tile = Image.open(os.path.join(ROOT, "assets", "pattern", "tile.png")).convert("RGBA")
    tile = tile.resize((int(tile.width * tile_scale), int(tile.height * tile_scale)), Image.LANCZOS)
    tile.putalpha(tile.split()[3].point(lambda v: int(v * pattern_alpha)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for y in range(-tile.height, H + tile.height, tile.height):
        for x in range(-tile.width, W + tile.width, tile.width):
            layer.alpha_composite(tile, (x, y))
    return Image.alpha_composite(base, layer)


def soft_shadow(size, radius=26, blur=26, alpha=95, offset=(0, 14)):
    w, h = size
    pad = blur * 3
    sh = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.rounded_rectangle([pad, pad, pad + w, pad + h], radius=radius, fill=(146, 74, 92, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    return sh, (offset[0] - pad, offset[1] - pad)


def paste_shadowed(base, img, pos, radius=26, blur=24, alpha=90, offset=(0, 16), scale=1.0):
    if scale != 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    sh, off = soft_shadow(img.size, radius=radius * scale, blur=blur, alpha=alpha, offset=offset)
    base.alpha_composite(sh, (pos[0] + off[0], pos[1] + off[1]))
    base.alpha_composite(img, pos)
    return base


def pill(img, xy, text, f=None, fg=(255, 255, 255, 255), bg=(200, 35, 51, 240), pad=(18, 9)):
    d = ImageDraw.Draw(img)
    f = f or font(18, "Bold")
    box = d.textbbox((0, 0), text, font=f)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = xy
    d.rounded_rectangle([x, y, x + w + pad[0] * 2, y + h + pad[1] * 2],
                        radius=(h + pad[1] * 2) // 2 + 2, fill=bg)
    d.text((x + pad[0] - box[0], y + pad[1] - box[1]), text, font=f, fill=fg)
    return img


# --------------------------------------------------------------------------
# 1. 메모 모드
# --------------------------------------------------------------------------
def scene_memo():
    W, H = 1200, 850
    bg = wallpaper(W, H).convert("RGBA")
    d = ImageDraw.Draw(bg)
    d.text((72, 52), "MONCHHICHI   ALL-IN-ONE   MEMO", font=font(13, "Bold"), fill=PINK_SOFT)
    d.text((72, 74), "몬치치 올인원 메모지", font=font(36, "Bold"), fill=INK)
    d.text((74, 128), "베비치치 · 윈도우 데스크톱 위젯  ·  메모 / 할 일 / 캘린더 / 디데이", font=font(17), fill=MUTED)

    memo = prep(ctrl, theme="pink", tab="memo", text=MEMO_TEXT, size=(404, 566))
    img = grab(memo)
    paste_shadowed(bg, img, (92, 158), radius=30, blur=30, alpha=105, offset=(0, 20), scale=1.08)

    # 오른쪽 기능 카드
    card_w, card_h = 470, 585
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=26, fill=(255, 255, 255, 226))
    cd.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=26, outline=(246, 218, 226, 255), width=2)
    x0, y = 34, 40
    cd.text((x0, y), "한 화면에 다 담았어요", font=font(22, "Bold"), fill=INK)
    y += 52
    items = [
        ("메모", "글자 크기 조절 · 테마 3종 · 복사 / 붙여넣기"),
        ("할 일", "체크하면 취소선 · 완료 진행률 표시"),
        ("캘린더", "월간 달력 · 날짜 클릭 메모 · 하트 표시"),
        ("디데이", "D-Day 자동 계산 · 시간 알림 팝업"),
        ("위젯", "드래그 이동 · 크기 조절 · 접기 · 투명도"),
        ("자동 저장", "data.json · 750ms 디바운스 + 즉시 저장"),
        ("트레이", "더블클릭 복원 · 새 메모 · 종료"),
    ]
    for name, desc in items:
        cd.ellipse([x0, y + 7, x0 + 9, y + 16], fill=RED)
        cd.text((x0 + 22, y), name, font=font(17, "Bold"), fill=INK)
        cd.text((x0 + 22, y + 25), desc, font=font(13), fill=MUTED)
        y += 60
    y += 4
    cd.text((x0, y), "PALETTE", font=font(11, "Bold"), fill=(206, 158, 170, 255))
    y += 22
    chips = [("FCE8EC", "베이비핑크"), ("FFFFFF", "스노우화이트"), ("C82333", "포인트 레드")]
    cx = x0
    for hexcol, nm in chips:
        col = tuple(int(hexcol[i:i + 2], 16) for i in (0, 2, 4))
        cd.rounded_rectangle([cx, y, cx + 24, y + 24], radius=8, fill=col + (255,),
                             outline=(234, 202, 211, 255))
        cd.text((cx + 32, y + 4), nm, font=font(12), fill=MUTED)
        cx += 148
    bg.alpha_composite(card, (630, 158))

    pill(bg, (92, 786), "① 기본 메모 모드 · 베이비핑크 테마 · 4탭", f=font(17, "Bold"))
    bg.convert("RGB").save(os.path.join(OUT, "preview_memo_mode.png"))
    print("saved preview_memo_mode.png")


# --------------------------------------------------------------------------
# 2. 체크리스트 + 테마/투명도 비교
# --------------------------------------------------------------------------
def scene_checklist():
    W, H = 1200, 850
    bg = wallpaper(W, H, bottom="F7D3DD").convert("RGBA")
    d = ImageDraw.Draw(bg)
    d.text((72, 50), "CHECKLIST   ·   CALENDAR   ·   THEME", font=font(13, "Bold"), fill=PINK_SOFT)
    d.text((72, 72), "할 일은 체크해서, 일정은 달력에 날짜별로", font=font(30, "Bold"), fill=INK)

    w1 = prep(ctrl, theme="pink", tab="todo", todos=TODOS, size=(404, 566))
    img1 = grab(w1)
    paste_shadowed(bg, img1, (92, 158), radius=30, blur=28, alpha=100, offset=(0, 18), scale=1.05)

    st = seed_state(theme="white", tab="cal", todos=TODOS, opacity=85, cal_notes=CAL_NOTES)
    w2 = app_main.NoteWidget(st, app.store, app)
    w2.resize(404, 566)
    w2.setWindowOpacity(0.85)
    w2.show()
    app.qapp.processEvents()
    img2 = grab(w2, opacity=0.82)
    paste_shadowed(bg, img2, (656, 158), radius=30, blur=28, alpha=78, offset=(0, 18), scale=1.05)

    for x, title, sub in (
        (92, "베이비핑크 · 할 일 모드", "5개 중 3개 완료 · 취소선 표시"),
        (656, "스노우화이트 · 캘린더 모드", "날짜 클릭 → 메모 저장 · 하트 표시"),
    ):
        cw = 424
        d.rounded_rectangle([x, 782, x + cw, 834], radius=26, fill=(255, 255, 255, 236),
                            outline=(246, 218, 226, 255))
        d.text((x + 22, 790), title, font=font(16, "Bold"), fill=INK)
        d.text((x + 22, 812), sub, font=font(12), fill=MUTED)

    bg.convert("RGB").save(os.path.join(OUT, "preview_checklist_mode.png"))
    print("saved preview_checklist_mode.png")


# --------------------------------------------------------------------------
# 3. 노트북 바탕화면 위에 떠 있는 느낌
# --------------------------------------------------------------------------
def scene_desktop():
    W, H = 1200, 850
    canvas = Image.new("RGBA", (W, H), (246, 243, 244, 255))
    d = ImageDraw.Draw(canvas)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(250 - 10 * t), int(245 - 10 * t), int(246 - 8 * t), 255))

    # 노트북
    top = 26
    d.rounded_rectangle([24, top, W - 24, H - 18], radius=30, fill=(40, 32, 34, 255))
    d.rounded_rectangle([24, top, W - 24, top + 14], radius=30, fill=(48, 39, 41, 255))
    screen_box = (48, top + 26, W - 48, H - 92)
    scr_w, scr_h = screen_box[2] - screen_box[0], screen_box[3] - screen_box[1]

    screen = wallpaper(scr_w, scr_h, top="FFFAFC", bottom="F7D3DD",
                       pattern_alpha=0.055, tile_scale=0.40).convert("RGBA")
    ic = ImageDraw.Draw(screen)

    # 바탕화면 아이콘
    icon_defs = [("내 PC", "pc"), ("휴지통", "bin"), ("내 문서", "folder")]
    iy = 34
    for nm, kind in icon_defs:
        ic.rounded_rectangle([26, iy, 80, iy + 52], radius=12, fill=(255, 255, 255, 205),
                             outline=(255, 255, 255, 235))
        gx, gy = 53, iy + 24
        ink = (196, 138, 152, 255)
        if kind == "pc":
            ic.rounded_rectangle([gx - 15, gy - 12, gx + 15, gy + 7], radius=3,
                                 outline=ink, width=2, fill=(255, 250, 251, 255))
            ic.line([(gx - 5, gy + 11), (gx + 5, gy + 11)], fill=ink, width=2)
            ic.line([(gx, gy + 7), (gx, gy + 11)], fill=ink, width=2)
        elif kind == "bin":
            ic.rounded_rectangle([gx - 8, gy - 8, gx + 8, gy + 13], radius=3,
                                 outline=ink, width=2, fill=(255, 250, 251, 255))
            ic.line([(gx - 12, gy - 10), (gx + 12, gy - 10)], fill=ink, width=2)
            ic.line([(gx - 4, gy - 1), (gx - 4, gy + 9)], fill=ink, width=2)
            ic.line([(gx + 4, gy - 1), (gx + 4, gy + 9)], fill=ink, width=2)
        else:
            ic.rounded_rectangle([gx - 13, gy - 9, gx + 13, gy + 11], radius=3,
                                 outline=ink, width=2, fill=(255, 246, 248, 255))
            ic.line([(gx - 13, gy - 9), (gx - 6, gy - 9), (gx - 3, gy - 5), (gx + 13, gy - 5)],
                    fill=ink, width=2)
        f = font(11)
        tw = ic.textbbox((0, 0), nm, font=f)[2]
        ic.text((53 - tw // 2, iy + 55), nm, font=f, fill=(96, 58, 68, 255),
                stroke_width=2, stroke_fill=(255, 255, 255, 230))
        iy += 90

    # 작업 표시줄
    task_h = 42
    ic.rounded_rectangle([0, scr_h - task_h, scr_w, scr_h], radius=0, fill=(255, 248, 250, 232))
    cy = scr_h - task_h // 2
    cx = scr_w // 2 - 96
    for i in range(4):
        col = RED if i == 0 else (255, 255, 255, 255)
        ic.rounded_rectangle([cx - 8 + i * 42, cy - 8, cx + 8 + i * 42, cy + 8], radius=4, fill=col)
    ic.rounded_rectangle([scr_w - 150, cy - 3, scr_w - 66, cy + 3], radius=3, fill=(230, 206, 214, 255))

    # 메모 위젯
    memo = prep(ctrl, theme="pink", tab="memo", text=MEMO_TEXT, size=(404, 566))
    shot = grab(memo).resize((int(404 * 0.84), int(566 * 0.84)), Image.LANCZOS)
    sh, off = soft_shadow(shot.size, radius=26, blur=28, alpha=125, offset=(0, 14))
    px, py = scr_w - shot.width - 120, 92
    screen.alpha_composite(sh, (px + off[0], py + off[1]))
    screen.alpha_composite(shot, (px, py))

    canvas.alpha_composite(screen, (screen_box[0], screen_box[1]))

    # 접힌(롤업) 위젯
    st = seed_state(theme="cherry", tab="memo", text="", opacity=100)
    w3 = app_main.NoteWidget(st, app.store, app)
    w3.show()
    app.qapp.processEvents()
    w3._set_rolled(True, save=False)
    app.qapp.processEvents()
    shot2 = grab(w3)
    shot2 = shot2.resize((int(shot2.width * 0.8), int(shot2.height * 0.8)), Image.LANCZOS)
    sh2, off2 = soft_shadow(shot2.size, radius=20, blur=18, alpha=95, offset=(0, 8))
    bx, by = 116, 40
    canvas.alpha_composite(sh2, (screen_box[0] + bx + off2[0], screen_box[1] + by + off2[1]))
    canvas.alpha_composite(shot2, (screen_box[0] + bx, screen_box[1] + by))
    fsmall = font(11, "Bold")
    canvas_draw = ImageDraw.Draw(canvas)
    canvas_draw.text((screen_box[0] + bx + 6, screen_box[1] + by + shot2.height + 6),
                     "접기(롤업) 상태 — 헤더만 남겨요", font=fsmall,
                     fill=(255, 255, 255, 245), stroke_width=3, stroke_fill=(198, 140, 152, 210))

    # 노트북 하단 캡션
    cap = "몬치치 올인원 메모지  ·  노트북 바탕화면에 띄운 모습"
    f = font(14, "Bold")
    tw = d.textbbox((0, 0), cap, font=f)[2]
    d.text(((W - tw) // 2, H - 52), cap, font=f, fill=(206, 186, 192, 255))

    canvas.convert("RGB").save(os.path.join(OUT, "preview_desktop_feel.png"))
    print("saved preview_desktop_feel.png")


scene_memo()
scene_checklist()
scene_desktop()
print("all previews done")
