"""Đại lượng và máy trạng thái (mục 7 của MASTER_PROMPT.md).

Mã thuần: nhận (thời gian, danh sách người), trả về các lần đổi trạng thái. Test, evaluate.py và lúc giám sát thật dùng chung.
"""
import logging
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Protocol

import numpy as np

from . import config as C
from .people import HoldTimer, TrackHistoryManager

NAN = float("nan")


class SequenceClassifier(Protocol):
    """Mô hình học sâu cắm thêm (ST-GCN, BiLSTM) phải có đúng hai thứ này."""
    name: str

    def predict(self, x: np.ndarray) -> dict[str, float]:
        """x: float32 (T=60, V=17, C=3), 3 giây lấy mẫu đều 20 Hz. Trả về {"nga": p, "loang_choang": p}."""


@dataclass
class Change:
    """Một lần đổi trạng thái, hoặc một cảnh báo vàng cần ghi nhật ký."""
    t: float
    no: int
    old: str
    new: str
    reason: str | None = None
    t_fall: float | None = None
    ended_by: str | None = None
    metrics: dict = field(default_factory=dict)


def slope(t, y):
    """Độ dốc bình phương tối thiểu trong WIN_V giây cuối; thiếu mẫu thì nới ra hết đoạn được đưa vào, vẫn thiếu thì 0."""
    now, ok = t[-1], ~np.isnan(y)
    t, y = t[ok], y[ok]
    n = max(3, int((t >= now - C.WIN_V - 0.02).sum()))
    t, y = t[-n:], y[-n:]
    if len(t) < 3 or t[-1] - t[0] < C.WIN_V / 2:
        return 0.0
    t = t - t.mean()
    return float(t @ (y - y.mean()) / (t @ t))


def spread(xy):
    """Độ phân tán vị trí (P84 - P16) / 2 trung bình các khớp, px. NaN nếu ít hơn 5 khớp có mặt từ 60% số khung."""
    ok = ~np.isnan(xy[..., 0])
    joints = ok.sum(0) >= 0.6 * len(xy)
    if joints.sum() < 5:
        return NAN
    s = np.sort(xy[:, joints], axis=0)       # NaN được xếp xuống cuối
    n = ok[:, joints].sum(0) - 1
    lo, hi = (np.rint(n * q).astype(int) for q in (0.16, 0.84))
    k = np.arange(len(n))
    return float(np.hypot(*((s[hi, k] - s[lo, k]) / 2).T).mean())


def swing(z):
    """Biên độ P90 - P10 theo từng trục; NaN nếu khớp có mặt dưới 70% số khung."""
    ok = ~np.isnan(z[:, 0])
    if ok.mean() < 0.7:
        return np.full(z.shape[1], NAN)
    lo, hi = np.percentile(z[ok], (10, 90), axis=0)
    return hi - lo


def imbalance(a, b, least):
    big = np.maximum(a, b)                   # khác max(): một bên NaN thì ra NaN, và so sánh dưới đây thành sai
    return float(abs(a - b) / big) if big >= least else None


def sway(t, xy, L):
    """Độ lắc ngang: phần lệch khỏi đường đi cong mượt (bậc 2), đo vuông góc với hướng đi chính, tính bằng L.

    Trung bình trượt STEP_S giây làm nhẹ nhịp đưa hông theo từng bước, vốn nhanh gấp đôi nhịp loạng choạng.
    """
    basis = np.vander(t - t.mean(), 3)
    smooth = basis @ np.linalg.lstsq(basis, xy, rcond=None)[0]
    along = np.linalg.svd(smooth - smooth.mean(0), full_matrices=False)[2][0]    # của đường đã làm mượt: đi về phía camera thì bề lắc có thể dài hơn cả quãng đường trên ảnh
    side = (xy - smooth) @ np.array([-along[1], along[0]]) / L
    n = max(1, round(C.STEP_S * (len(t) - 1) / (t[-1] - t[0])))
    return float(np.std(np.convolve(side, np.full(n, 1 / n), "valid")))


def middle(a, b):
    return b if np.isnan(a[0]) else a if np.isnan(b[0]) else (a + b) / 2


def inside(x, y, rules, kind):
    """Điểm (tọa độ 0..1) có nằm trong vùng nào thuộc loại này không."""
    for k, points in rules.zones:
        hit = False
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
        if k == kind and hit:
            return True
    return False


def overlap(a, b):
    """Phần giao trên phần hợp của hai khung (x1, y1, x2, y2)."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    both = max(w, 0) * max(h, 0)
    return both / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both)


class FallStrokeAnalyzer:
    def __init__(self, model: SequenceClassifier | None = None):
        self.model = model
        self.reset()

    def reset(self):
        self.people, self.t = TrackHistoryManager(), 0.0

    def update(self, t, detections, rules, size):
        """Một khung hình. Khi mất hình thì vẫn gọi với danh sách rỗng, để người đang nghi ngã được đếm tiếp."""
        self.t, out = t, []
        w, h = size
        detections = [d for d in detections if not inside((d.box[0] + d.box[2]) / 2 / w, (d.box[1] + d.box[3]) / 2 / h, rules, "bo_qua")]
        seen = set()
        for p, d in self.people.match(t, detections):
            seen.add(p.no)
            self._measure(p, t, d, rules, size)
        for p in self.people:
            self._decide(p, t, p.no in seen, rules, out)
        self.people.purge(t)
        return out

    def ack(self, no):
        """Người dùng bấm "Không sao" hoặc "Đã kiểm tra"."""
        out = []
        for p in self.people:
            if p.no == no and p.state in (C.NGHI_NGA, C.BAO_DONG):
                p.suppressed = True
                self._to(p, C.BINH_THUONG, out, ended_by="nguoi_dung")
        return out

    # ---------------------------------------------------------------- đại lượng (mục 7.1, 7.2)

    def _measure(self, p, t, d, rules, size):
        hist = p.hist
        before = hist.t[hist.b - 1] if hist.b > hist.a else t
        xy = np.where(d.kpts[:, 2:] >= C.CONF_KPT, d.kpts[:, :2], np.nan)
        xy = p.euro(t, p.median(t, xy), p.scale)
        i = hist.append(t, xy, d.kpts[:, 2])
        shoulder, hip, ankle = middle(xy[5], xy[6]), middle(xy[11], xy[12]), middle(xy[15], xy[16])
        up = shoulder - hip
        torso, theta = float(np.hypot(*up)), float(np.degrees(np.arctan2(abs(up[0]), -up[1])))
        x1, y1, x2, y2 = d.box
        tall = float(y2 - y1)
        hist.xh[i], hist.yh[i], hist.ya[i], hist.yd[i], hist.theta[i] = *hip, ankle[1], xy[0, 1], theta
        hist.torso[i], hist.ratio[i] = torso, (x2 - x1) / max(tall, 1.0)
        hist.legs[i] = not np.isnan(xy[13:, 0]).all()
        hist.clear[i] = tall >= C.MIN_HEIGHT and not self._at_edge(d.box, size)

        L = p.L or torso
        near = hist.since(t - C.WIN_V_MAX - 0.02)
        ts = hist.t[near]
        v = slope(ts, hist.yh[near])         # hông rơi so với bàn chân: đi lại gần camera thì cả hai cùng xuống trên hình
        v = v if np.isnan(ankle[1]) else min(v, v - slope(ts, hist.ya[near]))        # nhấc chân lên giường thì chỉ chân đổi chỗ, hông phải tự rơi mới tính
        v = NAN if np.isnan(hip[1]) else v / L
        self._profile(p, t, min(t - before, C.JOINT_GAP), torso, theta, v, hip[1], ankle[1], tall)

        L = p.L or torso
        second = hist.since(t - C.WIN_E)
        u = -float(up[1]) / L
        floor = p.y_floor if p.ready else ankle[1]
        hip_h = float(floor - hip[1]) / (p.h0 * L)
        gone = p.ready and np.isnan(shoulder[0]) and np.isnan(hip[0]) and tall <= C.H_THAP * p.H    # đổ dọc hướng nhìn: vai và hông đều khuất, chỉ còn khung người thấp hẳn
        if np.isnan(u):                      # ngã về phía camera: vai văng ra ngoài hình, chỉ còn thấy hông đã ở sát sàn
            lying = p.ready and (gone or hip_h <= C.HIP_SAN)
        elif not p.ready:                    # mở phần mềm khi đã có người nằm: chưa biết chiều cao nên chỉ dựa vào góc thân
            lying = u <= C.U_NAM
        else:
            lying = u <= C.U_DAO or (u <= C.U_NAM and (tall / p.H <= C.H_THAP or hist.legs[second].mean() < 0.5))
        # Ngả lưng trên sofa thấp: thân trông ngắn lại nhưng vẫn dựng và gối không thấp hơn hông. Nằm đổ ra xa camera cũng ngắn thân, nhưng gối thấp hơn hông.
        seated = u > C.U_DAO and theta < C.SEAT_THETA and middle(xy[13], xy[14])[1] <= hip[1]
        p.now = SimpleNamespace(
            u=u, v=v, theta=theta, lying=lying, seated=seated, gone=gone, hip_h=hip_h, omega=abs(slope(ts, hist.theta[near])),
            e_post=spread(hist.xy[second]) / L, low=lying or tall <= C.LOW * p.H, rest=inside(hip[0] / size[0], hip[1] / size[1], rules, "nghi"), edge=self._at_edge(d.box, size))
        hist.L[i], hist.u[i], hist.hip_h[i], hist.v[i], hist.omega[i] = L, u, hip_h, v, p.now.omega
        hist.v_head[i] = slope(ts, hist.yd[near]) / L
        high = hist.hip_h[hist.since(t - C.DROP_S)]
        high = high[~np.isnan(high)].max(initial=0.0) if p.ready else 1.0
        p.now.v = hist.v[i] = v = v / float(np.sqrt(np.clip(high, C.DROP_MIN, 1.0)))
        if p.ready and v == v:
            sec = int(t)
            p.vmax = {k: x for k, x in p.vmax.items() if k > sec - 10}
            p.vmax[sec] = max(v, p.vmax.get(sec, 0.0))

    @staticmethod
    def _at_edge(box, size):
        return box[0] <= 2 or box[1] <= 2 or box[2] >= size[0] - 2 or box[3] >= size[1] - 2

    @staticmethod
    def _profile(p, t, dt, torso, theta, v, y_hip, y_ankle, tall):
        """Học chiều dài thân, chiều cao và vạch sàn, chỉ trong lúc người đó đang đứng thẳng và yên."""
        L, feet = p.L or torso, not np.isnan(y_ankle)
        ok = theta < C.STAND_THETA and abs(v) < C.STAND_V and torso > C.STAND_TORSO * L and (not feet or (y_ankle - y_hip) / L > C.STAND_LEG)
        held = p.t_floor.update(t, ok)
        if not p.stood:
            if not ok:
                FallStrokeAnalyzer._seat(p, t, dt, torso, theta, v, y_hip, y_ankle)
                return
            p.first = [f for f in p.first if f[0] >= p.t_floor.start] + [(t, torso, tall, y_ankle - y_hip)]
            if held < C.PROFILE_S:
                return
            first = np.array(p.first)
            p.L, p.H = np.median(first[:, 1:3], axis=0).tolist()
            legs = first[~np.isnan(first[:, 3]), 3]
            p.h0 = float(np.median(legs)) / p.L if len(legs) else C.H0
            p.y_floor, p.ready, p.stood, p.first = float(y_ankle if feet else y_hip + p.h0 * p.L), True, True, []
            return
        # Đi ra xa hoặc lại gần: hình co giãn làm |v| và torso lệch khỏi điều kiện trên mãi, hồ sơ sẽ đóng băng ở cỡ cũ.
        # Cổ chân đã dời hẳn chỗ, người vẫn thẳng và cỡ người đổi đúng chiều thì học lại ngay. Đang nghi ngã thì không:
        # người bò dọc hướng nhìn của camera trông cũng y như vậy.
        moved = (p.state in (C.BINH_THUONG, C.CANH_BAO_SOM) and not p.suppressed and feet and theta < C.STAND_THETA and y_ankle - y_hip > C.STAND_LEG * torso
                 and abs(y_ankle - p.y_floor) > C.MOVED * p.L and (torso > p.L) == (y_ankle > p.y_floor))
        if p.t_moved.update(t, moved) >= C.MOVED_S and moved:
            p.L, p.H, p.y_floor = torso, tall, float(y_ankle)
            return
        if not ok:
            return
        a = 1 - np.exp(-dt / C.PROFILE_TAU)
        p.L += a * (torso - p.L)
        p.H += a * (tall - p.H)
        if feet:
            p.h0 += a * ((y_ankle - y_hip) / p.L - p.h0)
            p.y_floor = float(y_ankle)
        else:                                # chân khuất: vạch sàn không được tụt theo người đang ngồi xuống sau bàn
            floor = float(y_hip + p.h0 * p.L)
            if floor < p.y_floor + C.FLOOR_JUMP * p.L or held >= C.FLOOR_S:
                p.y_floor = floor

    @staticmethod
    def _seat(p, t, dt, torso, theta, v, y_hip, y_ankle):
        """Chưa từng thấy người này đứng: ước lượng hồ sơ lúc họ ngồi, để ngã từ ghế cũng bắt được."""
        ok = (p.state in (C.BINH_THUONG, C.CANH_BAO_SOM) and theta < C.SEAT_THETA and abs(v) < C.STAND_V and y_ankle - y_hip > C.SEAT_LEG * torso
              and torso > C.STAND_TORSO * (p.L or torso))    # nằm hướng ra xa camera trông như ngồi nhưng thân ngắn hẳn lại: không học theo
        if p.t_seat.update(t, ok) < C.PROFILE_S or not ok:
            return
        a = 1 - np.exp(-dt / C.PROFILE_TAU) if p.ready else 1.0
        p.L += a * (torso - p.L)
        p.H, p.y_floor, p.ready = C.H_L * p.L, float(y_ankle), True

    # ---------------------------------------------------------------- máy trạng thái (mục 7.3)

    def _decide(self, p, t, seen, rules, out):
        m, up = p.now, 0.0
        if seen:
            watch = p.ready and not m.rest
            if p.ready and m.v >= rules.v_fall:
                p.peaks.append((t, m.v))
            p.t_fast.update(t, watch and m.lying and (m.gone or m.hip_h <= C.HIP_THAP))
            p.t_slow.update(t, watch and m.lying and m.hip_h <= C.HIP_SAN and not m.seated)
            up = p.t_up.update(t, self._upright(p))
        elif p.state in (C.NGHI_NGA, C.BAO_DONG) and self._upright(p) and any(self._upright(q) and overlap(p.box, q.box) >= C.SAME_BODY for q in self.people if q.last_seen == t):
            up = C.T_CLEAR                   # YOLO từng vẽ hai khung lên một người: hồ sơ này hết khung, người thật đang đứng dưới số kia
        p.peaks = [k for k in p.peaks if t - k[0] <= 3.0]

        if p.state == C.NGHI_NGA:
            limit = max(C.T_MOVING, 3 * rules.immobile_seconds)
            if seen:
                p.extremes = self._extremes(p, t, p.extremes)
                p.still = p.t_still.update(t, not m.e_post >= C.E_STILL)       # "không rõ" tính như bất động
            if up >= C.T_CANCEL:
                self._to(p, C.BINH_THUONG, out, ended_by="dung_day")
            elif seen and p.still >= rules.immobile_seconds:
                self._to(p, C.BAO_DONG, out, "bat_dong")
            elif seen and t - p.t_suspect >= limit:
                self._to(p, C.BAO_DONG, out, "khong_dung_day")
            elif t - p.last_seen >= C.T_LOST:
                self._to(p, C.BAO_DONG, out, "mat_dau")
            p.countdown = max(0.0, min(rules.immobile_seconds - p.still, limit - (t - p.t_suspect)) if seen else C.T_LOST - (t - p.last_seen))
        elif p.state == C.BAO_DONG:
            if up >= C.T_CLEAR:
                self._to(p, C.BINH_THUONG, out, ended_by="dung_day")
        elif p.suppressed:
            if up >= C.T_CANCEL:
                p.suppressed = False
                p.forget_fall()
        else:
            hit = self._falling(p, t, seen)
            if hit:
                self._to(p, C.NGHI_NGA, out, *hit)
        if p.state in (C.BINH_THUONG, C.CANH_BAO_SOM):
            self._warn(p, t, seen, rules, out)

    @staticmethod
    def _upright(p):
        return p.ready and p.now.u >= C.U_DUNG and p.now.hip_h >= C.HIP_DUNG

    def _falling(self, p, t, seen):
        """Trả về (lý do, lúc ngã) nếu có một trong các đường vào NGHI_NGA."""
        if not p.ready or p.now.rest:
            return None
        if not seen:                         # N3: đang rơi thì mất dấu, mà không phải đi ra khỏi hình
            last = [k for k in p.peaks if p.last_seen - k[0] <= C.T_GONE]
            return ("mat_dau", max(last, key=lambda k: k[1])[0]) if last and t - p.last_seen >= C.T_GONE and (p.now.low or not p.now.edge) else None
        start = p.t_fast.start
        if start is not None and p.t_fast.last - start >= C.T_FAST:
            near = [k for k in p.peaks if -C.PEAK_AFTER <= start - k[0] <= C.PEAK_BEFORE]
            if near:
                return "nga_nhanh", max(near, key=lambda k: k[1])[0]
        if p.t_slow.start is not None and p.t_slow.last - p.t_slow.start >= C.T_SLOW:
            return "guc_cham", t - C.T_SLOW
        if p.model_says.get("nga", 0.0) >= C.MODEL_P:
            return "mo_hinh", t
        return None

    def _to(self, p, state, out, reason=None, t_fall=None, ended_by=None):
        old, p.state, p.reason = p.state, state, reason
        if state == C.NGHI_NGA:
            p.t_suspect, p.t_fall, p.t_still, p.still, p.countdown = self.t, t_fall, HoldTimer(), 0.0, 0.0
            p.extremes = self._extremes(p, t_fall - 1.0)
            p.warns.clear()
            p.sway = p.arm = p.leg = None    # người đang nằm thì không còn số đo dáng đi
            p.t_sit = None                   # cú rơi này đã tính là nghi ngã, đừng báo thêm "ngồi sụp" sau khi người dùng bấm nút
        elif state == C.BINH_THUONG:
            p.forget_fall()
            p.model_says = {}
        out.append(Change(self.t, p.no, old, state, reason, p.t_fall, ended_by, dict(p.extremes) if state == C.BAO_DONG else {}))

    @staticmethod
    def _extremes(p, since, old=None):
        """Mức lớn nhất/nhỏ nhất của cú ngã, chỉ để ghi vào nhật ký."""
        rows, new = p.hist.since(since), dict(old or {})
        for name, col, pick in (("v_roi_max", "v", max), ("v_dau_max", "v_head", max), ("omega_max", "omega", max), ("theta_max", "theta", max),
                                ("u_min", "u", min), ("hip_h_min", "hip_h", min), ("bbox_ratio", "ratio", max)):
            x = getattr(p.hist, col)[rows]
            x = x[~np.isnan(x)].tolist() + ([new[name]] if name in new else [])
            if x:
                new[name] = round(pick(x), 3)
        return new

    # ---------------------------------------------------------------- cảnh báo sớm (mục 7.4)

    def _warn(self, p, t, seen, rules, out):
        if p.next_gait is None or t >= p.next_gait:
            p.next_gait = t + C.GAIT_EVERY
            p.sway, p.arm, p.leg = self._gait(p, t) if seen else (None, None, None)
            if self.model and seen and p.ready and (p.next_model is None or t >= p.next_model):
                p.next_model = t + C.MODEL_EVERY
                p.model_says = self._ask_model(p)
                if p.model_says.get("loang_choang", 0.0) >= C.MODEL_P:
                    self._raise(p, t, "mo_hinh", C.T_WARN_OFF, out)
            for reason, value, limit in (("loang_choang", p.sway, rules.sway_warn), ("lech_tay", p.arm, C.AI_TAY), ("lech_chan", p.leg, C.AI_CHAN)):
                timer = p.over.setdefault(reason, HoldTimer())
                held = timer.update(t, value is not None and value > limit)
                if held >= C.T_WARN or (reason in p.warns and value is not None and value >= 0.8 * limit):
                    self._raise(p, t, reason, C.T_WARN_OFF, out)
        if seen:
            m = p.now
            if p.ready and not m.rest and not m.edge and m.v >= C.SIT_FACTOR * rules.v_fall:
                p.t_sit = t
            if p.t_sit is not None and t - p.t_sit >= 1.0:
                if m.hip_h <= C.SIT_HIP and not m.lying and not m.rest:
                    self._raise(p, t, "ngoi_sup", C.SIT_SHOW_S, out)
                p.t_sit = None
            if p.t_lie.update(t, not p.ready and m.lying and not m.rest) >= C.T_SLOW:
                self._raise(p, t, "nam_lau", 1.0, out)
        p.warns = {r: until for r, until in p.warns.items() if until >= t}
        p.state, p.reason = (C.CANH_BAO_SOM, next(iter(p.warns))) if p.warns else (C.BINH_THUONG, None)

    def _raise(self, p, t, reason, show_s, out):
        new = reason not in p.warns
        p.warns[reason] = t + show_s
        if new and t - p.logged.get(reason, -C.WARN_LOG_S) >= C.WARN_LOG_S:
            p.logged[reason] = t
            values = {"sway": p.sway, "ai_tay": p.arm, "ai_chan": p.leg}
            out.append(Change(t, p.no, p.state, C.CANH_BAO_SOM, reason, metrics={k: round(v, 3) for k, v in values.items() if v is not None}))

    @staticmethod
    def _gait(p, t):
        """(độ lắc ngang, lệch tay, lệch chân), hoặc None ở chỗ không chấm được."""
        h, nothing = p.hist, (None, None, None)
        w = h.since(t - C.WIN_GAIT)
        ts = h.t[w]
        if len(ts) < 3 or ts[-1] - ts[0] < 0.9 * C.WIN_GAIT or (len(ts) - 1) / (ts[-1] - ts[0]) < 0.95 * C.FPS_MIN:
            return nothing
        if np.mean((h.u[w] > C.WALK_U) & (h.hip_h[w] > C.WALK_HIP) & (h.clear[w] == 1)) < 0.8:
            return nothing
        ok = ~np.isnan(h.xh[w])
        path = np.stack([h.xh[w][ok], h.yh[w][ok]], -1)
        known = ~np.isnan(h.torso[w])
        L = np.polyval(np.polyfit(ts[known] - t, h.torso[w][known], 2), ts - t)     # cỡ người ngay lúc đó; p.L luôn trễ khi họ đi lại gần
        k = max(1, len(L) // 4)
        if np.hypot(*np.ptp(path, axis=0)) / p.L < C.TRAVEL_MIN and abs(np.median(L[-k:]) / np.median(L[:k]) - 1) < C.GROWTH_MIN:
            return nothing
        xy = h.xy[w] / L[:, None, None]
        arms = [np.max(swing(xy[:, wrist] - xy[:, shoulder])) for wrist, shoulder in ((9, 5), (10, 6))]
        feet = [swing(xy[:, ankle, 1:] - xy[:, hip, 1:])[0] for ankle, hip in ((15, 11), (16, 12))]
        return sway(ts[ok], path, L[ok]), imbalance(*arms, C.ARM_MIN), imbalance(*feet, C.LEG_MIN)

    # ---------------------------------------------------------------- cổng cắm mô hình (mục 7.6)

    @staticmethod
    def build_sequence(p):
        """Tensor (60, 17, 3) của 3 giây gần nhất, lấy mẫu đều 20 Hz, gốc ở hông khung cuối, đơn vị L. Khớp vắng là 0."""
        h, x = p.hist, np.zeros((C.SEQ_LEN, 17, 3), np.float32)
        w = h.since(-np.inf)
        ts = h.t[w]
        at = ts[-1] - np.arange(C.SEQ_LEN)[::-1] / C.SEQ_HZ
        hips = np.stack([h.xh[w], h.yh[w]], -1)
        hips = hips[~np.isnan(hips[:, 0])]
        if not len(hips):
            return x
        for j in range(17):
            ok = ~np.isnan(h.xy[w][:, j, 0])
            if ok.any():
                tj = ts[ok]
                right = np.searchsorted(tj, at).clip(0, len(tj) - 1)
                left = (right - 1).clip(0)
                there = np.minimum(abs(tj[right] - at), abs(tj[left] - at)) <= C.JOINT_GAP / 2
                for c, values in enumerate((*((h.xy[w][ok, j] - hips[-1]) / p.scale).T, h.conf[w][ok, j])):
                    x[there, j, c] = np.interp(at[there], tj, values)
        return x

    def _ask_model(self, p):
        try:
            return {k: float(v) for k, v in self.model.predict(self.build_sequence(p)).items()}
        except Exception:                    # mô hình cắm thêm hỏng thì bỏ nó, giám sát vẫn phải chạy
            logging.exception("Mô hình cắm thêm bị lỗi, đã tắt")
            self.model = None
            return {}

    # ---------------------------------------------------------------- cho giao diện (mục 9.2)

    def describe(self, p):
        m, falling = p.now, p.state == C.NGHI_NGA
        return {
            "no": p.no, "state": p.state, "reason": p.reason, "countdown_s": p.countdown if falling else None, "profile_ready": p.ready,
            "visible": self.t - p.last_seen <= C.JOINT_GAP, "theta": m.theta, "u": m.u, "v_roi": m.v, "v_roi_max10s": max(p.vmax.values(), default=None),
            "omega": m.omega, "hip_h": m.hip_h, "e_post": m.e_post, "sway": p.sway, "ai_tay": p.arm, "ai_chan": p.leg}
