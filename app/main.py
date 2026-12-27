"""Máy chủ web (mục 9): API, hình trực tiếp, số đo, mở trình duyệt. Chỉ nghe trên 127.0.0.1."""
import argparse
import asyncio
import json
import logging
import math
import os
import re
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import camera, config as C
from .pipeline import InferenceThread

APP_ID = "te-nga"


def clean(x):
    """NaN và vô cực thành null: chỉ một giá trị NaN lọt ra là JSON.parse của trình duyệt báo lỗi, giao diện đứng hình."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, float):
        return round(float(x), 3) if math.isfinite(x) else None
    return x


# Viết thẳng ASGI chứ không dùng @app.middleware: cách đó làm luồng hình trực tiếp ngốn trọn một nhân CPU, AI tụt còn một nửa tốc độ.
class SameOriginOnly:
    """Trang web lạ đang mở trong trình duyệt cũng gửi được lệnh tới 127.0.0.1. Chặn hết, để nó không tắt được còi hay xem trộm camera."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and not self._allowed(scope):
            if scope["type"] == "websocket":
                await receive()
                return await send({"type": "websocket.close", "code": 4403})
            return await JSONResponse({"loi": "Yêu cầu không đến từ trang của phần mềm này."}, 403)(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"       # trang không thể gọi ra Internet
                headers.setdefault("Cache-Control", "no-cache")
            await send(message)

        await self.app(scope, receive, send_with_headers)

    @staticmethod
    def _allowed(scope):
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        host = headers.get("host", "")
        if urlsplit(f"//{host}").hostname not in ("127.0.0.1", "localhost"):
            return False
        if scope["type"] == "websocket" or scope["method"] not in ("GET", "HEAD"):
            return headers.get("origin") == f"http://{host}"
        return not scope["path"].startswith("/api/") or headers.get("sec-fetch-site", "none") in ("none", "same-origin")


def create_app(pipe):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SameOriginOnly)
    app.state.closing = lambda: False        # main() nối vào máy chủ: luồng hình phải tự dừng thì mới tắt êm được
    store = pipe.store

    @app.exception_handler(ValueError)
    async def bad_value(_, e):
        return JSONResponse({"loi": str(e)}, 400)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_, e):
        return JSONResponse({"loi": "Dữ liệu gửi lên không hợp lệ."}, 400)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_, e):
        return JSONResponse({"loi": e.detail}, e.status_code)

    def public_config():
        config = store.get()
        if config["source"]:
            config["source"]["value"] = camera.hide_password(config["source"]["value"]) if config["source"]["type"] == "url" else config["source"]["value"]
        return {**config, "sway_warn": store.rules().sway_warn}

    # --- trang web
    @app.get("/")
    def index():
        return FileResponse(C.WEB / "index.html")

    app.mount("/static", StaticFiles(directory=C.WEB), name="static")

    @app.get("/api/health")
    def health():
        pose = pipe.pose
        return {"app": APP_ID, "version": C.VERSION, "device": pose.device if pose else None, "model": pose.model_name if pose else None, "infer_alive": pipe.alive()}

    @app.get("/api/video_feed")
    async def video_feed(request: Request):
        async def frames():
            yield b"--frame\r\n"
            sent, at = -1, 0.0
            while not (app.state.closing() or await request.is_disconnected()):
                jpeg, no = pipe.jpeg, pipe.jpeg_no
                if jpeg and (no != sent or time.perf_counter() - at > 1.0):      # gửi lại mỗi giây để biết khách còn đó
                    sent, at = no, time.perf_counter()
                    yield b"Content-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n--frame\r\n" % (len(jpeg), jpeg)
                await asyncio.sleep(0.01)
        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame", headers={"Cache-Control": "no-store"})

    @app.websocket("/ws/telemetry")
    async def telemetry(ws: WebSocket):
        await ws.accept()
        key = object()

        async def listen():                  # trang web báo còi của nó có kêu được không; không thì máy tự hú
            while True:
                message = await ws.receive_json()
                pipe.audio[key] = bool(isinstance(message, dict) and message.get("audio")), time.perf_counter()

        listener = asyncio.create_task(listen())
        try:
            while not listener.done():
                await ws.send_text(json.dumps(clean(pipe.snapshot()), ensure_ascii=False, allow_nan=False))
                await asyncio.sleep(0.1)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            listener.cancel()
            await asyncio.gather(listener, return_exceptions=True)
            pipe.audio.pop(key, None)

    # --- nguồn hình
    @app.get("/api/cameras/scan")
    def scan():
        g = pipe.camera.grabber
        busy = g.source["value"] if g and g.source["type"] == "usb" else None
        return {"found": camera.scan_cameras(busy), "busy": busy}

    @app.post("/api/source")
    def set_source(body: dict = Body()):
        source = C.FIELDS["source"][1](body)
        if source["type"] == "url":
            old = store.get()["source"]
            if old and old["type"] == "url" and source["value"] == camera.hide_password(old["value"]):
                source["value"] = old["value"]           # người dùng bấm lại đường dẫn đã che mật khẩu
            source["value"] = camera.normalize_url(source["value"])
            camera.check_reachable(source["value"])
        elif source["type"] == "usb":
            if not isinstance(source["value"], int) or not 0 <= source["value"] <= 9:
                raise ValueError("Số webcam không hợp lệ.")
        elif source["value"] not in list_videos():
            raise ValueError("Không có file video này trong thư mục videos.")
        store.patch({"source": source})
        pipe.camera.start(source)
        return {"ok": True}

    @app.post("/api/source/stop")
    def stop_source():
        pipe.camera.stop()
        return {"ok": True}

    @app.post("/api/playback")
    def playback(body: dict = Body()):
        if not body or set(body) - {"paused", "loop"} or not all(isinstance(v, bool) for v in body.values()):
            raise ValueError("Cần paused hoặc loop là true/false.")
        if "loop" in body:
            store.patch({"loop": body["loop"]})
            pipe.camera.loop = body["loop"]
        if "paused" in body and pipe.camera.grabber and not pipe.camera.grabber.live:
            pipe.camera.paused = body["paused"]
        return {"ok": True}

    def list_videos():
        return sorted(p.name for p in C.VIDEOS.iterdir() if p.suffix.lower() in C.VIDEO_EXT)

    @app.get("/api/videos")
    def videos():
        return list_videos()

    @app.put("/api/videos/{name}")
    async def upload(name: str, request: Request):
        name = re.sub(r"[^\w .()\-]", "_", name).strip(" .")
        path = C.VIDEOS / name
        if path.suffix.lower() not in C.VIDEO_EXT or len(name) > 120 or path.resolve().parent != C.VIDEOS.resolve():
            raise ValueError("Chỉ nhận file .mp4, .avi, .mov, .mkv, tên không quá 120 ký tự.")
        for n in range(2, 1000):             # không ghi đè video đã có
            if not path.exists():
                break
            path = C.VIDEOS / f"{Path(name).stem} ({n}){Path(name).suffix}"
        part, size = path.with_name(f"{path.name}.{time.time_ns()}.part"), 0
        try:
            with open(part, "wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > C.MAX_UPLOAD:
                        raise HTTPException(413, "File quá lớn, tối đa 2 GB.")
                    await asyncio.to_thread(f.write, chunk)
            if not size:
                raise ValueError("File trống.")
            os.replace(part, path)
        finally:
            part.unlink(missing_ok=True)
        return {"name": path.name}

    # --- cấu hình
    @app.get("/api/config")
    def get_config():
        return public_config()

    @app.patch("/api/config")
    def patch_config(body: dict = Body()):
        store.patch(body, C.WEB_FIELDS)
        if "rotate" in body:
            pipe.camera.set_rotate(body["rotate"])
        return public_config()

    @app.post("/api/config/reset")
    def reset_config():
        store.reset_sliders()
        return public_config()

    # --- nhật ký và báo động
    @app.get("/api/events")
    def events(limit: int = 100):
        return pipe.recorder.latest(max(1, min(limit, 1000)))

    @app.post("/api/persons/{no}/ack")
    def ack(no: int):
        if not pipe.ack(no):
            raise HTTPException(404, "Người này không còn ở trạng thái nghi ngã hay báo động.")
        return {"ok": True}

    @app.get("/api/events/{id}/clip")
    def clip(id: str):
        event = pipe.recorder.get(id)        # chỉ tra trong nhật ký nên không thể trỏ ra ngoài thư mục alerts
        if not event or event["clip_status"] != "san_sang" or not (C.ALERTS / event["clip"]).is_file():
            raise HTTPException(404, "Chưa có clip của sự kiện này.")
        return FileResponse(C.ALERTS / event["clip"], media_type="video/mp4")

    @app.post("/api/open-alerts-folder")
    def open_folder():
        os.startfile(C.ALERTS)
        return {"ok": True}

    return app


def pick_port(ports):
    """(cổng, đã có phần mềm này chạy ở đó chưa). Bấm đúp run.bat hai lần thì chỉ mở lại trang web."""
    for port in ports:
        with socket.socket() as s:
            s.settimeout(1.0)
            if s.connect_ex((C.HOST, port)):
                try:
                    with socket.socket() as probe:
                        probe.bind((C.HOST, port))
                    return port, False
                except OSError:              # Windows giữ riêng một số cổng
                    continue
        try:
            with urllib.request.urlopen(f"http://{C.HOST}:{port}/api/health", timeout=2) as r:
                if json.load(r).get("app") == APP_ID:
                    return port, True
        except (OSError, ValueError, AttributeError):
            pass
    sys.exit("Không còn cổng trống từ 8000 đến 8010. Hãy khởi động lại máy rồi thử lại.")


def main():
    args = argparse.ArgumentParser(prog="run.bat")
    args.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    args.add_argument("--port", type=int, help="chỉ dùng đúng cổng này")
    args = args.parse_args()
    for folder in (C.DATA, C.VIDEOS, C.ALERTS):
        folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%d/%m %H:%M:%S",
                        handlers=[logging.StreamHandler(), RotatingFileHandler(C.DATA / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")])
    port, running = pick_port([args.port] if args.port else C.PORTS)
    url = f"http://{C.HOST}:{port}"
    if running:
        print("Phần mềm đang chạy sẵn, mở lại trang web.")
        if not args.no_browser:
            webbrowser.open(url)
        return

    store = C.ConfigStore()
    pipe = InferenceThread(store)
    pipe.camera.loop = store.get()["loop"]
    app = create_app(pipe)
    server = uvicorn.Server(uvicorn.Config(app, host=C.HOST, port=port, log_level="warning", timeout_graceful_shutdown=2))
    app.state.closing = lambda: server.should_exit

    def when_ready():
        while not server.started:
            time.sleep(0.1)
        print(f"\nĐang giám sát tại {url}\nĐừng đóng cửa sổ này: đóng là ngừng giám sát.\n", flush=True)
        if not args.no_browser:
            webbrowser.open(url)

    threading.Thread(target=when_ready, daemon=True).start()
    pipe.start()
    if store.get()["source"]:                # có nguồn đã lưu thì giám sát ngay, không chờ ai bấm nút
        pipe.camera.start(store.get()["source"])
    signal.signal(signal.SIGBREAK, signal.default_int_handler)      # không có dòng này thì Ctrl+Break tắt ngang, mất clip đang ghi
    try:
        server.run()
    except KeyboardInterrupt:                # uvicorn dừng êm rồi vẫn phát lại tín hiệu; người dùng chủ động tắt thì không phải lỗi
        pass
    finally:
        pipe.close()


if __name__ == "__main__":
    main()
