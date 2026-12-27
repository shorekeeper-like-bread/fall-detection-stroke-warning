"""Test phần quyết định bằng người mô phỏng. Chạy: .venv\\Scripts\\python.exe -m unittest tests.test_logic -v"""
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")       # nhiều tiến trình, mỗi tiến trình một nhân
import json
import tempfile
import unittest
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from app import config as C
from app.analyzer import FallStrokeAnalyzer, slope, spread
from app.people import Detection, HoldTimer, Median3, OneEuro
from tests import synth

SIZE, N, SEED = (synth.W, synth.H), 100, 300000
WALKS = {
    "đi thẳng": ("thang", {}), "đi thẳng dọc hướng nhìn": ("thang", {"view": 0}), "đi cong": ("cong", {}), "rẽ góc": ("queo", {}), "quay đầu": ("quay", {}),
    "loạng choạng dọc": ("loang_choang", {"view": 0}), "loạng choạng chéo": ("loang_choang", {"view": 45}), "loạng choạng ngang": ("loang_choang", {"view": 90}),
    "tay yếu, chéo": ("thang", {"view": 45, "weak_arm": 0.15}), "chân kéo lê, chéo": ("thang", {"view": 45, "weak_leg": 0.2}),
}


def play(frames, rules=C.Rules(), analyzer=None):
    """Chạy hết đoạn, trả về mọi lần đổi trạng thái."""
    analyzer = analyzer or FallStrokeAnalyzer()
    return [c for t, people in frames for c in analyzer.update(t, people, rules, SIZE)]


def bed_zone(frames):
    """Vùng nghỉ sát quanh chỗ hông nằm, như người dùng bấm bốn góc giường."""
    hips = np.concatenate([d[0].kpts[11:13, :2] for _, d in frames[-60:]])
    (x, y), r = np.median(hips, 0) / SIZE, (0.12, 0.12)
    return C.Rules(zones=(("nghi", ((x - r[0], y - r[1]), (x + r[0], y - r[1]), (x + r[0], y + r[1]), (x - r[0], y + r[1]))),))


def job(args):
    group, name, seed = args
    if group == "walk":
        kind, options = WALKS[name]
        frames, rules = synth.walk(kind, seed, **options), C.Rules()
    else:
        frames = synth.action(name, seed, outliers=0.06 if group == "noisy" else 0.02)
        rules = bed_zone(frames) if group == "zone" else C.Rules()
    changes = play(frames, rules)
    red = next((c.t - synth.T_PRE for c in changes if c.new == C.BAO_DONG), None)
    return group, name, red, {c.reason for c in changes if c.new == C.CANH_BAO_SOM}


class Rates(unittest.TestCase):
    """Bảng nghiệm thu ở mục 11: N lần ngẫu nhiên cho mỗi động tác."""

    @classmethod
    def setUpClass(cls):
        plan = [("action", n) for n in (*synth.FALLS, "nga_con_cu_dong", "di_xa_roi_nga", "guc_cham", "nga_ngoi", *synth.DAILY, *synth.HARD, "nam_giuong")]
        plan += [("zone", "nam_giuong"), ("noisy", "nga_cung_nguoi")] + [("walk", n) for n in WALKS]
        jobs = [(g, n, SEED + 1000 * i + k) for i, (g, n) in enumerate(plan) for k in range(N)]
        with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) * 2 // 3)) as pool:
            results = list(pool.map(job, jobs, chunksize=5))
        cls.red, cls.time, cls.yellow = {}, {}, {}
        print(f"\n{'':8s}{'động tác':28s}{'BÁO ĐỘNG':>9s}{'giây':>7s}   cảnh báo vàng")
        for key in plan:
            mine = [r for r in results if r[:2] == key]
            times = [r[2] for r in mine if r[2] is not None]
            cls.red[key], cls.time[key] = 100 * len(times) / N, times
            cls.yellow[key] = Counter(reason for r in mine for reason in r[3])
            print(f"{key[0]:8s}{key[1]:28s}{cls.red[key]:8.0f}%{np.median(times) if times else float('nan'):7.1f}   {dict(cls.yellow[key]) or ''}")

    def test_fast_falls(self):
        rates = [self.red["action", n] for n in synth.FALLS]
        self.assertGreaterEqual(np.mean(rates), 95)
        self.assertGreaterEqual(min(rates), 90)
        self.assertGreaterEqual(self.red["noisy", "nga_cung_nguoi"], 90)

    def test_fall_after_walking_away(self):
        self.assertGreaterEqual(self.red["action", "di_xa_roi_nga"], 90)

    def test_hurt_but_moving(self):
        self.assertGreaterEqual(self.red["action", "nga_con_cu_dong"], 95)
        self.assertLess(np.percentile(self.time["action", "nga_con_cu_dong"], 95), 12)

    def test_slow_slump(self):
        self.assertGreaterEqual(self.red["action", "guc_cham"], 50)

    def test_sitting_fall_is_yellow(self):
        self.assertGreaterEqual(self.yellow["action", "nga_ngoi"]["ngoi_sup"], 80)

    def test_daily_life(self):
        for name in synth.DAILY:
            with self.subTest(name):
                self.assertLessEqual(self.red["action", name], 1)
        for name in synth.HARD:
            with self.subTest(name):
                self.assertLessEqual(self.red["action", name], 10)

    def test_bed_zone(self):
        self.assertEqual(self.red["zone", "nam_giuong"], 0)

    def test_walking(self):
        for name in WALKS:
            with self.subTest(name):
                hits = self.yellow["walk", name]
                if name in ("loạng choạng dọc", "loạng choạng chéo"):
                    self.assertGreaterEqual(hits["loang_choang"], 80)
                elif not name.startswith("loạng choạng"):
                    self.assertLessEqual(hits["loang_choang"], 1)
                if name.startswith(("đi", "rẽ", "quay")):
                    self.assertLessEqual(hits["lech_tay"] + hits["lech_chan"], 2)
                self.assertEqual(self.red["walk", name], 0)
        self.assertGreaterEqual(self.yellow["walk", "tay yếu, chéo"]["lech_tay"], 80)
        self.assertGreaterEqual(self.yellow["walk", "chân kéo lê, chéo"]["lech_chan"], 60)


class Situations(unittest.TestCase):
    """Từng tình huống ở mục 5 đến 7."""

    def setUp(self):
        self.frames = synth.action("nga_khuyu_goi", 11, fps=(20, 20))
        self.a = FallStrokeAnalyzer()

    def states(self, changes):
        return [c.new for c in changes]

    def until(self, state):
        """Chạy tới lúc vào trạng thái này, trả về (lần đổi đó, các khung còn lại)."""
        for i, (t, people) in enumerate(self.frames):
            for c in self.a.update(t, people, C.Rules(), SIZE):
                if c.new == state:
                    return c, self.frames[i + 1:]
        self.fail(f"không bao giờ vào {state}")

    def standing(self, t0, seconds=4.0):
        """Chính người đó đứng dậy: các khung lúc đầu, dời thời gian."""
        first = [f for f in self.frames if f[0] < seconds and f[0] < synth.T_PRE]
        return [(t0 + t, d) for t, d in first]

    def test_full_fall(self):
        changes = play(self.frames)
        self.assertEqual(self.states(changes), [C.NGHI_NGA, C.BAO_DONG])
        orange, red = changes
        self.assertEqual((orange.reason, red.reason), ("nga_nhanh", "bat_dong"))
        self.assertLess(orange.t - synth.T_PRE, 2.0)
        self.assertAlmostEqual(red.t_fall, synth.T_PRE + 0.6, delta=0.5)
        self.assertGreater(red.metrics["v_roi_max"], 2.0)
        self.assertEqual(set(red.metrics), {"v_roi_max", "v_dau_max", "omega_max", "theta_max", "u_min", "hip_h_min", "bbox_ratio"})

    def test_one_lost_frame_changes_nothing(self):
        orange, _ = self.until(C.NGHI_NGA)
        i = next(i for i, f in enumerate(self.frames) if f[0] > orange.t + 1)
        self.frames[i] = (self.frames[i][0], [])
        clean = play(synth.action("nga_khuyu_goi", 11, fps=(20, 20)))
        self.assertAlmostEqual(play(self.frames)[1].t, clean[1].t, delta=0.3)

    def test_new_track_id_in_the_middle_of_the_fall(self):
        cut = synth.T_PRE + 0.45
        frames = [(t, [Detection(1 if t < cut else 77, d.box, d.kpts) for d in people] if not cut < t < cut + 0.3 else []) for t, people in self.frames]
        changes = play(frames, analyzer=self.a)
        self.assertEqual(self.states(changes), [C.NGHI_NGA, C.BAO_DONG])
        self.assertEqual({c.no for c in changes}, {1})

    def test_fall_then_out_of_sight(self):
        frames = [(t, people if t < synth.T_PRE + 0.7 else []) for t, people in self.frames]
        changes = play(frames)
        self.assertEqual([(c.new, c.reason) for c in changes], [(C.NGHI_NGA, "mat_dau"), (C.BAO_DONG, "mat_dau")])
        self.assertAlmostEqual(changes[1].t - synth.T_PRE, 10.7, delta=0.5)

    def test_fall_out_of_the_bottom_edge(self):
        frames = [(t, people if t < synth.T_PRE + 0.7 else []) for t, people in self.frames]
        dy = SIZE[1] - max(d.box[3] for _, people in frames for d in people)
        frames = [(t, [Detection(d.track_id, d.box + (0, dy, 0, dy), d.kpts + (0, dy, 0)) for d in people]) for t, people in frames]
        self.assertEqual([(c.new, c.reason) for c in play(frames)], [(C.NGHI_NGA, "mat_dau"), (C.BAO_DONG, "mat_dau")])

    def test_torso_hidden_after_the_fall(self):
        """Đổ dọc hướng nhìn: nằm rồi thì chân che mất vai và hông."""
        for t, people in self.frames:
            if t > synth.T_PRE + 0.7:
                people[0].kpts[5:13, 2] = 0.05
        self.assertEqual([(c.new, c.reason) for c in play(self.frames)], [(C.NGHI_NGA, "nga_nhanh"), (C.BAO_DONG, "bat_dong")])

    def test_leaving_the_picture_is_not_a_fall(self):
        frames = [(t, people if t < 5 else []) for t, people in synth.action("di_lai_gan", 5)]
        self.assertEqual(play(frames, analyzer=self.a), [])
        self.assertEqual(self.a.people.people, [])           # đã quên người không còn trong hình

    def test_standing_up_cancels(self):
        orange, _ = self.until(C.NGHI_NGA)
        changes = play(self.standing(orange.t + 0.1), analyzer=self.a)
        self.assertEqual([(c.new, c.ended_by) for c in changes], [(C.BINH_THUONG, "dung_day")])

    def test_standing_up_ends_the_alarm(self):
        red, _ = self.until(C.BAO_DONG)
        changes = play(self.standing(red.t + 0.1), analyzer=self.a)
        self.assertEqual([(c.old, c.new, c.ended_by) for c in changes], [(C.BAO_DONG, C.BINH_THUONG, "dung_day")])

    def test_second_box_on_the_same_person(self):
        """Người đó đứng dậy với hai khung, rồi khung đang nghi ngã biến mất: không được hú còi cho khung không còn ai."""
        orange, _ = self.until(C.NGHI_NGA)
        frames = [(t, d + [Detection(2, d[0].box, d[0].kpts)] if t < orange.t + 0.8 else [Detection(2, d[0].box, d[0].kpts)]) for t, d in self.standing(orange.t + 0.1)]
        changes = play(frames + [(frames[-1][0] + k / 20, []) for k in range(1, 240)], analyzer=self.a)
        self.assertEqual([(c.no, c.new, c.ended_by) for c in changes], [(1, C.BINH_THUONG, "dung_day")])

    def test_helper_standing_in_front_of_the_fallen(self):
        """Người giúp đứng che mất người đang nằm: vẫn phải báo đỏ."""
        away = lambda d: Detection(2, d.box + (400, 0, 400, 0), d.kpts + (400, 0, 0))
        up = [d[0] for _, d in self.standing(0)]
        for i, (t, people) in enumerate(self.frames):
            fallen = t > synth.T_PRE + 1.5
            self.frames[i] = (t, [Detection(2, up[i % len(up)].box, up[i % len(up)].kpts)] if fallen else people + [away(up[i % len(up)])])
        t0 = self.frames[-1][0]
        self.frames += [(t0 + k / 20, [Detection(2, up[k % len(up)].box, up[k % len(up)].kpts)]) for k in range(1, 200)]
        self.assertEqual([(c.no, c.new) for c in play(self.frames)], [(1, C.NGHI_NGA), (1, C.BAO_DONG)])

    def test_leaning_back_on_a_low_sofa(self):
        """Đo từ video thật: hông thấp gần sàn, thân dựng nhưng ngả ra xa camera nên trông ngắn bằng 0,43 lần."""
        up = self.standing(0)
        d = up[-1][1][0]
        hip, foot, neck = (d.kpts[i:i + 2, :2].mean(0) for i in (11, 15, 5))
        L = hip[1] - neck[1]
        sat = d.kpts.copy()
        sat[11:13, 1] = foot[1] - 0.47 * L
        sat[13:15, 1] = foot[1] - 0.59 * L
        sat[5:11, :2] += (0.17 * L, foot[1] - 0.86 * L - neck[1])
        sat[:5, :2] += (0.17 * L, foot[1] - 0.86 * L - neck[1])
        box = d.box.copy()
        box[1] = sat[:5, 1].min() - 0.1 * L
        mix = lambda k: Detection(1, d.box + k * (box - d.box), d.kpts + k * (sat - d.kpts))
        self.assertEqual(play(up + [(up[-1][0] + k / 20, [mix(min(1.0, k / 60))]) for k in range(1, 500)], analyzer=self.a), [])
        p = next(iter(self.a.people))
        self.assertTrue(p.now.lying and p.now.hip_h <= C.HIP_SAN)      # đúng tư thế từng bị báo nhầm

    def test_ack_while_still_lying(self):
        red, rest = self.until(C.BAO_DONG)
        self.assertEqual([c.ended_by for c in self.a.ack(1)], ["nguoi_dung"])
        self.assertEqual(self.a.ack(1), [])                  # bấm lần hai không có tác dụng
        self.assertEqual(play(rest, analyzer=self.a), [])    # vẫn nằm thì không báo lại
        t0 = rest[-1][0] + 0.1
        self.assertEqual(play(self.standing(t0), analyzer=self.a), [])
        again = play([(t0 + t, d) for t, d in self.frames if t > synth.T_PRE], analyzer=self.a)
        self.assertEqual(self.states(again), [C.NGHI_NGA, C.BAO_DONG])     # đứng dậy rồi ngã lại thì báo lại

    def test_ignored_zone(self):
        everything = C.Rules(zones=(("bo_qua", ((0, 0), (1, 0), (1, 1), (0, 1))),))
        self.assertEqual(play(self.frames, everything, self.a), [])
        self.assertEqual(self.a.people.people, [])

    def test_already_lying_when_started(self):
        frames = [(t, people) for t, people in synth.action("nga_khuyu_goi", 3) if t > synth.T_PRE + 2]
        self.assertEqual({(c.new, c.reason) for c in play(frames)}, {(C.CANH_BAO_SOM, "nam_lau")})

    def test_two_people(self):
        other = synth.action("dung_yen", 12, fps=(20, 20))
        frames = [(t, a + [Detection(2, b[0].box + (400, 0, 400, 0), b[0].kpts + (400, 0, 0))]) for (t, a), (_, b) in zip(self.frames, other)]
        changes = play(frames, analyzer=self.a)
        self.assertEqual({c.no for c in changes}, {1})
        self.assertEqual({p.no: p.state for p in self.a.people}, {1: C.BAO_DONG, 2: C.BINH_THUONG})

    def test_higher_threshold_is_less_sensitive(self):
        self.assertEqual(play(synth.action("nga_ngoi", 4), C.Rules(v_fall=4.0)), [])


class Plugin(unittest.TestCase):
    def test_model_can_add_but_not_veto(self):
        class Model:
            name, shapes = "giả", set()

            def __init__(self, p):
                self.p = p

            def predict(self, x):
                self.shapes.add((x.shape, str(x.dtype)))
                return {"nga": self.p, "loang_choang": 0.0}

        still = synth.action("dung_yen", 1)
        self.assertEqual(play(still, analyzer=FallStrokeAnalyzer(Model(0.9)))[0].reason, "mo_hinh")
        self.assertEqual(Model.shapes, {((60, 17, 3), "float32")})
        self.assertEqual([c.new for c in play(synth.action("nga_khuyu_goi", 11), analyzer=FallStrokeAnalyzer(Model(0.0)))], [C.NGHI_NGA, C.BAO_DONG])

    def test_broken_model_is_switched_off(self):
        class Broken:
            name = "hỏng"

            def predict(self, x):
                raise ValueError("hỏng")

        a = FallStrokeAnalyzer(Broken())
        with self.assertLogs(level="ERROR"):
            changes = play(synth.action("nga_khuyu_goi", 11), analyzer=a)
        self.assertIsNone(a.model)
        self.assertEqual([c.new for c in changes], [C.NGHI_NGA, C.BAO_DONG])

    def test_sequence_content(self):
        a = FallStrokeAnalyzer()
        play(synth.action("dung_yen", 1), analyzer=a)
        p = a.people.people[0]
        x = a.build_sequence(p)
        self.assertLess(abs(x[-1, 11:13, :2].mean(0)).max(), 0.1)      # gốc tọa độ ở hông khung cuối
        self.assertAlmostEqual(float(x[-1, 11, 1] - x[-1, 5, 1]), 1.0, delta=0.15)   # vai cao hơn hông một chiều dài thân
        p.hist.xy[:, 9] = np.nan
        self.assertEqual(abs(a.build_sequence(p)[:, 9]).max(), 0)


class Pieces(unittest.TestCase):
    def test_hold_timer(self):
        h = HoldTimer(0.5)
        self.assertEqual([round(h.update(t, ok), 3) for t, ok in ((0, True), (0.2, False), (0.4, True), (0.8, False))], [0, 0, 0.4, 0.4])
        self.assertEqual(h.update(1.0, True), 0)             # đứt quá 0,5 giây thì đếm lại

    def test_median_removes_a_single_jump(self):
        m, xy = Median3(), np.zeros((17, 2))
        for i in range(5):
            out = m(i / 30, xy + (500 if i == 3 else 0))
            self.assertEqual(out.max(), 0)

    def test_filter_does_not_depend_on_resolution(self):
        rng, small, large = np.random.default_rng(0), OneEuro(), OneEuro()
        for i in range(60):
            xy = rng.normal(100, 5, (17, 2))
            a, b = small(i / 30, xy, 50.0), large(i / 30, 3 * xy, 150.0)
        np.testing.assert_allclose(3 * a, b)

    def test_slope_and_spread(self):
        t = np.arange(10) / 30
        self.assertAlmostEqual(slope(t, 5 * t), 5)
        self.assertEqual(slope(t[:2], t[:2]), 0)
        self.assertEqual(spread(np.ones((30, 17, 2))), 0)
        self.assertTrue(np.isnan(spread(np.full((30, 17, 2), np.nan))))


class Config(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "config.json"

    def test_round_trip_and_validation(self):
        store = C.ConfigStore(self.path)
        store.patch({"v_fall": 2.5, "zones": [{"kind": "nghi", "points": [[0, 0], [1, 0], [1, 1]]}]})
        for bad in ({"v_fall": 9}, {"v_fall": True}, {"v_fall": float("nan")}, {"la": 1}, {"zones": [{"kind": "nghi", "points": [[0, 0]]}]}, {"siren_on": 1}, {"sharpness": 11}, []):
            with self.subTest(bad), self.assertRaises(ValueError):
                store.patch(bad)
        with self.assertRaises(ValueError):
            store.patch({"siren_on": False, "sway_level": 99})
        again = C.ConfigStore(self.path)
        self.assertEqual(again.get(), store.get())
        self.assertTrue(again.get()["siren_on"])             # sai một mục thì không mục nào đổi
        self.assertEqual(again.rules().zones, (("nghi", ((0, 0), (1, 0), (1, 1))),))
        again.reset_sliders()
        self.assertEqual((again.get()["v_fall"], len(again.get()["zones"])), (1.8, 1))

    def test_damaged_file(self):
        self.path.write_text("{hỏng", encoding="utf-8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(C.ConfigStore(self.path).get()["v_fall"], 1.8)
        self.assertTrue(self.path.with_suffix(".bad").exists())
        self.path.write_text(json.dumps({"v_fall": 99, "immobile_seconds": 5}), encoding="utf-8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(C.ConfigStore(self.path).get()["immobile_seconds"], 5)


if __name__ == "__main__":
    unittest.main()
