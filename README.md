# Fall Detection and Early Stroke-Sign Warning

[![CI](https://github.com/shorekeeper-like-bread/fall-detection-stroke-warning/actions/workflows/ci.yml/badge.svg)](https://github.com/shorekeeper-like-bread/fall-detection-stroke-warning/actions/workflows/ci.yml)

Watches a room through a phone, webcam or security camera, detects falls from body pose, and sounds an alarm on the computer. After setup it runs without the Internet.

> **Not a medical device. It does not diagnose stroke.** It can miss events or raise false alarms and does not replace a caregiver. In an emergency, call your local emergency number (115 in Vietnam).

![A simulated person falls: the status goes from normal to suspected fall, counts down, then raises the alarm](docs/images/fall-alarm.webp)

*The real app watching a simulated person, so no one's picture is shown. Green is "normal", orange "suspected fall" with a countdown, red "emergency alarm". The interface is in Vietnamese.*

## How it works

1. A pose model (YOLO11 pose) finds 17 body points for each person. Nothing is sent to the Internet.
2. The app measures how fast the hips drop, the body angle and the height above the floor, scaled to that person's own size.
3. A fast drop followed by lying down is a **suspected fall**. Someone in the room has a few seconds to press "Không sao" (I'm fine) or stand up.
4. If the person stays down, the siren sounds, and a short clip is saved on the computer.
5. While someone walks, it also looks for swaying, one arm that hardly swings and one leg that drags. These give a yellow notice only, never an alarm.

Beds and sofas can be marked on the picture, so lying down there does not count as a fall.

## Measured results

| Dataset | Falls detected | False alarms |
|---|---|---|
| Essex | 9 of 31 | 0 |
| GMDCSA-24 | 54 of 79 | 2 of 81 |
| URFD, side camera | 25 of 30 | 6 of 40 |

On GMDCSA-24, a version that had never seen the videos detected 53 falls. The 54 comes after a fix made with the help of some of them. The Essex false-alarm figure comes from the same videos used to fix those errors. Many Essex clips show people lowering themselves onto a bed or chair, which the software ignores on purpose. The datasets are not included here.

The walking signs (swaying, weak arm, dragging leg) have only been tested on simulated skeletons, not on patients.

## Install and run (Windows)

1. Install 64-bit Python 3.12.
2. Double-click `setup.bat` once. It creates the environment and downloads the libraries and the pose models.
3. Double-click `run.bat`. The browser opens the local page by itself.

Step-by-step guide: [QUICK_START.md](QUICK_START.md). The interface is in Vietnamese, and the guide explains each label in English.

## Tests

```powershell
.venv\Scripts\python.exe -X utf8 -m unittest tests.test_logic tests.test_system
```

`test_logic` replays hundreds of simulated falls, everyday movements and walks. `test_system` starts the real server with a fake camera and checks the alarm, the saved clip, a dropped Wi-Fi signal and recovery. CI runs both on Windows without a GPU.

## Third-party components

Uses [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), which is licensed under AGPL-3.0.

## License

[AGPL-3.0](LICENSE), the same license as Ultralytics YOLO, which this app is built on.
