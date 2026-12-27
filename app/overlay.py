"""Vẽ lên hình (mục 9.4). Chữ tiếng Việt vẽ sẵn bằng Pillow rồi dán, vì cv2.putText không có dấu."""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config as C

COLOR = {C.BINH_THUONG: (75, 175, 60), C.CANH_BAO_SOM: (0, 190, 245), C.NGHI_NGA: (0, 120, 255), C.BAO_DONG: (40, 40, 225)}      # BGR
TEXT = {C.BINH_THUONG: "Bình thường", C.CANH_BAO_SOM: "Cảnh báo sớm", C.NGHI_NGA: "NGHI NGÃ", C.BAO_DONG: "BÁO ĐỘNG"}
ZONE = {"nghi": ("Giường / sofa", (200, 150, 60)), "bo_qua": ("Vùng bỏ qua", (150, 150, 150))}
BONES = ((5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6))


def _font(size):
    for name in ("segoeuib.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


@lru_cache(64)
def tag(text, color, size):
    font = _font(size)
    x1, y1, x2, y2 = font.getbbox(text)
    pad = size // 3
    dark = sum(color) > 380                  # nền vàng thì chữ đen mới đọc được
    im = Image.new("RGB", (int(x2 - x1) + 2 * pad, int(y2 - y1) + 2 * pad), color)
    ImageDraw.Draw(im).text((pad - x1, pad - y1), text, font=font, fill=(0, 0, 0) if dark else (255, 255, 255))
    return np.asarray(im)                    # vẽ thẳng bằng thứ tự BGR nên không phải đổi màu


def paste(image, patch, x, y):
    h, w = image.shape[:2]
    ph, pw = min(patch.shape[0], h), min(patch.shape[1], w)
    x, y = int(np.clip(x, 0, w - pw)), int(np.clip(y, 0, h - ph))
    image[y:y + ph, x:x + pw] = patch[:ph, :pw]


def draw(image, people, zones, t):
    """Trả về bản sao đã vẽ; khung gốc có thể còn được dùng lại (khung cuối của video)."""
    image = image.copy()
    h, w = image.shape[:2]
    size = max(16, round(max(h, w) / 50))
    for kind, points in zones:
        name, color = ZONE[kind]
        corners = np.rint(np.array(points) * (w, h)).astype(np.int32)
        cv2.polylines(image, [corners], True, color, 2, cv2.LINE_AA)
        paste(image, tag(name, color, size * 3 // 4), *corners.min(0))
    for p in people:
        color, hist = COLOR[p.state], p.hist
        if p.last_seen == t:
            thick = max(2, round((p.box[3] - p.box[1]) / 130))
            rows = hist.since(t - 3.0)
            tail = np.stack([hist.xh[rows], hist.yh[rows]], -1)
            tail = np.rint(tail[~np.isnan(tail[:, 0])]).astype(np.int32)
            cv2.polylines(image, [tail], False, (255, 220, 120), thick, cv2.LINE_AA)
            xy = hist.xy[hist.b - 1]
            seen = ~np.isnan(xy[:, 0])
            dots = np.rint(np.nan_to_num(xy)).astype(int).tolist()
            for a, b in BONES:
                if seen[a] and seen[b]:
                    cv2.line(image, dots[a], dots[b], color, thick, cv2.LINE_AA)
            for i in np.flatnonzero(seen):
                cv2.circle(image, dots[i], thick + 1, (255, 255, 255), -1, cv2.LINE_AA)
        elif p.state not in (C.NGHI_NGA, C.BAO_DONG):
            continue                         # người đã mất dấu chỉ còn đáng vẽ khi đang nghi ngã hoặc báo động
        text = f"Người {p.no}: {TEXT[p.state]}" + (f" {math.ceil(p.countdown)}s" if p.state == C.NGHI_NGA else "")
        patch = tag(text, color, size)
        paste(image, patch, p.box[0], p.box[1] - patch.shape[0] - 4)
    return image
