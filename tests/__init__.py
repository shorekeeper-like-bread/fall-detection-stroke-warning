"""Mọi test dùng thư mục tạm. Phải đặt ở đây: app đọc TE_NGA_HOME ngay khi nạp, chạy gộp nhiều file test thì file đầu đã nạp app rồi,
và test hệ thống xóa sạch videos, alerts, config.json trước mỗi bài."""
import os
import tempfile
from pathlib import Path

if not Path(os.environ.get("TE_NGA_HOME", "")).name.startswith("te_nga_test_"):       # tiến trình con dùng chung thư mục của cha
    TEMP = tempfile.TemporaryDirectory(prefix="te_nga_test_", ignore_cleanup_errors=True)
    os.environ["TE_NGA_HOME"] = TEMP.name
