"""Người mô phỏng: khung xương 3D cử động theo phụ lục của MASTER_PROMPT.md, chiếu qua camera, thêm nhiễu như YOLO."""
import numpy as np

from app.people import Detection

FOCAL, W, H = 950.0, 1280, 720
T_PRE, T_END = 3.0, 27.0
FALLS = ("nga_cung_nguoi", "nga_khuyu_goi", "nga_sau_ban", "nga_tu_ghe")
DAILY = ("dung_yen", "cui_nhat_do", "cui_lau", "ngoi_ghe", "ngoi_phich", "ngoi_san", "ngoi_xom", "ngoi_san_ghe", "di_lai_gan", "di_ra_xa")
HARD = ("ngoi_xom_lau", "ngoi_cui")
FPS = (8, 30)


def ease(t, duration):
    s = np.clip(t / duration, 0, 1)
    return 10 * s**3 - 15 * s**4 + 6 * s**5


def motion(name, t, tall, k):
    """(độ cao hông, góc thân, hông đi tới, độ cao bàn chân) theo mét và độ; k là hệ số nhanh chậm."""
    stand, u, zero = 0.53 * tall, (t - T_PRE) * k, np.zeros_like(t)
    if name == "nga_cung_nguoi":             # đổ như con lắc quanh cổ chân
        speed, angle, a = 0.35, np.radians(4), np.radians(np.ones_like(t))
        for i in np.flatnonzero(u >= 0):
            for _ in range(8):
                if angle < np.radians(86):
                    step = (t[1] - t[0]) / 8 * k
                    speed += 0.675 * 9.81 / tall * np.sin(angle) * step
                    angle += speed * step
            a[i] = min(angle, np.radians(86))
        return np.maximum(stand * np.cos(a), 0.10), np.degrees(a), stand * np.sin(a), zero
    if name in ("nga_khuyu_goi", "nga_con_cu_dong", "nga_sau_ban"):
        return stand - (stand - 0.12) * ease(u, 0.75), 82 * ease(u - 0.25, 0.65), 0.25 * ease(u, 0.8), zero
    if name == "guc_cham":
        return stand - (stand - 0.13) * ease(u, 3.0), 65 * ease(u - 1.5, 2.5), 0.2 * ease(u, 3), zero
    if name == "nga_ngoi":
        return stand - (stand - 0.12) * ease(u, 0.7), 22 * ease(u, 0.6), -0.35 * ease(u, 0.7), zero
    if name == "dung_yen":
        return stand + zero, 2 + zero, zero, zero
    if name in ("cui_nhat_do", "cui_lau"):
        bend = ease(u, 0.8) - ease(u - 1.6, 0.9) if name == "cui_nhat_do" else ease(u, 1.0) - ease(u - 6, 1.0)
        return stand - 0.06 * bend, (105 if name == "cui_nhat_do" else 90) * bend, -0.12 * bend, zero
    if name in ("ngoi_xom", "ngoi_xom_lau"):
        low, lean, until = (0.33, 42, 1.9) if name == "ngoi_xom" else (0.28, 35, 18)
        d = ease(u, 0.9) - ease(u - until, 1.0)
        return stand - (stand - low) * d, lean * d, -0.1 * d, zero
    if name == "ngoi_ghe":
        return stand - (stand - 0.47) * ease(u, 1.2), 38 * (ease(u, 0.7) - ease(u - 0.7, 0.7)), -0.35 * ease(u, 1.2), zero
    if name == "ngoi_phich":
        return stand - (stand - 0.45) * ease(u, 0.65), 30 * (ease(u, 0.4) - ease(u - 0.4, 0.6)), -0.4 * ease(u, 0.65), zero
    if name == "ngoi_san":
        return stand - (stand - 0.13) * ease(u, 1.9), 35 * ease(u, 0.9) - 25 * ease(u - 1.0, 0.9), -0.3 * ease(u, 1.9), zero
    if name == "nga_tu_ghe":                 # ngồi sẵn từ đầu, đổ nhào về trước
        return 0.47 - 0.35 * ease(u, 0.65), 12 + 72 * ease(u - 0.1, 0.6), 0.45 * ease(u, 0.7), zero
    if name == "ngoi_san_ghe":               # ngồi sẵn từ đầu, cúi nhặt đồ dưới sàn rồi thẳng lên
        return 0.47 + zero, 8 + 80 * (ease(u, 0.7) - ease(u - 1.8, 0.8)), zero, zero
    if name == "ngoi_cui":
        return stand - (stand - 0.47) * ease(u, 1.2), 85 * (ease(u - 1.4, 0.9) - ease(u - 9, 1.0)), -0.35 * ease(u, 1.2), zero
    if name == "nam_giuong":
        lie = ease(u - 1.5, 1.2)
        return stand - (stand - 0.52) * ease(u, 1.2), 30 * (ease(u, 0.7) - ease(u - 0.7, 0.6)) + 86 * lie, -0.3 * ease(u, 1.2), 0.47 * lie
    if name in ("di_lai_gan", "di_ra_xa", "di_xa_roi_nga"):
        ahead, high, lean = np.clip(u, 0, None) * 1.4, stand + 0.02 * np.sin(2 * np.pi * 1.8 * t), 4 + zero
        if name == "di_lai_gan":
            return high, lean, np.minimum(ahead, 3.3), zero
        ahead = np.minimum(ahead, 4.0)
        fall = u - 6 if name == "di_xa_roi_nga" else zero - 1
        return high - (stand - 0.12) * ease(fall, 0.75), lean + 78 * ease(fall - 0.25, 0.65), ahead + 0.25 * ease(fall, 0.8), zero
    raise KeyError(name)


def project(joints, cam_h, aim):
    """Điểm 3D (ngang, xa, cao) thành pixel, camera cao cam_h nhìn chếch xuống chỗ cách aim mét."""
    pitch = np.arctan2(cam_h - 0.9, aim)
    z = joints[..., 2] - cam_h
    depth = np.maximum(joints[..., 1] * np.cos(pitch) - z * np.sin(pitch), 0.4)
    up = joints[..., 1] * np.sin(pitch) + z * np.cos(pitch)
    return np.stack([W / 2 + FOCAL * joints[..., 0] / depth, H / 2 - FOCAL * up / depth], -1)


def detections(rng, t, px, noise, torso, margin, outliers=0.02, missing=0.06, hide=()):
    """Thêm nhiễu và cắt theo mép ảnh, trả về [(thời gian, [Detection])]."""
    px = px + rng.normal(0, 1, px.shape) * np.broadcast_to(noise, len(px))[:, None, None]
    conf = np.full(px.shape[:2], 0.9)
    conf[(px < 0).any(-1) | (px >= (W, H)).any(-1)] = 0.05
    shown = [j for j in range(17) if j not in hide]
    lo, hi = px[:, shown].min(1) - margin, px[:, shown].max(1) + margin
    box = np.concatenate([lo.clip(0), np.minimum(hi, (W, H))], 1)
    wild = rng.random(conf.shape) < outliers
    px[wild] += rng.normal(0, 0.35 * torso, (int(wild.sum()), 2))
    conf[rng.random(conf.shape) < missing] = 0.1
    conf[:, list(hide)] = 0.05
    t = np.maximum.accumulate(t + rng.exponential(0.008, len(t))) + np.arange(len(t)) * 1e-6
    return [(float(t[i]), [Detection(1, box[i], np.column_stack([px[i], conf[i]]))]) for i in range(len(t))]


def action(name, seed, fps=FPS, outliers=0.02):
    """Một lần thực hiện động tác với người, chỗ đứng, hướng, FPS và nhiễu ngẫu nhiên."""
    rng = np.random.default_rng(seed)
    tall, far, cam_h = rng.uniform(1.5, 1.78), rng.uniform(2.8, 5.5), rng.uniform(1.6, 2.2)
    heading, rate, sigma, k = rng.uniform(0, 2 * np.pi), rng.uniform(*fps), rng.uniform(1.5, 3.5), rng.uniform(0.85, 1.2)
    sideways = rng.random() < 0.35 and name.startswith("nga")
    if name in ("di_lai_gan", "di_ra_xa", "di_xa_roi_nga"):
        heading, far = (np.pi / 2, 5.0) if name == "di_lai_gan" else (-np.pi / 2 + rng.uniform(-0.3, 0.3), 2.8)
    t = np.arange(int(T_END * rate)) / rate
    hip, lean, ahead, feet = motion(name, t, tall, k)
    a, torso, neck = np.radians(lean), 0.288 * tall, 0.112 * tall
    base = ahead if name.startswith("di_") else np.zeros_like(t)        # chỗ đặt bàn chân
    if name == "di_xa_roi_nga":
        base = np.minimum(ahead, 4.0)
    shoulder = ahead + torso * np.sin(a), np.maximum(hip + torso * np.cos(a), 0.08)
    head = shoulder[0] + neck * np.sin(a), np.maximum(shoulder[1] + neck * np.cos(a), 0.08)
    elbow, wrist = ((shoulder[0], np.maximum(shoulder[1] - d * tall, 0.05)) for d in (0.17, 0.32))
    parts = [(head, w) for w in (0, 0.03, -0.03, 0.07, -0.07)]
    for part, half in ((shoulder, 0.18), (elbow, 0.21), (wrist, 0.21), ((ahead, hip), 0.10), (((ahead + base) / 2, (hip + feet) / 2), 0.10), ((base, feet), 0.10)):
        parts += [(part, half), (part, -half)]
    c, s = np.cos(heading), np.sin(heading)
    joints = []
    for (f, z), w in parts:                  # f dọc hướng cử động, w sang bên
        if sideways:
            joints.append(np.stack([f * c + w * np.cos(a) * c, far - f * s - w * np.cos(a) * s, z + w * np.sin(a)], -1))
        else:
            joints.append(np.stack([f * c + w * s, far - f * s + w * c, z], -1))
    joints = np.stack(joints, 1)
    joints[..., 2] = np.maximum(joints[..., 2], 0.05)
    px, size = project(joints, cam_h, far), FOCAL * torso / far
    if name == "nga_con_cu_dong":            # người đau vẫy đầu, tay và chân sau khi đã nằm
        m = t > T_PRE + 2
        for j in (0, 1, 2, 3, 4, 9, 10, 13, 14, 15, 16):
            n = 0 if j < 5 else j % 9
            px[m, j] += size * 0.22 * np.stack([np.sin(2 * np.pi * (0.5 + 0.1 * n) * t[m] + n), np.cos(2 * np.pi * (0.4 + 0.1 * n) * t[m])], -1)
    return detections(rng, t, px, sigma * (1 + 0.6 * (lean > 50)), size, FOCAL * 0.09 / far, outliers, hide=range(13, 17) if name == "nga_sau_ban" else ())


def foot(t, phase, lift, step):
    p = (t * 0.9 + phase) % 1.0
    s = np.clip(p / 0.4, 0, 1)
    return np.where(p < 0.4, -step / 2 + step * (3 * s**2 - 2 * s**3), step / 2 - step * (p - 0.4) / 0.6), 0.08 + np.where(p < 0.4, lift * np.sin(np.pi * s), 0)


def walk(kind, seed, view=None, weak_arm=1.0, weak_leg=1.0, seconds=8.0, fps=(10, 30), sway=(0.20, 0.30)):
    """Đi bộ: thang, cong, queo, quay, loang_choang. view là góc giữa hướng đi và hướng nhìn camera (độ); None là ngẫu nhiên."""
    rng = np.random.default_rng(seed)
    rate, v, far, cam_h = rng.uniform(*fps), rng.uniform(0.4, 0.8), rng.uniform(5.0, 6.0), 2.0
    t = np.arange(0, seconds, 1 / rate)
    angle = np.radians(rng.uniform(0, 360) if view is None else view + rng.choice([0, 180]))
    turn_at = rng.uniform(0.4, 0.6) * seconds
    heading = angle + {"cong": v / rng.uniform(1.5, 3) * t, "queo": np.radians(90) / (1 + np.exp(-(t - turn_at) * 5)),
                       "quay": np.pi / (1 + np.exp(-(t - turn_at) * 4))}.get(kind, np.zeros_like(t))
    f, r = np.stack([np.sin(heading), np.cos(heading)], -1), np.stack([np.cos(heading), -np.sin(heading)], -1)   # hướng tới, hướng phải
    side = rng.uniform(0.025, 0.05) * np.sin(2 * np.pi * 0.9 * t + rng.uniform(0, 6))
    if kind == "loang_choang":
        side = side + rng.uniform(*sway) * np.sin(2 * np.pi * t / rng.uniform(1.6, 2.6) + rng.uniform(0, 6))
    path = np.cumsum(v * f, 0) / rate
    path = path - path.mean(0) + (0, far)
    joints = []

    def add(ahead, right, z, follow=1.0):
        ground = path + f * np.reshape(ahead, (-1, 1)) + r * (right + follow * side)[:, None]
        joints.append(np.column_stack([ground, np.broadcast_to(z, len(t))]))

    bob = 0.02 * np.sin(2 * np.pi * 1.8 * t)
    for w in (0, 0.03, -0.03, 0.07, -0.07):
        add(np.zeros_like(t), w, 1.53 + bob)
    swing = [np.radians(20) * amp * np.sin(2 * np.pi * 0.9 * t + ph) for amp, ph in ((weak_arm, 0), (rng.uniform(0.85, 1), np.pi))]
    steps = [foot(t, ph, 0.13 * k, 0.55 * max(k, 0.55)) for k, ph in ((weak_leg, 0.5), (rng.uniform(0.85, 1), 0))]
    for reach, half in ((0, 0.18), (0.28, 0.21), (0.55, 0.21)):
        for a, sign in zip(swing, (-1, 1)):
            add(reach * np.sin(a), sign * half, 1.35 + bob - reach * np.cos(a))
    for sign in (-1, 1):
        add(np.zeros_like(t), sign * 0.10, 0.875 + bob)
    for (ahead, z), sign in zip(steps, (-1, 1)):
        add(ahead / 2 + 0.05, sign * 0.10, (0.875 + z) / 2)
    for (ahead, z), sign in zip(steps, (-1, 1)):
        add(ahead, sign * 0.10, z)
    size = FOCAL * 0.475 / far
    return detections(rng, t, project(np.stack(joints, 1), cam_h, 4.5), rng.uniform(1.5, 2.5), size, FOCAL * 0.09 / far)
