"""YOLO-Pose và ByteTrack (mục 6). Chỉ luồng AI được gọi vào đây."""
import logging
import time

import numpy as np

from . import config as C
from .people import Detection


class PoseEngine:
    def __init__(self, model_gpu="yolo11s-pose.pt", model_cpu="auto", force_cpu=False):
        import torch                         # nạp ở đây vì mất vài giây; trang web phải mở được trước đó

        gpu = torch.cuda.is_available() and not force_cpu
        self.device = "cuda:0" if gpu else "cpu"
        self.device_name = torch.cuda.get_device_name(0).removeprefix("NVIDIA GeForce ") if gpu else "CPU"
        self.options = dict(device=self.device, quantize=16 if gpu else 32, imgsz=C.IMG_GPU if gpu else C.IMG_CPU)
        self._load(model_gpu if gpu else "yolo11s-pose.pt" if model_cpu == "auto" else model_cpu)
        if not gpu and model_cpu == "auto" and self._speed() < C.CPU_MIN_FPS:
            self._load("yolo11n-pose.pt")
        logging.info("AI chạy bằng %s, mô hình %s", self.device_name, self.model_name)

    def _load(self, name):
        from ultralytics import YOLO

        path = C.MODELS / name
        if not path.exists():
            raise FileNotFoundError(f"Thiếu file mô hình models\\{name}. Hãy bấm đúp setup.bat để tải lại.")
        self.model, self.model_name = YOLO(path), name
        for _ in range(3):                   # lần gọi đầu mất 1 đến 3,5 giây, để nó xảy ra trước khi có hình
            self.track(np.zeros((720, 1280, 3), np.uint8))
        self.reset()

    def _speed(self):
        blank, start = np.zeros((720, 1280, 3), np.uint8), time.perf_counter()
        for _ in range(10):
            self.track(blank)
        return 10 / (time.perf_counter() - start)

    def track(self, image):
        # conf thấp là cố ý: ByteTrack dùng cả khung người điểm thấp để nối người lúc đang ngã.
        r = self.model.track(image, persist=True, tracker="bytetrack.yaml", classes=[0], conf=0.1, max_det=10, verbose=False, **self.options)[0]
        if r.boxes.id is None:
            return []
        boxes, kpts = r.boxes.xyxy.cpu().numpy(), r.keypoints.data.cpu().numpy()
        return [Detection(i, box, k) for i, box, k in zip(r.boxes.id.int().tolist(), boxes, kpts)]

    def reset(self):
        for tracker in self.model.predictor.trackers:
            tracker.reset()

    def set_fps(self, fps):
        """ByteTrack nhớ người vừa mất theo số khung hình; đổi ra 2 giây theo tốc độ thật."""
        self.model.predictor.trackers[0].max_frames_lost = max(10, round(2.0 * fps))
