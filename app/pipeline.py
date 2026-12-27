"""Luồng AI (mục 4): lấy khung mới nhất, bám người, quyết định, vẽ, nén một lần cho cả web và clip; còi dự phòng phía máy."""
import ctypes
import importlib.util
import logging
import threading
import time
import wave
import winsound
from collections import deque
from datetime import datetime, timedelta

import cv2
import numpy as np

from . import config as C
from .analyzer import FallStrokeAnalyzer
from .camera import Camera
from .overlay import draw
from .recorder import ClipWriterThread, PendingClip, RingBuffer, stamp

AWAKE, NORMAL = 0x80000001, 0x80000000       # ES_CONTINUOUS | ES_SYSTEM_REQUIRED; ES_CONTINUOUS
SIREN = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT


def load_plugin():
    """plugins/sequence_model.py (nếu có) phải có hàm load() trả về một SequenceClassifier."""
    path = C.PLUGINS / "sequence_model.py"
    if not path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location("sequence_model", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        model = module.load()
        logging.info("Đã cắm mô hình %s", model.name)
        return model
    except Exception:
        logging.exception("Không nạp được plugins/sequence_model.py, chạy tiếp không có nó")
        return None


def make_sounds(siren, chime):
    """Còi: 1 giây lượn 600 đến 1200 Hz, đầu cuối khớp pha nên lặp không bị vấp. Chuông nhắc: hai tiếng "đinh đoong" tắt dần."""
    rate = 22050
    t = np.arange(rate) / rate
    bell = np.concatenate([np.sin(2 * np.pi * hz * t) * np.exp(-5 * t) for hz in (880, 660) * 2])
    for path, sound in (siren, np.sin(2 * np.pi * 900 * t - 300 * np.sin(2 * np.pi * t))), (chime, bell):
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", ""))
            f.writeframes((sound * 26000).astype("<i2").tobytes())


class InferenceThread(threading.Thread):
    def __init__(self, store, make_pose=None):
        super().__init__(daemon=True, name="ai")
        self.store, self.make_pose = store, make_pose or self._yolo
        self.recorder = ClipWriterThread(max_gb=lambda: self.cfg["max_alerts_gb"])
        self.camera = Camera(self._hold_end)
        self.analyzer = FallStrokeAnalyzer(load_plugin())
        self.lock = threading.Lock()         # luồng web gọi ack() trong lúc luồng này đang phân tích
        self.stopping = threading.Event()
        self.pose, self.force_cpu, self.errors = None, False, 0
        self.ai, self.ai_message, self.beat = "dang_khoi_dong", "", time.perf_counter()
        self.rev = None
        self._read_config()
        self.epoch, self.seq, self.frame_wall = self.camera.epoch, 0, 0.0
        self.jpeg, self.jpeg_no = None, 0
        self.persons, self.times, self.latency, self.next_fps = [], deque(maxlen=120), 0.0, 0.0
        self.ring, self.pending, self.finishing = RingBuffer(), {}, []
        self.open_events, self.cleared, self.red_at = {}, {}, float("-inf")
        self.audio = {}                      # mỗi trang web đang mở -> (còi có kêu được không, lúc báo)
        self.ringing = self.awake = False
        self.unwatched, self.next_chime = None, 0.0

    def _yolo(self):
        from .pose import PoseEngine
        return PoseEngine(self.cfg["model_gpu"], self.cfg["model_cpu"], self.force_cpu)

    # ---------------------------------------------------------------- gọi từ luồng web

    def ack(self, no):
        with self.lock:
            changes = self.analyzer.ack(no)
            self._handle(changes)
            self._describe()
        return bool(changes)

    def alive(self):
        return self.ai == "dang_chay" and time.perf_counter() - self.beat < C.AI_DEAD_S

    def fps(self):
        now = time.perf_counter()
        return sum(now - t <= 2.0 for t in list(self.times)) / 2.0

    def _source_status(self):
        g = self.camera.grabber
        status = g.state() if g else "chua_chon"
        return "qua_toi" if status == "dang_chay" and g.dark() and not any(p["visible"] for p in self.persons) else status

    def snapshot(self):
        now, g, persons = time.perf_counter(), self.camera.grabber, self.persons
        status = self._source_status()
        watching = self.alive() and status == "dang_chay"
        states = [C.BINH_THUONG, *(p["state"] for p in persons)] + ([] if watching else [C.KHONG_GIAM_SAT])
        fps, times = self.fps(), list(self.times)
        red = [p["no"] for p in persons if p["state"] == C.BAO_DONG]
        latest = self.recorder.latest(1)
        return {
            "seq": self.seq, "overall": max(states, key=C.STATES.index), "ai": {"status": self.ai if self.ai != "dang_chay" or self.alive() else "loi", "message": self.ai_message},
            "source": {"type": g.source["type"], "label": g.label, "status": status, "message": g.message, "tries": g.tries, "frame_age_s": now - g.last, "paused": self.camera.paused, "loop": self.camera.loop}
            if g else {"type": None, "label": "", "status": status, "message": "", "tries": 0, "frame_age_s": None, "paused": False, "loop": self.camera.loop},
            "perf": {"fps_in": g.fps() if g else 0.0, "fps_ai": fps, "latency_ms": self.latency, "device": self.pose.device_name if self.pose else "", "low_fps": watching and 0 < fps < C.FPS_MIN and bool(times) and now - times[0] > 3.0},
            "persons": persons, "alarm": {"active": bool(red), "event_id": self.open_events.get(red[0]) if red else None, "machine_siren": self.ringing},
            "last_event_id": latest[0]["id"] if latest else None, "events_rev": self.recorder.rev, "config_rev": self.store.rev, "disk_full": self.recorder.disk_full}

    # ---------------------------------------------------------------- vòng lặp

    def run(self):
        make_sounds(C.DATA / "siren.wav", C.DATA / "chime.wav")
        self.recorder.start()
        while not self.stopping.is_set():
            try:
                if self.pose is None:
                    self.ai = "dang_khoi_dong"
                    self.pose = self.make_pose()
                    self.ai, self.ai_message = "dang_chay", ""
                self._step()
                self.beat = time.perf_counter()
            except Exception as e:
                self._failed(e)
        self._set_siren(False)
        self.camera.stop(wait=5.0)           # còi đã tắt; tắt máy mà chưa nhả thì lần mở sau có thể không vào được webcam, file
        self._flush_clips()
        self.recorder.close()

    def close(self):
        self.stopping.set()
        self.join(20)

    def _failed(self, e):
        self.errors += 1
        logging.exception("Lỗi ở luồng AI (lần %d liên tiếp)", self.errors)
        if self.pose is None:                # chưa nạp được mô hình thì mọi việc khác đều vô nghĩa: báo rõ rồi thử lại
            self.ai, self.ai_message = "loi", str(e)
            self._watch_over()
            self.stopping.wait(5.0)
        elif type(e).__name__ == "OutOfMemoryError":
            logging.warning("Hết bộ nhớ GPU, chuyển sang CPU")
            self.pose, self.force_cpu, self.errors = None, True, 0
        elif self.errors >= C.MAX_ERRORS:
            self.pose, self.errors = None, 0

    def _read_config(self):
        if self.rev != self.store.rev:
            self.rev, self.cfg, self.rules = self.store.rev, self.store.get(), self.store.rules()

    def _step(self):
        self._read_config()
        if self.camera.epoch != self.epoch:
            self._new_scene()
        frame = self.camera.get(self.seq, 0.2)
        self._watch_over()
        if frame is None:
            return self._no_frame()
        self.seq = frame.seq
        if frame.epoch != self.epoch:
            return
        found = self.pose.track(frame.image)
        h, w = frame.image.shape[:2]
        with self.lock:
            self._handle(self.analyzer.update(frame.t, found, self.rules, (w, h)))
            picture = draw(frame.image, self.analyzer.people, self.rules.zones, frame.t)
            jpeg = cv2.imencode(".jpg", picture, (cv2.IMWRITE_JPEG_QUALITY, C.JPEG_Q))[1].tobytes()
            if self.ring.add(frame.t, jpeg):
                for clip in (*self.pending.values(), *(c for c, _ in self.finishing)):
                    clip.add(frame.t, jpeg)
            self._finish_clips(frame.t)
            self._describe()
        self.jpeg, self.jpeg_no = jpeg, self.jpeg_no + 1
        now = time.perf_counter()
        self.frame_wall, self.errors = frame.wall, 0
        self.times.append(now)
        self.latency += 0.1 * ((now - frame.wall) * 1000 - self.latency)
        if now >= self.next_fps:
            self.next_fps = now + 5.0
            self.pose.set_fps(self.fps())

    def _no_frame(self):
        """Camera trực tiếp mất hình: người đang nghi ngã vẫn phải được đếm tiếp. File đang tạm dừng thì đồng hồ dừng theo."""
        now, g = time.perf_counter(), self.camera.grabber
        if g and g.live and self.analyzer.people.people and now - self.frame_wall > 0.5:
            with self.lock:
                self._handle(self.analyzer.update(now, [], self.rules, (1, 1)))
                self._finish_clips(now)
                self._describe()

    def _describe(self):
        self.persons = [self.analyzer.describe(p) for p in self.analyzer.people]

    def _new_scene(self):
        """Đổi nguồn, xoay hình hoặc video lặp lại. ByteTrack đánh số lại từ 1 nên phải bỏ cả hồ sơ người."""
        self.epoch = self.camera.epoch
        self.pose.reset()
        self.times, self.next_fps = deque(maxlen=120), time.perf_counter() + 5.0    # tốc độ của nguồn cũ không nói gì về nguồn mới
        with self.lock:
            for no in list(self.open_events):
                self._close_event(no, "doi_nguon")
            self._flush_clips()
            self.analyzer.reset()
            self.ring, self.pending, self.cleared = RingBuffer(), {}, {}
            self._describe()
        if self.camera.grabber is None:
            self.jpeg, self.jpeg_no = None, self.jpeg_no + 1

    # ---------------------------------------------------------------- sự kiện và clip (gọi khi đang giữ self.lock)

    def _handle(self, changes):
        for c in changes:
            if c.new == C.NGHI_NGA:
                logging.info("Người %d: nghi ngã (%s)", c.no, c.reason)
                self.pending[c.no] = PendingClip(self.ring, c.t_fall)
            elif c.new == C.BAO_DONG:
                self._alarm(c)
            elif c.new == C.CANH_BAO_SOM:
                self._add_event(c)
            elif c.old == C.NGHI_NGA:
                logging.info("Người %d: hết nghi ngã (%s)", c.no, c.ended_by)
                self.pending.pop(c.no, None)
            elif c.old == C.BAO_DONG:
                self.cleared[c.no] = c.t, self.open_events.get(c.no)
                self._close_event(c.no, c.ended_by)

    def _alarm(self, c):
        self.red_at = time.perf_counter()
        clip = self.pending.pop(c.no, None)
        ended, old = self.cleared.pop(c.no, (float("-inf"), None))
        event = self.recorder.get(old) if old and c.t - ended < C.COOLDOWN_S else None
        if event:                            # vừa hết báo động lại ngã tiếp: còi vẫn hú, chỉ không ghi thêm clip và dòng nhật ký
            self.open_events[c.no] = old
            self.recorder.update(old, count=event["count"] + 1, ended_at=None, ended_by=None)
        else:
            self.open_events[c.no] = self._add_event(c)
            if clip:
                self.finishing.append((clip, self.open_events[c.no]))
        logging.warning("BÁO ĐỘNG: người %d (%s)", c.no, c.reason)

    def _add_event(self, c):
        red = c.new == C.BAO_DONG
        now = datetime.now().astimezone()
        fell = now - timedelta(seconds=c.t - c.t_fall) if red else None
        g = self.camera.grabber
        return self.recorder.add({
            "schema": 1, "id": f"{fell or now:%Y%m%d-%H%M%S}-P{c.no}", "level": c.new, "reason": c.reason, "person_no": c.no, "count": 1,
            "fall_at": fell.isoformat(timespec="seconds") if red else None, "alarm_at": now.isoformat(timespec="seconds"), "ended_at": None, "ended_by": None,
            "source": g.label if g else "", "metrics": {**c.metrics, "fps_ai": round(self.fps(), 1)},
            "thresholds": {"v_fall": self.rules.v_fall, "immobile_seconds": self.rules.immobile_seconds, "sway_level": self.rules.sway_level},
            "clip": None, "clip_status": "dang_ghi" if red else None})

    def _close_event(self, no, ended_by):
        id = self.open_events.pop(no, None)
        if id:
            self.recorder.update(id, ended_at=stamp(), ended_by=ended_by)

    def _finish_clips(self, t):
        for clip, id in [f for f in self.finishing if t >= f[0].end]:
            self.recorder.clip(id, clip.even(clip.end))
        self.finishing = [f for f in self.finishing if t < f[0].end]

    def _flush_clips(self):
        """Nguồn hình đổi giữa chừng: ghi phần đang có, ngắn hơn 10 giây còn hơn mất."""
        for clip, id in self.finishing:
            self.recorder.clip(id, clip.even(clip.frames[-1][0] if clip.frames else 0.0))
        self.finishing = []

    def _hold_end(self):
        return bool(self.finishing) or time.perf_counter() - self.red_at < C.RED_HOLD_S or any(p["state"] == C.NGHI_NGA for p in self.persons)

    # ---------------------------------------------------------------- còi phía máy, chống ngủ

    def _watch_over(self):
        now = time.perf_counter()
        heard = any(ok and now - at < C.AUDIO_FRESH_S for ok, at in list(self.audio.values()))
        self._set_siren(bool(self.open_events) and self.cfg["siren_on"] and not heard)
        awake = self.camera.grabber is not None and not self.camera.paused
        if awake != self.awake:              # trạng thái này gắn với luồng gọi nó nên phải gọi từ đây
            self.awake = awake
            ctypes.windll.kernel32.SetThreadExecutionState(AWAKE if awake else NORMAL)

        self._remind(now)

    def _remind(self, now):
        """Điện thoại hết pin, rớt Wi-Fi hay ống kính bị che thì phải có tiếng báo, không thì cả nhà tưởng vẫn đang được trông."""
        g, status = self.camera.grabber, self._source_status()
        bad = g is not None and g.live and (status != "dang_chay" or self.ai == "loi") and self.cfg["siren_on"] and not self.ringing
        kind = (status == "qua_toi") if bad else None
        if kind != self.unwatched:
            self.unwatched, self.next_chime = kind, now + C.UNWATCHED_S
        elif bad and now >= self.next_chime:
            self.next_chime = float("inf") if kind else now + C.CHIME_EVERY_S       # tối thì nhắc một lần: có thể cả nhà tắt đèn đi ngủ
            logging.warning("Không giám sát được: %s", status)
            try:
                winsound.PlaySound(str(C.DATA / "chime.wav"), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except RuntimeError:
                logging.exception("Không phát được chuông nhắc")

    def _set_siren(self, on):
        if on != self.ringing:
            self.ringing = on
            try:
                winsound.PlaySound(str(C.DATA / "siren.wav") if on else None, SIREN if on else 0)
            except RuntimeError:
                logging.exception("Không phát được còi phía máy")
