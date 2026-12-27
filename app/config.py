"""Đường dẫn, hằng số (mục 5 đến 8 của MASTER_PROMPT.md) và phần cấu hình người dùng chỉnh được."""
import json
import logging
import math
import os
import re
import threading
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

VERSION = "1.0"
ROOT = Path(__file__).resolve().parent.parent
WEB, MODELS, PLUGINS = (ROOT / d for d in ("web", "models", "plugins"))
HOME = Path(os.environ.get("TE_NGA_HOME", ROOT))   # test hệ thống trỏ biến này sang thư mục tạm để không đụng dữ liệu thật
VIDEOS, DATA, ALERTS = (HOME / d for d in ("videos", "data", "alerts"))

# Trạng thái, xếp từ nhẹ tới nặng: trạng thái chung là cái đứng sau cùng trong danh sách này.
STATES = ("BINH_THUONG", "CANH_BAO_SOM", "KHONG_GIAM_SAT", "NGHI_NGA", "BAO_DONG")
BINH_THUONG, CANH_BAO_SOM, KHONG_GIAM_SAT, NGHI_NGA, BAO_DONG = STATES

# --- Camera (mục 5)
MAX_SIDE = 1280                              # cạnh dài tối đa của khung hình, px
OPEN_TIMEOUT_MS, READ_TIMEOUT_MS = 4000, 3000
TCP_TIMEOUT_S, RETRY_S = 2.0, 2.0
LOST_AFTER_S, FROZEN_AFTER_S = 1.5, 5.0      # không có khung mới; khung giống hệt nhau
DARK_LEVEL, DARK_AFTER_S = 40, 10.0            # chỗ sáng của hình (0..255) thấp hơn mức này đủ lâu: ống kính bị che hoặc phòng tắt đèn
HOLD_END_S = 20.0                            # hết video mà đang nghi ngã: giữ khung cuối tối đa chừng này
MAX_UPLOAD = 2 * 1024**3
VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv")

# --- Khớp và bám người (mục 6)
CONF_KPT = 0.35
JOINT_GAP = 0.5                              # khớp vắng lâu hơn thì khởi tạo lại bộ lọc
EURO_MIN, EURO_BETA, EURO_D = 1.5, 1.2, 1.0
HIST_S, HIST_MAX = 6.0, 400
TTL_S = 3.0                                  # người bình thường mất dấu quá lâu thì quên
INHERIT_S, INHERIT_DIST = 3.0, 2.5           # ID mới được nhận hồ sơ vừa mất: trong bao lâu, cách mấy L
CPU_MIN_FPS = 12                             # dưới mức này thì đổi sang mô hình nhỏ
IMG_GPU, IMG_CPU = 640, 480

# --- Hồ sơ đứng (mục 7.1). Đơn vị L là chiều dài thân từ vai tới hông.
H0 = 1.84                                    # hông cao hơn cổ chân mấy L khi đứng
STAND_THETA, STAND_V, STAND_TORSO, STAND_LEG = 25.0, 0.35, 0.8, 1.35
PROFILE_S, FLOOR_JUMP, FLOOR_S = 0.5, 0.3, 5.0
SEAT_THETA, SEAT_LEG, H_L = 40.0, 0.5, 3.45  # người ngồi: thân nghiêng tối đa, cổ chân thấp hơn hông mấy L; chiều cao đứng bằng mấy L
PROFILE_TAU, MOVED, MOVED_S = 1.0, 0.5, 0.3   # tốc độ học; cổ chân dời mấy L, trong bao lâu, thì học lại

# --- Phát hiện ngã (mục 7.2, 7.3)
WIN_V, WIN_V_MAX = 0.30, 0.50
WIN_E, E_STILL = 1.0, 0.08
U_NAM, U_DAO, H_THAP = 0.50, 0.15, 0.50
HIP_THAP, HIP_SAN = 0.65, 0.35
U_DUNG, HIP_DUNG = 0.75, 0.75
SAME_BODY = 0.5                              # hai khung chồng nhau từng này trở lên thì là cùng một người
DROP_S, DROP_MIN = 1.0, 0.3                   # ngã từ ghế rơi quãng ngắn nên chậm hơn: ngưỡng tính theo căn bậc hai độ cao hông ngay trước đó
LOW = 0.65                                   # khung người còn mấy phần chiều cao thì coi là đã xuống thấp
T_FAST, PEAK_BEFORE, PEAK_AFTER = 0.3, 1.5, 0.8
T_SLOW = 10.0
T_GONE, T_LOST = 1.0, 10.0                   # N3: vắng bao lâu thì coi là mất dấu; Đ3: mất dấu bao lâu thì báo đỏ
T_CANCEL, T_CLEAR = 1.0, 2.0                 # đứng dậy bao lâu thì hủy nghi ngã, hết báo động
T_MOVING = 10.0
COOLDOWN_S = 15.0

# --- Cảnh báo sớm (mục 7.4)
WIN_GAIT, GAIT_EVERY, T_WARN, T_WARN_OFF = 4.0, 0.2, 2.0, 3.0
FPS_MIN, MIN_HEIGHT = 8, 120
WALK_U, WALK_HIP = 0.6, 0.8                 # đang đi: thân đứng, hông cao
TRAVEL_MIN, GROWTH_MIN = 1.0, 0.12
SWAY_BASE, STEP_S = 0.06, 0.55
AI_TAY, ARM_MIN = 0.50, 0.20
AI_CHAN, LEG_MIN = 0.40, 0.15
SIT_FACTOR, SIT_HIP, SIT_SHOW_S = 1.4, 0.45, 10.0
WARN_LOG_S = 30.0

# --- Cổng cắm mô hình (mục 7.6)
SEQ_LEN, SEQ_HZ, MODEL_EVERY, MODEL_P = 60, 20, 0.5, 0.8

# --- Clip bằng chứng (mục 8)
RING_S, CLIP_FPS, CLIP_BEFORE, CLIP_AFTER, JPEG_Q = 20.0, 15, 5.0, 5.0, 80
MIN_FREE_GB = 1.0

# --- Vận hành (mục 4, 9)
HOST, PORTS = "127.0.0.1", range(8000, 8011)
AI_DEAD_S = 3.0                              # luồng AI im lâu hơn thì coi là không giám sát
MAX_ERRORS = 10                              # lỗi liên tiếp thì nạp lại mô hình
AUDIO_FRESH_S = 5.0                          # trang web phải báo "còi chạy được" trong chừng này, không thì máy tự hú
UNWATCHED_S, CHIME_EVERY_S = 30.0, 300.0      # mất hình bao lâu thì kêu chuông nhắc, rồi nhắc lại mỗi bao lâu
RED_HOLD_S = 5.0                             # hết video lúc vừa báo đỏ: giữ khung cuối để còn kịp thấy và nghe


@dataclass(frozen=True)
class Rules:
    """Phần cấu hình mà bộ phân tích cần, bất biến để đổi giữa chừng không bị nửa cũ nửa mới."""
    v_fall: float = 1.8
    immobile_seconds: float = 3.0
    sway_level: int = 6
    zones: tuple = ()                        # ((loại, ((x, y), ...)), ...) tọa độ 0..1

    @property
    def sway_warn(self):
        return SWAY_BASE * 1.25 ** (6 - self.sway_level)


def _number(lo, hi, kind=float):
    def check(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError(f"phải là số từ {lo} đến {hi}")
        return kind(v)
    return check


def _bool(v):
    if not isinstance(v, bool):
        raise ValueError("phải là true hoặc false")
    return v


def _rotate(v):
    if v not in (0, 90, 180, 270) or isinstance(v, bool):
        raise ValueError("góc xoay phải là 0, 90, 180 hoặc 270")
    return int(v)


def _source(v):
    if v is None:
        return None
    if not isinstance(v, dict) or v.get("type") not in ("url", "usb", "file") or not isinstance(v.get("value"), (str, int)):
        raise ValueError("nguồn hình không hợp lệ")
    return {"type": v["type"], "value": v["value"], "rotate": _rotate(v.get("rotate", 0))}


def _zones(v):
    if not isinstance(v, list) or len(v) > 20:
        raise ValueError("danh sách vùng không hợp lệ")
    unit = _number(0, 1)
    out = []
    for z in v:
        if not isinstance(z, dict) or z.get("kind") not in ("nghi", "bo_qua") or not isinstance(z.get("points"), list) or not 3 <= len(z["points"]) <= 30:
            raise ValueError("mỗi vùng cần loại hợp lệ và từ 3 đến 30 góc")
        out.append({"kind": z["kind"], "points": [[unit(x), unit(y)] for x, y in z["points"]]})
    return out


def _model(v):
    if v != "auto" and not (isinstance(v, str) and re.fullmatch(r"[\w.-]+\.pt", v)):
        raise ValueError("tên mô hình không hợp lệ")
    return v


FIELDS = {  # tên: (mặc định, hàm kiểm tra)
    "v_fall": (1.8, _number(1, 4)),
    "immobile_seconds": (3.0, _number(1, 15)),
    "sway_level": (6, _number(1, 10, int)),
    "siren_on": (True, _bool),
    "sharpness": (5, _number(0, 10, int)),
    "source": (None, _source),
    "loop": (True, _bool),
    "zones": ([], _zones),
    "model_gpu": ("yolo11s-pose.pt", _model),
    "model_cpu": ("auto", _model),
    "max_alerts_gb": (2.0, _number(0.1, 1000)),
}
SLIDERS = ("v_fall", "immobile_seconds", "sway_level", "siren_on", "sharpness")
WEB_FIELDS = (*SLIDERS, "zones", "rotate")   # những mục trang web được sửa qua PATCH /api/config


class ConfigStore:
    """data/config.json: đọc một lần, sửa trong bộ nhớ, ghi ra file tạm rồi thay để mất điện cũng không hỏng file."""

    def __init__(self, path=DATA / "config.json"):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.rev = 0
        self._data = {k: deepcopy(default) for k, (default, _) in FIELDS.items()}
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            assert isinstance(saved, dict)
        except FileNotFoundError:
            saved = {}
        except (OSError, ValueError, AssertionError):
            logging.warning("config.json hỏng, dùng cấu hình mặc định; bản hỏng được giữ lại với đuôi .bad")
            os.replace(self.path, self.path.with_suffix(".bad"))
            saved = {}
        for key, (_, check) in FIELDS.items():
            if key in saved:
                try:
                    self._data[key] = check(saved[key])
                except (ValueError, TypeError) as e:
                    logging.warning("config.json: bỏ qua mục %s (%s)", key, e)

    def get(self):
        with self._lock:
            return deepcopy(self._data)

    def rules(self):
        with self._lock:
            d = self._data
            zones = tuple((z["kind"], tuple(map(tuple, z["points"]))) for z in d["zones"])
            return Rules(d["v_fall"], d["immobile_seconds"], d["sway_level"], zones)

    def patch(self, changes, allowed=tuple(FIELDS)):
        """Kiểm tra hết rồi mới sửa: sai một mục thì không mục nào bị đổi."""
        if not isinstance(changes, dict):
            raise ValueError("dữ liệu gửi lên phải là một đối tượng JSON")
        new = {}
        for key, value in changes.items():
            if key not in allowed:
                raise ValueError(f"không có mục {key!r}")
            try:
                new[key] = _rotate(value) if key == "rotate" else FIELDS[key][1](value)
            except (ValueError, TypeError) as e:
                raise ValueError(f"{key}: {e}") from None
        with self._lock:
            rotate = new.pop("rotate", None)
            if rotate is not None and self._data["source"]:
                self._data["source"]["rotate"] = rotate
            self._data.update(new)
            self._save()
        return self.get()

    def reset_sliders(self):
        return self.patch({k: FIELDS[k][0] for k in SLIDERS})

    def _save(self):
        self.rev += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schema": 1, **self._data}, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)
