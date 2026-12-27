"""Cài thư viện, thử GPU, tải mô hình. setup.bat gọi file này bằng Python của .venv; chạy lại thì bỏ qua bước đã xong."""
import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402,F401  đặt sẵn biến môi trường cho ultralytics

TORCH, VISION = "2.11.0", "0.26.0"
SIZE = {"cu128": "2,75 GB", "cu126": "2,60 GB", "cpu": "0,11 GB"}
MODEL_URL = "https://github.com/ultralytics/assets/releases/download/v8.4.0/"
MODELS = {  # file .pt chạy được mã khi nạp, nên phải đúng từng byte với bản Ultralytics phát hành
    "yolo11s-pose.pt": "1060bda4a27012060eca246f9b2adeea22eabb045a1e58f8d229be29b7ebc2ba",
    "yolo11n-pose.pt": "869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0",
}
GPU_TEST = """
import torch, torchvision
a = torch.rand(256, 256, device='cuda'); assert (a @ a).sum() > 0
b = torch.tensor([[0., 0, 9, 9], [1, 1, 9, 9]], device='cuda')
assert len(torchvision.ops.nms(b, torch.tensor([.9, .8], device='cuda'), .5)) == 1
"""
APP_TEST = """
import sys, cv2, fastapi, imageio_ffmpeg, lap, numpy, PIL, uvicorn, websockets
from ultralytics import YOLO
for path in sys.argv[1:]:
    YOLO(path).predict(numpy.zeros((384, 640, 3), 'uint8'), verbose=False)
imageio_ffmpeg.get_ffmpeg_exe()
"""


def pick_wheel():
    """Chọn kho gói theo compute_cap thật của card. Dòng "CUDA Version" của nvidia-smi chỉ là mức tối đa driver hỗ trợ."""
    exe = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
    query = [exe, "--query-gpu=name,compute_cap,driver_version,memory.total", "--format=csv,noheader"]
    try:
        out = subprocess.run(query, capture_output=True, text=True, timeout=30, check=True).stdout
        cards = [[x.strip() for x in line.split(",")] for line in out.strip().splitlines()]
        name, cap = max(((c[0], float(c[1])) for c in cards), key=lambda c: c[1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return "không có GPU NVIDIA", "cpu"
    return name, "cu128" if cap >= 7.5 else "cu126" if cap >= 5.0 else "cpu"


def version(package):
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def pip(*args):
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *args], check=True)


def install_torch(kind):
    if version("torch") == f"{TORCH}+{kind}" and version("torchvision") == f"{VISION}+{kind}":
        return print("   Đã có sẵn, bỏ qua.")
    print(f"   Tải khoảng {SIZE[kind]}. Mạng chậm có thể mất nhiều phút, đừng đóng cửa sổ này.", flush=True)
    pip(f"torch=={TORCH}+{kind}", f"torchvision=={VISION}+{kind}", "--index-url", f"https://download.pytorch.org/whl/{kind}", "--no-cache-dir")


def python_ok(code, *args):
    return subprocess.run([sys.executable, "-c", code, *args], cwd=ROOT, timeout=300).returncode == 0


def fetch_model(name, sha256):
    path = ROOT / "models" / name

    def good(p):
        with open(p, "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == sha256

    if path.exists() and good(path):
        return print(f"   {name}: đã có sẵn.")
    part = path.with_suffix(".part")
    with urllib.request.urlopen(MODEL_URL + name, timeout=60) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f)
    if not good(part):
        part.unlink()
        raise RuntimeError(f"File {name} tải về không đúng bản gốc. Hãy chạy lại setup.bat.")
    os.replace(part, path)
    print(f"   {name}: đã tải.")


def main():
    mark = ROOT / "data" / "setup_ok.json"
    mark.unlink(missing_ok=True)
    for folder in ("models", "videos", "data", "alerts", "plugins"):
        (ROOT / folder).mkdir(exist_ok=True)

    print("[1/5] Kiểm tra máy")
    if len(str(ROOT)) > 110:
        raise RuntimeError(f"Đường dẫn thư mục dài {len(str(ROOT))} ký tự, Windows sẽ báo lỗi. Hãy chuyển cả thư mục ra chỗ ngắn hơn, ví dụ C:\\TeNga.")
    free = shutil.disk_usage(ROOT).free / 1e9
    if version("torch") is None and free < 10:
        raise RuntimeError(f"Ổ đĩa chỉ còn {free:.1f} GB trống, cần ít nhất 10 GB.")
    name, kind = pick_wheel()
    print(f"   Card đồ họa: {name}. Dùng bản PyTorch {kind}.")

    print("[2/5] Cài PyTorch", flush=True)
    install_torch(kind)
    if kind != "cpu" and not python_ok(GPU_TEST):
        print("   GPU không chạy được với PyTorch, chuyển sang bản CPU. Cập nhật driver NVIDIA rồi chạy lại setup.bat để thử lại GPU.")
        kind = "cpu"
        install_torch(kind)

    print("[3/5] Cài các thư viện khác", flush=True)
    pip("-r", str(ROOT / "requirements.txt"))

    print("[4/5] Tải mô hình nhận diện khung xương", flush=True)
    for model, sha256 in MODELS.items():
        fetch_model(model, sha256)

    print("[5/5] Chạy thử", flush=True)
    if not python_ok(APP_TEST, *(str(ROOT / "models" / m) for m in MODELS)):
        raise RuntimeError("Chạy thử không thành công. Chi tiết ở các dòng phía trên.")
    mark.write_text(json.dumps({"torch": kind, "card": name, "luc": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False), encoding="utf-8")
    print(f"   Ổn. Phần mềm sẽ chạy bằng {'CPU' if kind == 'cpu' else 'GPU ' + name}.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("\nLỖI: cài thư viện không thành công, thường do mất mạng. Hãy chạy lại setup.bat.")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        sys.exit(f"\nLỖI: {e}")
