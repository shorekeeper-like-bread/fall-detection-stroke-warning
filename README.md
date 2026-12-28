# Fall Detection and Early Stroke-Sign Warning

Watches a room through a phone, webcam or security camera, detects falls from body pose, and sounds an alarm on the computer. After setup it runs without the Internet.

> **Not a medical device. It does not diagnose stroke.** It can miss events or raise false alarms and does not replace a caregiver. In an emergency, call your local emergency number (115 in Vietnam).

## Measured results

| Dataset | Falls detected | False alarms |
|---|---|---|
| Essex | 9 of 31 | 0 |
| GMDCSA-24 | 54 of 79 | 2 of 81 |
| URFD, side camera | 25 of 30 | 6 of 40 |

The Essex false-alarm figure comes from the same videos used to fix those errors. Many Essex clips show people lowering themselves onto a bed or chair, which the software ignores on purpose. The datasets are not included here.

## Install and run (Windows)

1. Install 64-bit Python 3.12.
2. Double-click `setup.bat` once. It creates the environment and downloads the libraries and the pose models.
3. Double-click `run.bat`. The browser opens the local page by itself.

Step-by-step guide: [QUICK_START.md](QUICK_START.md). The interface is in Vietnamese, and the guide explains each label in English.

## Third-party components

Uses [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), which is licensed under AGPL-3.0.

## License

[AGPL-3.0](LICENSE), the same license as Ultralytics YOLO, which this app is built on.
