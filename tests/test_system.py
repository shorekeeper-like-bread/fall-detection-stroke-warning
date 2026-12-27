"""Test hệ thống: chạy thật máy chủ, luồng AI, camera và ffmpeg; chỉ thay YOLO bằng người mô phỏng và chặn tiếng còi."""
import http.client
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

TEMP = tempfile.TemporaryDirectory(prefix="te_nga_", ignore_cleanup_errors=True)          # tự xóa khi test xong
os.environ["TE_NGA_HOME"] = TEMP.name        # phải đặt trước khi nạp app, để không đụng dữ liệu thật

import cv2
import imageio_ffmpeg
import numpy as np
import uvicorn
import websockets.sync.client

from app import camera, config as C, pipeline
from app.main import create_app
from tests import synth

for folder in (C.DATA, C.VIDEOS, C.ALERTS):
    folder.mkdir(parents=True, exist_ok=True)
FPS = 25


def person_at(seed=3, name="nga_khuyu_goi"):
    """Chuỗi (thời gian, phát hiện) của một động tác, ngã ở giây T_PRE."""
    return synth.action(name, seed, fps=(FPS, FPS + 0.01))


def make_video(path, seconds, fps=FPS, size=(640, 360)):
    """Mỗi khung mang số thứ tự ở dạng mã vạch, để pose giả biết đang ở giây nào và test biết clip chứa đoạn nào."""
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for n in range(int(seconds * fps)):
        out.write(barcode(n, size))
    out.release()


def barcode(n, size=(640, 360)):
    image = np.full((size[1], size[0], 3), 60, np.uint8)
    for bit in range(12):
        image[-40:, bit * 40:bit * 40 + 40] = 230 if n >> bit & 1 else 20
    return image


def read_barcode(image):
    h, w = image.shape[:2]
    row, k = image[int(h * 0.95)].mean(axis=1), w / 16
    return sum((row[int((bit + 0.5) * k)] > 125) << bit for bit in range(12))


class FakePose:
    """Đọc số khung trên hình rồi trả về khung xương mô phỏng của đúng lúc đó."""
    device, device_name, model_name = "giả", "Pose giả", "synth"

    def __init__(self, frames, size=(640, 360)):
        self.frames, self.k, self.resets, self.fail = frames, size[0] / synth.W, 0, 0

    def track(self, image):
        if self.fail:
            self.fail -= 1
            raise RuntimeError("lỗi giả để thử")
        n = read_barcode(image)
        found = self.frames[n][1] if n < len(self.frames) else []
        return [type(d)(d.track_id, d.box * self.k, d.kpts * (self.k, self.k, 1)) for d in found]

    def reset(self):
        self.resets += 1

    def set_fps(self, fps):
        pass


class Phone:
    """Điện thoại giả phát MJPEG. `silent` = im lặng nhưng giữ kết nối, giống hệt lúc rớt Wi-Fi."""

    def __init__(self):
        self.silent, self.black, self.n = False, False, 0
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(client,), daemon=True).start()

    def _serve(self, client):
        try:
            client.settimeout(5)
            client.recv(4096)
            while self.silent:
                time.sleep(0.05)
            client.sendall(b"HTTP/1.0 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=frame\r\n\r\n")
            while True:
                if not self.silent:
                    self.n += not self.black         # khung đen thì y hệt nhau
                    jpeg = cv2.imencode(".jpg", barcode(self.n % 4096) // (20 if self.black else 1))[1].tobytes()
                    client.sendall(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n" % (len(jpeg), jpeg))
                time.sleep(1 / FPS)
        except OSError:
            client.close()


def wait(check, seconds, step=0.05):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        if value := check():
            return value
        time.sleep(step)
    return check()


class System(unittest.TestCase):
    frames = person_at()

    def setUp(self):
        self.sounds = []
        sound = patch.object(pipeline.winsound, "PlaySound", lambda name, flags: self.sounds.append(bool(name)))
        sound.start()
        self.addCleanup(sound.stop)
        for f in (*C.ALERTS.iterdir(), *C.VIDEOS.iterdir(), C.DATA / "config.json"):
            f.unlink(missing_ok=True)
        self.store = C.ConfigStore()
        self.pose = FakePose(self.frames)
        self.pipe = pipeline.InferenceThread(self.store, lambda: self.pose)
        self.server = uvicorn.Server(uvicorn.Config(create_app(self.pipe), host="127.0.0.1", port=0, log_level="error", timeout_graceful_shutdown=1))
        thread = threading.Thread(target=self.server.run, daemon=True)
        thread.start()
        self.pipe.start()

        def stop():
            self.server.should_exit = True
            thread.join(5)
            self.pipe.close()
        self.addCleanup(stop)
        self.assertTrue(wait(lambda: self.server.started and self.pipe.alive(), 10))
        self.port = self.server.servers[0].sockets[0].getsockname()[1]

    def call(self, method, path, body=None, raw=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
        c.request(method, path, raw if raw is not None else json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        data = r.read()
        c.close()
        return SimpleNamespace(status=r.status, headers=r.headers, data=data, json=json.loads(data) if "json" in r.headers.get("Content-Type", "") else None)

    def play(self, seconds, loop=False):
        make_video(C.VIDEOS / "thu.mp4", seconds)
        self.assertEqual(self.call("POST", "/api/playback", {"loop": loop}).status, 200)
        self.assertEqual(self.call("POST", "/api/source", {"type": "file", "value": "thu.mp4"}).status, 200)

    def overall(self):
        return self.pipe.snapshot()["overall"]

    def test_fall_alarm_clip_and_ack(self):
        self.play(26)
        self.assertTrue(wait(lambda: self.overall() == C.NGHI_NGA, 8), "không nghi ngã")
        self.assertTrue(wait(lambda: self.overall() == C.BAO_DONG, 8), "không báo động")
        self.assertTrue(wait(lambda: True in self.sounds, 2), "không có trang web nào mở mà máy không tự hú")
        event = wait(lambda: next((e for e in self.call("GET", "/api/events").json if e["clip_status"] == "san_sang"), None), 15)
        self.assertTrue(event, "không có clip")
        self.assertIsNone(event["ended_at"])
        self.assertEqual(json.loads((C.ALERTS / f"{event['id']}.json").read_text(encoding="utf-8"))["id"], event["id"])

        reply = self.call("GET", f"/api/events/{event['id']}/clip")
        self.assertEqual((reply.status, reply.headers["Content-Type"]), (200, "video/mp4"))
        self.assertEqual(self.call("GET", f"/api/events/{event['id']}/clip", Range="bytes=0-99").status, 206)      # không có cái này thì không tua được
        order = []
        at = 0
        while at < len(reply.data):
            size, kind = struct.unpack(">I4s", reply.data[at:at + 8])
            order.append(kind)
            at += size
        self.assertLess(order.index(b"moov"), order.index(b"mdat"))
        path = C.ALERTS / event["clip"]
        info = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(path)], capture_output=True).stderr.decode(errors="replace")
        self.assertIn("Video: h264", info)
        self.assertIn("yuv420p", info)
        clip = cv2.VideoCapture(str(path))
        shown = []
        while (got := clip.read())[0]:
            shown.append(read_barcode(got[1]))
        length = len(shown) / clip.get(cv2.CAP_PROP_FPS)
        clip.release()
        self.assertTrue(shown[0] / FPS < synth.T_PRE < shown[-1] / FPS, f"clip chỉ có giây {shown[0] / FPS} đến {shown[-1] / FPS}")
        # Người ngã ở giây 3 nên trước đó chỉ có 3 giây hình chứ không đủ 5.
        self.assertTrue(8.0 <= length <= 10.3, f"clip dài {length:.1f} giây")

        self.assertEqual(self.call("POST", f"/api/persons/{event['person_no']}/ack").status, 200)
        self.assertNotEqual(self.overall(), C.BAO_DONG)
        time.sleep(1.5)                      # vẫn nằm đó: không được báo lại, cũng không sinh thêm cảnh báo khác
        self.assertEqual(self.overall(), C.BINH_THUONG)
        self.assertTrue(wait(lambda: self.sounds and not self.sounds[-1], 2), "còi máy không tắt")
        self.assertEqual(self.call("GET", "/api/events").json[0]["ended_by"], "nguoi_dung")
        self.assertEqual(self.call("POST", f"/api/persons/{event['person_no']}/ack").status, 404)

    def test_short_fall_video_still_alarms(self):
        """Clip ngã trong các bộ dữ liệu thường hết ngay sau cú ngã."""
        self.play(synth.T_PRE + 1.6)
        self.assertTrue(wait(lambda: self.overall() == C.BAO_DONG, 15))

    def test_loop_forgets_and_closes(self):
        self.play(8, loop=True)
        self.assertTrue(wait(lambda: self.overall() == C.BAO_DONG, 12))
        epoch = self.pipe.epoch
        self.assertTrue(wait(lambda: self.pipe.epoch > epoch, 25), "video không lặp lại")
        event = wait(lambda: next((e for e in self.call("GET", "/api/events").json if e["ended_by"] == "doi_nguon"), None), 3)
        self.assertTrue(event)
        self.assertTrue(wait(lambda: self.pipe.snapshot()["overall"] == C.BINH_THUONG, 3))

    def test_pause_stops_the_clock(self):
        self.play(14)
        self.assertTrue(wait(lambda: self.overall() == C.NGHI_NGA, 8))
        self.call("POST", "/api/playback", {"paused": True})
        time.sleep(5)
        s = self.pipe.snapshot()
        self.assertEqual((s["source"]["status"], s["persons"][0]["state"]), ("tam_dung", C.NGHI_NGA))
        self.call("POST", "/api/playback", {"paused": False})
        self.assertTrue(wait(lambda: self.overall() == C.BAO_DONG, 8))

    def test_phone_goes_silent_and_returns(self):
        phone = Phone()
        self.addCleanup(phone.server.close)
        self.assertEqual(self.call("POST", "/api/source", {"type": "url", "value": f"http://127.0.0.1:{phone.port}"}).status, 200)
        self.assertTrue(wait(lambda: self.pipe.snapshot()["source"]["status"] == "dang_chay", 10))
        time.sleep(1.5)
        phone.silent, start = True, time.perf_counter()
        self.assertTrue(wait(lambda: self.overall() == C.KHONG_GIAM_SAT, 6))
        lost = time.perf_counter() - start
        time.sleep(20 - lost)
        self.assertEqual(self.overall(), C.KHONG_GIAM_SAT)
        phone.silent, start = False, time.perf_counter()
        self.assertTrue(wait(lambda: self.pipe.snapshot()["source"]["status"] == "dang_chay", 15))
        back = time.perf_counter() - start
        print(f"\n  mất hình báo sau {lost:.1f} s, có lại sau {back:.1f} s", flush=True)
        self.assertLess(lost, 2.0)
        self.assertLess(back, 8.0)

    def test_unwatched_camera_chimes(self):
        """Mất hình: nhắc đi nhắc lại. Hình tối đen: xám và nhắc đúng một lần. Có hình lại hoặc bấm Ngừng camera: im."""
        phone = Phone()
        self.addCleanup(phone.server.close)
        status = lambda: self.pipe.snapshot()["source"]["status"]
        self.pose.frames = []                # còn thấy người thì hình chưa phải là quá tối
        with patch.object(C, "UNWATCHED_S", 1.0), patch.object(C, "CHIME_EVERY_S", 1.0), patch.object(C, "DARK_AFTER_S", 2.0), patch.object(C, "FROZEN_AFTER_S", 1.0):
            self.call("POST", "/api/source", {"type": "url", "value": f"http://127.0.0.1:{phone.port}"})
            self.assertTrue(wait(lambda: status() == "dang_chay", 10))
            time.sleep(2.5)
            self.assertEqual(self.sounds, [])
            phone.black = True
            self.assertTrue(wait(lambda: status() == "qua_toi", 5))
            self.assertEqual(self.overall(), C.KHONG_GIAM_SAT)
            time.sleep(3.5)
            self.assertEqual(self.sounds, [True])
            phone.black = False
            self.assertTrue(wait(lambda: status() == "dang_chay", 5))
            phone.silent = True
            self.assertTrue(wait(lambda: len(self.sounds) >= 3, 12))
            self.call("POST", "/api/source/stop")
            time.sleep(0.5)
            n = len(self.sounds)
            time.sleep(2.5)
            self.assertEqual(len(self.sounds), n)

    def test_ai_errors_do_not_kill_monitoring(self):
        self.play(14, loop=True)
        self.assertTrue(wait(lambda: self.pipe.jpeg_no > 5, 8))
        with self.assertLogs(level="ERROR"):
            self.pose.fail = C.MAX_ERRORS + 2
            self.assertTrue(wait(lambda: self.pose.fail == 0, 10))
        n = self.pipe.jpeg_no
        self.assertTrue(wait(lambda: self.pipe.jpeg_no > n + 5 and self.pipe.alive(), 8))

    def test_telemetry_and_page_siren(self):
        self.play(14)
        with websockets.sync.client.connect(f"ws://127.0.0.1:{self.port}/ws/telemetry", origin=f"http://127.0.0.1:{self.port}") as ws:
            end, seen = time.perf_counter() + 12, []
            while time.perf_counter() < end and "BAO_DONG" not in seen:
                message = json.loads(ws.recv(), parse_constant=lambda x: self.fail(f"có {x} trong JSON"))
                seen.append(message["overall"])
                ws.send(json.dumps({"audio": True}))
            self.assertIn("BAO_DONG", seen)
            time.sleep(0.5)
            self.assertNotIn(True, self.sounds, "trang web kêu được rồi mà máy vẫn hú chồng lên")
        self.assertTrue(wait(lambda: True in self.sounds, 8), "trang web đóng giữa lúc báo động mà máy không hú thay")

    def test_video_feed(self):
        self.play(14, loop=True)
        self.assertTrue(wait(lambda: self.pipe.jpeg, 8))
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/video_feed")
        r = c.getresponse()
        data = b""
        cpu, start = time.process_time(), time.perf_counter()
        while time.perf_counter() - start < 3:
            data += r.read(4096)
        cpu = (time.process_time() - cpu) / 3
        self.assertLess(cpu, 0.6, "có người xem hình là ngốn gần trọn một nhân CPU, AI sẽ bị chậm theo")
        self.assertGreater(self.pipe.fps(), 0.8 * FPS)
        c.close()
        r.close()
        self.assertTrue(wait(lambda: not self.server.server_state.tasks, 5), "người xem đã đóng trang mà luồng hình vẫn chạy")
        self.assertIn("multipart/x-mixed-replace", r.headers["Content-Type"])
        first = data.split(b"\r\n\r\n", 1)[1].split(b"\r\n--frame")[0]
        self.assertIsNotNone(cv2.imdecode(np.frombuffer(first, np.uint8), 1))
        self.assertGreater(data.count(b"--frame"), 3)

    def test_other_websites_are_blocked(self):
        self.assertEqual(self.call("POST", "/api/config/reset", Origin="http://xau.example").status, 403)
        self.assertEqual(self.call("GET", "/api/config", Host="xau.example").status, 403)
        self.assertEqual(self.call("GET", "/api/video_feed", Sec_Fetch_Site="cross-site").status, 403)
        with self.assertRaises(websockets.exceptions.InvalidStatus):
            websockets.sync.client.connect(f"ws://127.0.0.1:{self.port}/ws/telemetry", origin="http://xau.example")
        self.assertEqual(self.call("GET", "/", Sec_Fetch_Site="cross-site").status, 200)       # bấm đường dẫn từ nơi khác vẫn mở được trang

    def test_config_and_bad_input(self):
        self.assertEqual(self.call("PATCH", "/api/config", {"v_fall": 2.5}).json["v_fall"], 2.5)
        for body in ({"v_fall": 99}, {"v_fall": "x"}, {"model_gpu": "a.pt"}, {"zones": [{"kind": "nghi", "points": [[0, 0]]}]}, [1]):
            reply = self.call("PATCH", "/api/config", body)
            self.assertEqual(reply.status, 400, body)
            self.assertTrue(reply.json["loi"])
        self.assertEqual(self.call("POST", "/api/config/reset").json["v_fall"], 1.8)
        for body in ({"type": "file", "value": "../data/config.json"}, {"type": "usb", "value": 77}, {"type": "url", "value": "file:///C:/x"},
                     {"type": "url", "value": "http://127.0.0.1:9/video"}, {}):
            self.assertEqual(self.call("POST", "/api/source", body).status, 400, body)
        self.assertEqual(self.call("GET", "/api/events/..%5C..%5Cdata%5Cconfig/clip").status, 404)
        self.assertEqual(self.call("GET", "/khong-co").status, 404)

    def test_upload(self):
        self.assertEqual(self.call("PUT", "/api/videos/nga%20th%E1%BB%AD.mp4", raw=b"abc").json, {"name": "nga thử.mp4"})
        self.assertEqual(self.call("PUT", "/api/videos/nga%20th%E1%BB%AD.mp4", raw=b"def").json, {"name": "nga thử (2).mp4"})
        self.assertEqual(self.call("GET", "/api/videos").json, ["nga thử (2).mp4", "nga thử.mp4"])
        self.assertEqual(self.call("PUT", "/api/videos/x.exe", raw=b"abc").status, 400)
        self.assertEqual(self.call("PUT", "/api/videos/x.mp4", raw=b"").status, 400)
        with patch.object(C, "MAX_UPLOAD", 10):
            self.assertEqual(self.call("PUT", "/api/videos/to.mp4", raw=b"x" * 50).status, 413)
        self.assertFalse(list(C.VIDEOS.glob("*.part")))

    def test_password_is_hidden(self):
        self.store.patch({"source": {"type": "url", "value": "rtsp://a:bimat@10.0.0.1:554/x", "rotate": 0}})
        self.assertNotIn("bimat", self.call("GET", "/api/config").data.decode())


class Launcher(unittest.TestCase):
    def test_native_crash_restarts_but_plain_error_stops(self):
        with tempfile.TemporaryDirectory(prefix="te_nga_bat_") as d:
            root = C.Path(d)
            subprocess.run([sys.executable, "-m", "venv", "--without-pip", root / ".venv"], check=True)
            (root / "data").mkdir()
            (root / "data" / "setup_ok.json").write_text("{}")
            (root / "app").mkdir()
            (root / "app" / "main.py").write_text("import os, sys\nopen('runs', 'a').write(' '.join(sys.argv[1:]) + ';')\n"
                                                  "os._exit([-1073741819, int(open('last').read())][open('runs').read().count(';') > 1])")
            shutil.copy(C.ROOT / "run.bat", root)
            for last in (0, 1):
                (root / "last").write_text(str(last))
                (root / "runs").unlink(missing_ok=True)
                done = subprocess.run(["cmd", "/c", str(root / "run.bat"), "--port", "8123"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
                self.assertEqual((done.returncode, (root / "runs").read_text()), (last, "--port 8123;--port 8123 --no-browser;"))


class CameraParts(unittest.TestCase):
    def test_urls(self):
        self.assertEqual(camera.normalize_url(" http://192.168.1.5:8080 "), "http://192.168.1.5:8080/video")
        self.assertEqual(camera.normalize_url("rtsp://u:p@1.2.3.4/live"), "rtsp://u:p@1.2.3.4/live")
        for bad in ("192.168.1.5", "ftp://a/b", "http://", "http://a:99999/"):
            with self.assertRaises(ValueError):
                camera.normalize_url(bad)

    def test_scan_survives_stuck_driver(self):
        """Không mở webcam thật: số 0 có hình, số 1 không có, số 2 treo."""
        class Cap:
            def __init__(self, index, _):
                self.index = index

            def isOpened(self):
                return self.index in (0, 2)

            def read(self):
                time.sleep(8 if self.index == 2 else 0)
                return True, np.zeros((720, 1280, 3), np.uint8)

            def release(self):
                pass
        with patch.object(camera.cv2, "VideoCapture", Cap):
            self.assertEqual(camera.scan_cameras(), [{"index": 0, "width": 1280, "height": 720}])
            self.assertEqual(camera.scan_cameras(busy=0), [])


if __name__ == "__main__":
    unittest.main()
