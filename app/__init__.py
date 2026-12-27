"""Phần mềm cảnh báo té ngã và dáng đi bất thường, chạy hoàn toàn trên máy này."""
import os
from pathlib import Path

# Đặt trước khi ultralytics được nạp ở bất kỳ đâu: không gửi thống kê ra ngoài, không tự gọi pip giữa lúc giám sát.
os.environ.setdefault("YOLO_OFFLINE", "1")
os.environ.setdefault("YOLO_AUTOINSTALL", "0")
os.environ.setdefault("YOLO_CONFIG_DIR", str(Path(__file__).resolve().parent.parent / "data" / "ultralytics"))
# Dò camera không có thật và rớt mạng là chuyện thường: phần mềm tự báo bằng tiếng Việt, không cần OpenCV in thêm.
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")
