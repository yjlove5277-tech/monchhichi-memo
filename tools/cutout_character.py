"""
몬치치(베비치치) 캐릭터 누끼 추출
입력: 레퍼런스 사진 (흰 헬로키티 후드를 쓴 몬치치 인형)
출력:
  assets/monchhichi_kitty.png        투명 PNG (전신, 3배 업스케일·샤픈)
  assets/monchhichi_icon.png         얼굴 아이콘 512px (헤더/트레이/앱 아이콘)
  assets/monchhichi_icon_256.png
  assets/app_icon.ico                Windows ICO (16~256)
"""
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")
SRC = os.path.join(
    ROOT, "..", "..", "attachments", "2026-11-27",
    "IMG_6039-0b3d7873eee949598c4a7da895047c88.jpg",
)
BG = np.array([244.0, 206.0, 205.0])  # 사진 배경(딸기우유 핑크) — despill 기준색


def silhouette(path):
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    rect = (28, 138, w - 42, h - 146)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, rect, bgd, fgd, 8, cv2.GC_INIT_WITH_RECT)
    m = np.where((mask == 2) | (mask == 0), 0, 1).astype(np.uint8)

    n, lbl, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n > 1:
        idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = (lbl == idx).astype(np.uint8)
    ff = m.copy()
    fmask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(ff, fmask, (0, 0), 1)
    m = np.clip(m + (ff == 0).astype(np.uint8), 0, 1).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    return rgb, m


def smooth_alpha(m, scale=3):
    """1x 바이너리 마스크 → 가우시안으로 경계를 둥글게 만든 뒤 3배로 확대한 알파.
    grabCut이 만든 1px 계단이 3배 출력에서 블록처럼 보이지 않도록 한다."""
    h, w = m.shape
    b = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.25)
    t = np.clip((b - 0.42) / 0.26, 0.0, 1.0)
    a = t * t * (3.0 - 2.0 * t)  # smoothstep
    a3 = cv2.resize(a, (w * scale, h * scale), interpolation=cv2.INTER_LANCZOS4)
    return np.clip(a3, 0, 1)


def main():
    rgb, m = silhouette(SRC)
    h, w = m.shape
    a3 = smooth_alpha(m)  # 3배 해상도 알파

    # 경계 밖 색 번짐 제거용: 각 경계 픽셀의 '가장 가까운 내부 색'
    inner = m.astype(bool)
    dist, (iy, ix) = ndimage.distance_transform_edt(~inner, return_indices=True)
    F = rgb[iy, ix].astype(np.float32)
    P = rgb.astype(np.float32)

    S = 3
    up = cv2.resize(P, (w * S, h * S), interpolation=cv2.INTER_LANCZOS4)
    a = a3
    a = cv2.GaussianBlur(a, (0, 0), 0.6)  # 계단 현상 완화 (3배 기준 0.2px)

    Fup = cv2.resize(F, (w * S, h * S), interpolation=cv2.INTER_LANCZOS4)

    aa = np.repeat(a[:, :, None], 3, axis=2)
    # 경계(반투명) 픽셀은 '가장 가까운 내부 색'으로 채워 분홍/보라 테두리(헤일로) 제거
    w_edge = np.clip((0.92 - a) / 0.55, 0.0, 1.0)[:, :, None]
    F_use = np.clip(up * (1.0 - w_edge) + Fup * w_edge, 0, 255)

    rgba = np.dstack([F_use, a * 255.0]).astype(np.uint8)
    pim = Image.fromarray(rgba, "RGBA")
    pim = pim.crop(pim.getbbox())
    pim = pim.filter(ImageFilter.UnsharpMask(radius=2.0, percent=35, threshold=2))
    os.makedirs(ASSETS, exist_ok=True)
    pim.save(os.path.join(ASSETS, "monchhichi_kitty.png"))
    print("kitty", pim.size)

    fw, fh = pim.size
    # 얼굴 아이콘: 동그란 핑크 배지에 얼굴을 담아 잘린 직선 경계가 보이지 않게
    head = pim.crop((0, 0, fw, int(fh * 0.62)))
    hb = head.getbbox()
    head = head.crop(hb)
    side = max(head.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(head, ((side - head.width) // 2, int(side * 0.02)), head)
    # 얼굴이 원 안에 꽉 차도록 살짝 확대
    sq = sq.resize((int(side * 1.12), int(side * 1.12)), Image.LANCZOS)
    badge = Image.new("RGBA", (side * 2, side * 2), (0, 0, 0, 0))
    grad = Image.new("RGB", (side * 2, side * 2), (0xFC, 0xE8, 0xEC))
    badge.paste(grad, (0, 0))
    badge.alpha_composite(sq, ((side * 2 - sq.width) // 2, (side * 2 - sq.height) // 2))
    mask = Image.new("L", badge.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, badge.width - 1, badge.height - 1), fill=255)
    badge.putalpha(mask)
    sq512 = badge.resize((512, 512), Image.LANCZOS)
    sq512.save(os.path.join(ASSETS, "monchhichi_icon.png"))
    sq512.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, "monchhichi_icon_256.png"))
    sq512.save(os.path.join(ASSETS, "app_icon.ico"),
               sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("done")


if __name__ == "__main__":
    main()
