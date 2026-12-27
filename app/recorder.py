"""Bằng chứng (mục 8): bộ đệm JPEG trên RAM, clip 10 giây quanh lúc ngã, nhật ký mỗi sự kiện một file JSON."""
import json
import logging
import os
import queue
import shutil
import subprocess
import threading
from bisect import bisect_right
from collections import deque
from copy import deepcopy
from datetime import datetime

import imageio_ffmpeg

from . import config as C

ENCODE = ("-an", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_range=tv,format=yuv420p", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "26",
          "-color_range", "tv", "-movflags", "+faststart", "-f", "mp4")


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class RingBuffer:
    """20 giây JPEG gần nhất ở 15 hình/giây, khoảng 26 MB."""

    def __init__(self):
        self.frames, self.due = deque(), float("-inf")

    def add(self, t, jpeg):
        if t < self.due:
            return False
        self.due = max(self.due + 1 / C.CLIP_FPS, t)
        self.frames.append((t, jpeg))
        while self.frames[0][0] < t - C.RING_S:
            self.frames.popleft()
        return True


class PendingClip:
    """Các khung quanh lúc ngã, gom sẵn từ khi mới nghi ngã: chờ tới lúc báo đỏ mới gom thì cú ngã có thể đã trôi khỏi bộ đệm."""

    def __init__(self, ring, t_fall):
        self.start, self.end = t_fall - C.CLIP_BEFORE, t_fall + C.CLIP_AFTER
        self.frames = [f for f in ring.frames if self.start <= f[0] <= self.end]

    def add(self, t, jpeg):
        if self.start <= t <= self.end:
            self.frames.append((t, jpeg))

    def even(self, until):
        """Lấy mẫu lại về đúng 15 hình/giây: mỗi nhịp lấy khung gần nhất trước đó, để clip không bị tua nhanh hay chậm."""
        if not self.frames:
            return []
        times = [t for t, _ in self.frames]
        count = max(1, round((min(until, self.end) - times[0]) * C.CLIP_FPS))
        return [self.frames[bisect_right(times, times[0] + k / C.CLIP_FPS + 1e-6) - 1][1] for k in range(count)]


def write_mp4(path, jpegs):
    """H.264 qua ffmpeg. cv2.VideoWriter ghi được mp4v nhưng Chrome và Edge không phát."""
    part = path.with_suffix(".mp4.part")
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "mjpeg", "-framerate", str(C.CLIP_FPS), "-i", "pipe:0", *ENCODE, str(part)]
    # Không hạ mức ưu tiên: khi AI chạy bằng CPU thì CPU luôn kín, ffmpeg ưu tiên thấp không được chạy và mất clip. Hai luồng là đủ nhẹ.
    done = subprocess.run(command, input=b"".join(jpegs), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode:
        part.unlink(missing_ok=True)
        raise RuntimeError(done.stderr.decode(errors="replace").strip()[-500:])
    os.replace(part, path)


class ClipWriterThread(threading.Thread):
    """Giữ nhật ký trong bộ nhớ, mọi việc đụng ổ đĩa làm ở luồng này."""

    def __init__(self, folder=C.ALERTS, max_gb=lambda: 2.0):
        super().__init__(daemon=True, name="clip")
        self.folder, self.max_gb = folder, max_gb
        self.jobs, self.lock = queue.Queue(), threading.Lock()
        self.events, self.rev, self.disk_full = {}, 0, False
        folder.mkdir(parents=True, exist_ok=True)
        for part in folder.glob("*.part"):
            part.unlink()
        for path in sorted(folder.glob("*.json")):
            try:
                event = json.loads(path.read_text(encoding="utf-8"))
                assert event["id"] == path.stem and event["level"] and event["alarm_at"]
            except (OSError, ValueError, KeyError, TypeError, AssertionError):
                logging.warning("Bỏ qua file nhật ký hỏng %s", path.name)
                continue
            self.events[event["id"]] = event
            if event["level"] == C.BAO_DONG and not event.get("ended_at"):       # lần trước chương trình tắt giữa lúc báo động
                self.update(event["id"], ended_at=stamp(), ended_by="tat_may")
            if event.get("clip_status") == "dang_ghi":
                self.update(event["id"], clip_status="san_sang" if (folder / event["clip"]).exists() else "loi")

    # --- gọi từ luồng khác, không đụng ổ đĩa
    def add(self, event):
        with self.lock:
            base, n = event["id"], 1
            while event["id"] in self.events:
                n += 1
                event["id"] = f"{base}-{n}"
            if event["level"] == C.BAO_DONG:
                event["clip"] = event["id"] + ".mp4"
            self.events[event["id"]] = event
        self.update(event["id"])
        return event["id"]

    def update(self, id, **changes):
        with self.lock:
            if id in self.events:
                self.events[id].update(changes)
                self.rev += 1
                self.jobs.put(("json", id, None))

    def clip(self, id, jpegs):
        self.jobs.put(("clip", id, jpegs))

    def latest(self, limit):
        with self.lock:
            return deepcopy(sorted(self.events.values(), key=lambda e: (e["alarm_at"], e["id"]), reverse=True)[:limit])

    def get(self, id):
        with self.lock:
            return deepcopy(self.events.get(id))

    def close(self):
        self.jobs.put(None)
        self.join(15)

    # --- luồng ghi
    def run(self):
        while (job := self.jobs.get()) is not None:
            kind, id, jpegs = job
            try:
                if kind == "json":
                    self._write_json(id)
                else:
                    self._write_clip(id, jpegs)
            except Exception:
                logging.exception("Không ghi được %s của sự kiện %s", kind, id)
                if kind == "clip":
                    self.update(id, clip_status="loi")

    def _write_json(self, id):
        event = self.get(id)
        if event:
            tmp = self.folder / f"{id}.json.part"
            tmp.write_text(json.dumps(event, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
            os.replace(tmp, self.folder / f"{id}.json")

    def _write_clip(self, id, jpegs):
        self.disk_full = shutil.disk_usage(self.folder).free < C.MIN_FREE_GB * 1e9
        if self.disk_full:
            raise RuntimeError("ổ đĩa sắp đầy, ngừng ghi clip")
        write_mp4(self.folder / f"{id}.mp4", jpegs)
        self.update(id, clip_status="san_sang")
        self._make_room(keep=id)

    def _make_room(self, keep):
        """Quá dung lượng thì bỏ sự kiện cũ nhất. Chỉ xóa file của chính phần mềm, không đụng file người dùng tự chép vào."""
        with self.lock:
            old = sorted(e["id"] for e in self.events.values() if e["id"] != keep and (e["level"] != C.BAO_DONG or e["ended_at"]))
        size = {id: sum(p.stat().st_size for p in self._files(id) if p.exists()) for id in (*old, keep)}
        total = sum(size.values())
        for id in old:
            if total <= self.max_gb() * 1e9:
                break
            for p in self._files(id):
                p.unlink(missing_ok=True)
            with self.lock:
                self.events.pop(id, None)
                self.rev += 1
            total -= size[id]

    def _files(self, id):
        return self.folder / f"{id}.json", self.folder / f"{id}.mp4"
