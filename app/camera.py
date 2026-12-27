"""Nguồn hình (mục 5): luồng đọc riêng chỉ giữ một khung mới nhất, tự nối lại, phát file video đúng tốc độ thật."""
import logging
import re
import socket
import threading
import time
from collections import deque
from dataclasses import dataclass
from urllib.parse import urlsplit

import cv2
import numpy as np

from . import config as C

TURN = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
PORT = {"http": 80, "https": 443, "rtsp": 554}


class CameraError(ValueError):
    """Lỗi nguồn hình, lời nhắn viết cho người dùng đọc."""


@dataclass
class Frame:
    seq: int
    epoch: int                               # tăng khi đổi nguồn, xoay hình, video lặp lại: mọi hồ sơ người phải bỏ
    t: float                                 # giây: perf_counter với camera, thời gian của video với file
    wall: float                              # perf_counter lúc nhận khung, để đo độ trễ
    image: np.ndarray


def hide_password(text):
    return re.sub(r"://[^/@\s]*@", "://***@", str(text))


def normalize_url(text):
    """Nhận đường dẫn người dùng dán vào; thiếu phần sau địa chỉ thì thêm /video (IP Webcam và DroidCam đều dùng)."""
    url = str(text).strip()
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname, parts.port
    except ValueError:
        host = None
    if not host or parts.scheme not in PORT:
        raise CameraError("Địa chỉ camera phải có dạng http://192.168.1.5:8080/video hoặc rtsp://...")
    return parts._replace(path="/video").geturl() if parts.scheme != "rtsp" and parts.path in ("", "/") and not parts.query else url


def check_reachable(url):
    parts = urlsplit(url)
    host, port = parts.hostname, parts.port or PORT[parts.scheme]
    try:
        socket.create_connection((host, port), C.TCP_TIMEOUT_S).close()
    except OSError:
        raise CameraError(f"Không thấy điện thoại ở {host}:{port}. Kiểm tra: cùng Wi-Fi, app đã bấm Start server, đúng địa chỉ IP.") from None


def label(source):
    if source["type"] == "usb":
        return f"Webcam số {source['value']}"
    if source["type"] == "file":
        return source["value"]
    parts = urlsplit(source["value"])
    return f"{ {8080: 'IP Webcam', 4747: 'DroidCam'}.get(parts.port, 'Camera') } {parts.hostname}"


def open_source(source):
    kind, value = source["type"], source["value"]
    if kind == "url":
        check_reachable(value)
        # Hai thời hạn phải truyền ngay ở đây, đặt bằng cap.set() sau khi mở là vô tác dụng: rớt Wi-Fi thì read() treo 30 giây.
        cap = cv2.VideoCapture(value, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, C.OPEN_TIMEOUT_MS, cv2.CAP_PROP_READ_TIMEOUT_MSEC, C.READ_TIMEOUT_MS])
        error = "Thấy điện thoại nhưng không nhận được hình. Kiểm tra lại đường dẫn và app trên điện thoại."
    elif kind == "usb":
        cap = cv2.VideoCapture(value, cv2.CAP_DSHOW)
        for prop, v in ((cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG")), (cv2.CAP_PROP_FRAME_WIDTH, 1280), (cv2.CAP_PROP_FRAME_HEIGHT, 720)):
            cap.set(prop, v)
        error = f"Không mở được webcam số {value}. Kiểm tra dây cắm, hoặc tắt phần mềm khác đang dùng webcam."
    else:
        cap = cv2.VideoCapture(str(C.VIDEOS / value), cv2.CAP_FFMPEG)
        error = f"Không đọc được file video {value}."
    if not cap.isOpened():
        cap.release()
        raise CameraError(error)
    return cap


class CameraGrabberThread(threading.Thread):
    """Đọc một nguồn cho tới khi bị thay. Khung mới đè khung cũ nên hình không bao giờ dồn lại thành độ trễ."""

    def __init__(self, camera, source, wait_for=None):
        super().__init__(daemon=True, name="camera")
        self.camera, self.source, self.wait_for = camera, source, wait_for
        self.live, self.label = source["type"] != "file", label(source)
        self.stopped = threading.Event()
        self.status, self.message, self.tries = "dang_mo", "", 0
        self.last = self.changed = self.bright = time.perf_counter()
        self.times = deque(maxlen=120)

    def state(self):
        if not self.live and self.camera.paused:
            return "tam_dung"
        now = time.perf_counter()
        if self.status == "dang_chay" and self.live and (now - self.last > C.LOST_AFTER_S or now - self.changed > C.FROZEN_AFTER_S):
            return "mat_tin_hieu"
        return self.status

    def dark(self):
        return self.live and time.perf_counter() - self.bright > C.DARK_AFTER_S

    def fps(self):
        now = time.perf_counter()
        return sum(now - t <= 2.0 for t in list(self.times)) / 2.0

    def run(self):
        if self.wait_for:                    # cùng một webcam: luồng cũ phải nhả ra thì mới mở lại được
            self.wait_for.join(6.0)
        while not self.stopped.is_set():
            cap = None
            try:
                cap = open_source(self.source)
                if self.live:
                    self._read_live(cap)
                else:
                    self._play_file(cap)
                    continue
            except (CameraError, cv2.error) as e:
                self.message = str(e)
            finally:
                if cap is not None:
                    cap.release()
            if self.stopped.is_set():
                break
            self.status, self.tries = "dang_noi_lai", self.tries + 1
            if self.tries == 1 or self.tries % 30 == 0:
                logging.warning("%s: %s Đang kết nối lại (lần %d).", self.label, self.message, self.tries)
            self.stopped.wait(C.RETRY_S)

    def _read_live(self, cap):
        before, self.bright = None, time.perf_counter()
        while not self.stopped.is_set():
            ok, image = cap.read()
            if not ok:
                raise CameraError("Camera ngừng gửi hình.")
            now = time.perf_counter()
            sample = image[::32, ::32]
            dark = np.percentile(sample, 95) < C.DARK_LEVEL
            if dark or before is None or sample.shape != before.shape or (sample != before).any():
                before, self.changed = sample.copy(), now        # ống kính bị che kín cho các khung đen y hệt nhau: đó là tối, không phải đứng hình
            if not dark:
                self.bright = now
            self._emit(image, now)

    def _play_file(self, cap):
        """Phát một lượt theo dấu thời gian của video."""
        fps = cap.get(cv2.CAP_PROP_FPS)
        step = 1 / fps if 1 <= fps <= 240 else 1 / 25
        t, pos, image, base = 0.0, None, None, time.perf_counter()
        while not self.stopped.is_set():
            base += self._sit_out_pause()
            ok, new = cap.read()
            if not ok:
                break
            image, old, pos = new, pos, cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if old is not None:
                t += pos - old if 0 < pos - old <= 5 else step       # dấu thời gian hỏng thì đi theo FPS
            ahead = base + t - time.perf_counter()
            if ahead > 0:
                self.stopped.wait(ahead)
            elif ahead < -0.5:               # máy vừa ngủ dậy hoặc giải mã không kịp: chậm lại chứ không tua vội
                base -= ahead
            self._emit(image, t)
        if image is None:
            raise CameraError(f"File video {self.source['value']} không có hình nào đọc được.")
        # Clip ngã thường hết trước khi đếm xong: giữ khung cuối, đồng hồ vẫn chạy.
        base = time.perf_counter()
        while not self.stopped.wait(1 / C.CLIP_FPS):
            base += self._sit_out_pause()
            held = time.perf_counter() - base
            if held > C.HOLD_END_S or (held > 1.0 and not self.camera.hold_end()):
                break
            self._emit(image, t + held)
        if not self.camera.loop:
            self.camera.paused = True
        self._sit_out_pause()
        if not self.stopped.is_set():
            self.camera.next_epoch()

    def _sit_out_pause(self):
        start = time.perf_counter()
        while self.camera.paused and not self.stopped.wait(0.05):
            pass
        return time.perf_counter() - start

    def _emit(self, image, t):
        turn = TURN.get(self.camera.rotate)
        if turn is not None:
            image = cv2.rotate(image, turn)
        h, w = image.shape[:2]
        if max(h, w) > C.MAX_SIDE:
            k = C.MAX_SIDE / max(h, w)
            image = cv2.resize(image, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
        self.last = time.perf_counter()
        self.times.append(self.last)
        self.status, self.message, self.tries = "dang_chay", "", 0
        self.camera.put(self, image, t, self.last)


class Camera:
    """Nguồn đang dùng, và ô chứa đúng một khung hình mới nhất."""

    def __init__(self, hold_end=lambda: False):
        self._new = threading.Condition()
        self._change = threading.Lock()      # hai lệnh đổi nguồn cùng lúc phải xếp hàng
        self._frame, self._seq = None, 0
        self.epoch, self.grabber = 0, None
        self.rotate, self.paused, self.loop, self.hold_end = 0, False, True, hold_end

    def start(self, source):
        with self._change:
            old = self._stop()
            same = old and source["type"] == "usb" and old.source["type"] == "usb" and old.source["value"] == source["value"]
            self.rotate, self.paused = source["rotate"], False
            self.grabber = CameraGrabberThread(self, source, old if same else None)
            self.grabber.start()

    def stop(self, wait=0.0):
        """`wait`: số giây tối đa đợi luồng đọc nhả webcam hoặc file ra."""
        with self._change:
            old = self._stop()
        if old and wait:
            old.join(wait)

    def _stop(self):
        old, self.grabber = self.grabber, None
        if old:
            old.stopped.set()
        self.next_epoch()
        return old

    def set_rotate(self, rotate):
        if rotate != self.rotate:
            self.rotate = rotate
            self.next_epoch()

    def next_epoch(self):
        with self._new:
            self.epoch, self._frame = self.epoch + 1, None

    def put(self, grabber, image, t, wall):
        with self._new:
            if grabber is self.grabber:      # luồng cũ còn kẹt trong read() không được chen hình vào nguồn mới
                self._seq += 1
                self._frame = Frame(self._seq, self.epoch, t, wall, image)
                self._new.notify_all()

    def get(self, after, timeout):
        """Khung mới hơn `after`, hoặc None nếu hết giờ chờ."""
        with self._new:
            self._new.wait_for(lambda: self._frame and self._frame.seq > after, timeout)
            return self._frame if self._frame and self._frame.seq > after else None


def scan_cameras(busy=None):
    """Dò webcam số 0 đến 5. Webcam đang dùng thì không mở lại (Windows chỉ cho một nơi dùng)."""
    found = []

    def probe(index):
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        ok, image = cap.read() if cap.isOpened() else (False, None)
        cap.release()
        if ok:
            found.append({"index": index, "width": image.shape[1], "height": image.shape[0]})

    for index in range(6):
        if index != busy:
            worker = threading.Thread(target=probe, args=(index,), daemon=True)
            worker.start()
            worker.join(3.0)                 # driver treo thì bỏ qua số này
    return sorted(found, key=lambda c: c["index"])
