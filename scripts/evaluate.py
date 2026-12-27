"""Chấm phần nhận diện trên video thật.

Chạy từ thư mục dự án:  .venv\\Scripts\\python.exe scripts\\evaluate.py D:\\bo_video
Trong bo_video cần hai thư mục con: nga (video có người ngã) và sinh_hoat (video sinh hoạt bình thường)."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import cv2

from app import config as C
from app.analyzer import FallStrokeAnalyzer
from app.pipeline import load_plugin


def judge(path, pose, model, rules):
    """(mức nặng nhất, lý do, giây trong video) của một file."""
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    fps = cap.get(cv2.CAP_PROP_FPS)
    step = 1 / fps if 1 <= fps <= 240 else 1 / 25
    pose.reset()
    analyzer, worst, t, old, n = FallStrokeAnalyzer(model), (C.BINH_THUONG, "", 0.0), 0.0, None, 0
    while True:
        ok, image = cap.read()
        if not ok:
            break
        pos = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if old is not None:
            t += pos - old if 0 < pos - old <= 5 else step
        old, n = pos, n + 1
        h, w = image.shape[:2]
        for change in analyzer.update(t, pose.track(image), rules, (w, h)):
            if C.STATES.index(change.new) > C.STATES.index(worst[0]):
                worst = change.new, change.reason, t
    cap.release()
    return worst if n else None


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("folder", type=Path)
    args.add_argument("--v-fall", type=float, default=C.Rules.v_fall, help="ngưỡng tốc độ ngã, mặc định %(default)s")
    args = args.parse_args()
    groups = {name: sorted(p for p in (args.folder / name).rglob("*") if p.suffix.lower() in C.VIDEO_EXT) for name in ("nga", "sinh_hoat")}
    if not any(groups.values()):
        sys.exit(f"Không thấy video nào trong {args.folder / 'nga'} và {args.folder / 'sinh_hoat'}.")

    from app.pose import PoseEngine
    pose, model, rules, wrong, rows, start = PoseEngine("yolo11s-pose.pt", "auto", False), load_plugin(), C.Rules(v_fall=args.v_fall), [], [], time.time()
    for name, files in groups.items():
        caught, red, read = 0, 0, 0
        for path in files:
            result = judge(path, pose, model, rules)
            shown = path.relative_to(args.folder)
            if result is None:
                print(f"KHÔNG ĐỌC ĐƯỢC  {shown}", flush=True)
                continue
            state, reason, t = result
            hit = state in (C.NGHI_NGA, C.BAO_DONG)     # nhiều video ngã hết trước khi đếm xong nên nghi ngã cũng tính là đã bắt được
            read, caught, red = read + 1, caught + hit, red + (state == C.BAO_DONG)
            print(f"{state:13} {reason or '':15} {f'giây {t:.1f}' if reason else '':10} {shown}", flush=True)
            if hit != (name == "nga"):
                wrong.append(f"{'BỎ SÓT  ' if name == 'nga' else 'BÁO NHẦM'}  {shown}")
        if read:
            rows.append(f"{'Bắt được cú ngã' if name == 'nga' else 'Báo nhầm':16} {caught}/{read} ({100 * caught / read:.1f}%), trong đó báo động đỏ {red}")
    print("\n" + "\n".join(rows + [""] + wrong + [f"Xong trong {time.time() - start:.0f} giây, chạy bằng {pose.device_name}."]))


if __name__ == "__main__":
    main()
