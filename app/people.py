"""Hồ sơ từng người: lọc khớp, lịch sử theo thời gian, đồng hồ giữ điều kiện, nối lại ID.

Mã thuần NumPy: thời gian luôn do nơi gọi đưa vào, không đọc đồng hồ, không đụng ổ đĩa.
"""
from dataclasses import dataclass

import numpy as np

from . import config as C


@dataclass
class Detection:
    track_id: int
    box: np.ndarray                          # x1, y1, x2, y2 (px)
    kpts: np.ndarray                         # (17, 3): x, y, độ tin cậy


class HoldTimer:
    """Điều kiện đã giữ được bao lâu. Sai hoặc không có dữ liệu trong tối đa `gap` giây thì chưa tính là đứt."""

    def __init__(self, gap=0.5):
        self.gap, self.start, self.last = gap, None, None

    def update(self, t, ok):
        if self.last is not None and t - self.last > self.gap:
            self.start = self.last = None
        if ok:
            self.start = t if self.start is None else self.start
            self.last = t
        return 0.0 if self.start is None else self.last - self.start


class Median3:
    """Trung vị 3 mẫu hợp lệ gần nhất của từng khớp: chặn khớp nhận nhầm chỗ trong đúng một khung."""

    def __init__(self):
        self.xy = np.full((3, 17, 2), np.nan)
        self.t = np.full((3, 17), -np.inf)

    def __call__(self, t, xy):
        ok = ~np.isnan(xy[:, 0])
        self.xy[:2, ok], self.xy[2, ok] = self.xy[1:, ok], xy[ok]
        self.t[:2, ok], self.t[2, ok] = self.t[1:, ok], t
        full = ok & (t - self.t[0] <= C.JOINT_GAP)
        out = xy.copy()
        out[full] = np.sort(self.xy[:, full], axis=0)[1]
        return out


def _alpha(cutoff, dt):
    return 1.0 / (1.0 + 1.0 / (2.0 * np.pi * cutoff * dt))


class OneEuro:
    """One-Euro cho 17 khớp. Tốc độ chia cho chiều dài thân `scale` để đứng gần hay xa đều lọc như nhau."""

    def __init__(self):
        self.t = np.full(17, -np.inf)
        self.x, self.dx = np.zeros((17, 2)), np.zeros((17, 2))

    def __call__(self, t, xy, scale):
        ok = ~np.isnan(xy[:, 0])
        gap = t - self.t
        new, old = ok & (gap > C.JOINT_GAP), ok & (gap <= C.JOINT_GAP)
        self.x[new], self.dx[new] = xy[new], 0.0
        dt = np.maximum(gap[old], 1e-3)[:, None]
        step = xy[old] - self.x[old]
        self.dx[old] += _alpha(C.EURO_D, dt) * (step / dt - self.dx[old])
        speed = np.hypot(self.dx[old, 0], self.dx[old, 1])[:, None] / scale
        self.x[old] += _alpha(C.EURO_MIN + C.EURO_BETA * speed, dt) * step
        self.t[ok] = t
        return np.where(ok[:, None], self.x, np.nan)


class History:
    """6 giây gần nhất, đo bằng thời gian chứ không bằng số khung. Mảng liền khối nên lấy cửa sổ chỉ là cắt lát."""

    COLS = ("xh", "yh", "ya", "yd", "torso", "L", "theta", "u", "hip_h", "v", "v_head", "omega", "ratio", "legs", "clear")

    def __init__(self):
        cap = 2 * C.HIST_MAX
        self.a = self.b = 0
        self.t, self.xy, self.conf = np.zeros(cap), np.zeros((cap, 17, 2)), np.zeros((cap, 17))
        for name in self.COLS:
            setattr(self, name, np.full(cap, np.nan))

    def append(self, t, xy, conf):
        if self.b == len(self.t):
            n = self.b - self.a
            for name in ("t", "xy", "conf", *self.COLS):
                arr = getattr(self, name)
                arr[:n] = arr[self.a:self.b]
            self.a, self.b = 0, n
        i = self.b
        self.t[i], self.xy[i], self.conf[i] = t, xy, conf
        self.b += 1
        self.a = max(self.a, self.b - C.HIST_MAX, self.since(t - C.HIST_S).start)
        return i

    def since(self, t0):
        return slice(self.a + int(np.searchsorted(self.t[self.a:self.b], t0)), self.b)


class PersonRecord:
    """Mọi thứ phần mềm biết về một người. Phần máy trạng thái do FallStrokeAnalyzer điền."""

    def __init__(self, no, track_id, t):
        self.no, self.track_id, self.last_seen = no, track_id, t
        self.box = None
        self.median, self.euro, self.hist = Median3(), OneEuro(), History()
        # Hồ sơ đứng (mục 7.1); L = 0 nghĩa là chưa biết
        self.ready, self.L, self.H, self.h0, self.y_floor = False, 0.0, 0.0, C.H0, np.nan
        self.stood = False                   # đã thấy đứng thẳng; chưa thì hồ sơ mới là ước lượng từ dáng ngồi
        self.t_floor, self.t_moved, self.t_seat, self.first = HoldTimer(), HoldTimer(), HoldTimer(), []
        # Máy trạng thái (mục 7.3)
        self.state, self.reason, self.t_suspect, self.t_fall = C.BINH_THUONG, None, None, None
        self.suppressed = False              # đã bấm "Không sao" / "Đã kiểm tra" mà vẫn nằm
        self.t_up, self.t_still, self.still, self.countdown = HoldTimer(0.3), HoldTimer(), 0.0, 0.0
        self.extremes, self.model_says = {}, {}
        self.forget_fall()
        # Cảnh báo sớm (mục 7.4)
        self.warns, self.logged, self.over = {}, {}, {}      # lý do -> hiện tới lúc nào, lần ghi cuối, đồng hồ vượt ngưỡng
        self.sway = self.arm = self.leg = None
        self.next_gait = self.next_model = self.t_sit = None
        self.t_lie = HoldTimer(1.0)
        self.vmax = {}                       # giây -> tốc độ rơi lớn nhất, cho mức cao nhất 10 giây qua
        self.now = None

    def forget_fall(self):
        self.peaks, self.t_fast, self.t_slow = [], HoldTimer(), HoldTimer(1.0)

    @property
    def scale(self):
        return self.L or 0.29 * (self.box[3] - self.box[1])


class TrackHistoryManager:
    """Nối ID của tracker với hồ sơ người. Người ngã làm khung bao đổi hình nên tracker hay cấp ID mới: hồ sơ phải đi theo."""

    def __init__(self):
        self.people = []

    def __iter__(self):
        return iter(self.people)

    def match(self, t, detections):
        known = {p.track_id: p for p in self.people}
        pairs = [(known[d.track_id], d) for d in detections if d.track_id in known]
        fresh = [d for d in detections if d.track_id not in known]
        seen = {p.no for p, _ in pairs}
        lost = [p for p in self.people if p.no not in seen and t - p.last_seen <= C.INHERIT_S]
        near = sorted(((float(np.hypot(*(_center(p.box) - _center(d.box)))) / p.scale, i, j)
                       for i, p in enumerate(lost) for j, d in enumerate(fresh)))
        used_p, used_d = set(), set()
        for dist, i, j in near:
            if dist <= C.INHERIT_DIST and i not in used_p and j not in used_d:
                used_p.add(i)
                used_d.add(j)
                lost[i].track_id = fresh[j].track_id
                pairs.append((lost[i], fresh[j]))
        for j, d in enumerate(fresh):
            if j not in used_d:
                numbers = {p.no for p in self.people}
                p = PersonRecord(next(n for n in range(1, len(numbers) + 2) if n not in numbers), d.track_id, t)
                self.people.append(p)
                pairs.append((p, d))
        for p, d in pairs:
            p.last_seen, p.box = t, d.box
        return pairs

    def purge(self, t):
        self.people = [p for p in self.people if p.state in (C.NGHI_NGA, C.BAO_DONG) or t - p.last_seen <= C.TTL_S]


def _center(box):
    return np.array([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2])
