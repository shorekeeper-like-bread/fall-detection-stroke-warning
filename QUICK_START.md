# Quick start

> **Read this first.** This is not a medical device and it does not diagnose stroke. It can miss events or raise false alarms, so it does not replace a caregiver.
> If you suspect a stroke or an injury, **call your local emergency number now** (115 in Vietnam). Do not wait for the software.

The interface is in Vietnamese. Labels are written below as they appear on screen, with the English meaning in brackets.

## 1. Install (once)

1. Double-click **`setup.bat`**. You need an Internet connection and at least 10 GB of free disk space. A machine with an NVIDIA card downloads about 3 GB, so it can take 10 minutes or more.
2. If the window says Python was not found, install Python 3.12 from <https://www.python.org/downloads/>, tick **Add python.exe to PATH**, and double-click `setup.bat` again.
3. The line **CAI DAT XONG** means it is installed. From here on, no Internet connection is needed.

## 2. Run

1. Double-click **`run.bat`**. A black window appears, then the browser opens the monitoring page.
2. Press **BẮT ĐẦU GIÁM SÁT** (Start monitoring) to allow the page to play the siren.
3. Press **Thử còi** (Test siren) in the settings and set the volume so it can be heard from another room.

**Do not close the black window: closing it stops the monitoring.** Turn off Sleep on the computer too, because nothing is watched while it sleeps.

**To start monitoring when the computer turns on** (for example after a power cut or a Windows update at night): right-click `run.bat` and choose *Create shortcut*. Press Windows + R, type `shell:startup`, press Enter, and copy the shortcut into the folder that opens. The software reconnects to the last camera by itself. Remove the shortcut to stop this. It starts only after someone has signed in to Windows.

The address is usually `http://127.0.0.1:8000`. If another program uses port 8000, the software moves to a port from 8001 to 8010 and prints the address in the black window.

## 3. Connect a phone camera

The phone and the computer must be on **the same Wi-Fi network**.

**Android, with IP Webcam**
1. Install **IP Webcam** from Google Play, open it and allow it to use the camera.
2. In *Video preferences*, choose 1280x720 or 640x480.
3. Scroll to the bottom and press **Start server**. The screen shows an address such as `http://192.168.1.5:8080`.
4. On the monitoring page, under **Nguồn hình** (Video source), open the **Wi-Fi** tab, choose *IP Webcam*, type `192.168.1.5` and press **Kết nối** (Connect).

**Android or iPhone, with DroidCam**
1. Install and open **DroidCam**. The screen shows *WiFi IP* and *Port* 4747.
2. On the page, choose *DroidCam*, type the IP address and press **Kết nối**.
3. DroidCam serves one viewer at a time. Close it anywhere else it is open.

**Security camera:** choose *Khác* (Other) and paste the full `rtsp://...` address.

**Webcam, or a phone on a USB cable:** open the **USB / Webcam** tab, press **Quét camera** (Scan for cameras) and choose one. A phone on a cable also needs the DroidCam program on the computer, so that Windows sees it as a webcam.

**Video file:** open the **File video** tab and drop the file into the box. Use this to try the software on an existing video.

Keep the phone on a charger, and make sure the camera app keeps running when the screen locks.

## 4. Place the camera

- **1.8 to 2 m** high, tilted slightly down, **at 30 to 45° to the walking path**.
- The whole body, **feet included**, must be visible everywhere you want to watch.
- Enough light, and not pointed straight at a window. Leave a light on at night.
- Fixed in place. If the picture is sideways, press **Xoay hình** (Rotate).

Then draw the zones under **Vùng trên hình** (Zones on the picture):
- **Vùng giường/sofa** (Bed or sofa): click the corners of the bed one by one, then press Xong (Done). Lying here does not raise a false alarm.
  A fall **inside** this zone is **not reported either**, so draw it tight to the edge of the bed and keep it off the floor.
- **Vùng bỏ qua** (Ignored zone): televisions, mirrors, windows and other places that show people you do not need to watch.

Draw the zones again whenever the camera moves.

## 5. Check it in five minutes

**Act out the falls on a thick mattress. Do not ask an elderly or ill person to do it.**

Stand upright with your whole body in the picture for about 3 seconds before each movement, so the software learns your height.

| Movement | Correct result |
|---|---|
| Bend down quickly to pick something up, then stand | Stays green |
| Lie down slowly on the bed, inside the zone you drew | Stays green |
| Walk slowly towards the camera for about 8 seconds, swaying more than 20 cm to each side | Yellow |
| Fall onto the mattress (outside the zones) and lie still | Orange in about 1.5 seconds, red with the siren after about 5 seconds |

Press **Đã kiểm tra** (Checked) to stop the siren. A few seconds later a new line appears in **Nhật ký cảnh báo** (Alert log). Click it to replay about 10 seconds around the fall.

If a movement gives the wrong result, try it 2 or 3 more times before you change a slider.

## 6. What the colours mean

| Colour | State | What to do |
|---|---|---|
| Green | Normal | Nothing |
| Yellow, no siren | Early warning: unsteady walking, one arm or leg moving differently from the other, sitting down abruptly, lying down for an unclear reason | If it is about walking, check quickly: is the face drooping, do both arms rise evenly, is speech clear? If you see one of these signs, call the emergency number |
| Grey | Not monitoring: no picture, too dark, lens covered, no camera chosen, or the AI is not running | Check the camera and Wi-Fi, turn on a light |
| Orange | Possible fall, counting | Go and look. If all is well, press **Không sao** (It's fine) |
| Red, siren | Fallen and unable to get up | Help at once, then press **Đã kiểm tra** |

A person who still moves but cannot get up also turns the page red, after about 10 seconds. The alarm clears by itself only when that person **stands up**.

**A "ding-dong" chime** is a reminder that the camera has had no picture for more than half a minute, so nobody is being watched. It repeats every 5 minutes until the picture returns. If the room is dark or the lens is covered, it sounds once. Press **Ngừng camera** (Stop camera) when you no longer need monitoring. Turning off *Còi báo động* (Siren) also turns off this chime.

## 7. Adjust it to your home

| What happens | What to change |
|---|---|
| Sitting down quickly or tying shoes turns it orange or red | Move *Ngưỡng tốc độ ngã* (Fall speed threshold) a little to the right |
| An acted fall is not reported | Move *Ngưỡng tốc độ ngã* a little to the left |
| You want more time to press "Không sao" | Increase *Nằm yên bao lâu thì hú còi* (How long lying still before the siren) |
| Too many yellow warnings | Lower *Độ nhạy loạng choạng* (Unsteady walking sensitivity) |
| The picture looks slightly blurred | Move *Làm nét hình* (Sharpen) to the right |
| The picture looks grainy or harsh | Move *Làm nét hình* to the left. The far left turns it off |

Sharpening only changes what you see on the page, live or in replays. It does not improve fall detection, and the saved clips keep the original picture. If the picture is badly blurred, wipe the lens, tap the phone screen to focus, or add light.

If the settings become confusing, press **Khôi phục mặc định** (Restore defaults). This keeps the zones you drew.

You can score a whole set of real videos (URFD, Le2i, UP-Fall or your own). Create a folder such as `D:\videos` with two folders inside: `nga` (videos with a fall) and `sinh_hoat` (normal activity). Open PowerShell in the project folder and run:

```powershell
.venv\Scripts\python.exe scripts\evaluate.py D:\videos
```

## 8. Troubleshooting

| Problem | What to do |
|---|---|
| The phone does not connect | Open `http://<IP>:8080` in a browser on the computer. If it does not open, the network is the cause: check that both use the same Wi-Fi, avoid guest networks, and turn off VPN and mobile data on the phone |
| It worked yesterday but not today | The phone has a new IP address. Read it again in the app |
| The picture drops often | Move closer to the Wi-Fi router or lower the resolution in the app. The software reconnects by itself |
| "Máy xử lý quá chậm" (The computer is too slow) | Falls may be missed. Close heavy programs |
| The page says the siren is blocked | Click that message once |
| No siren | Check that *Còi báo động* is on, then the volume and the speakers |
| The page lost its connection to the program | The black window was closed. Double-click `run.bat` again |

For anything else, see `data\app.log`.

## 9. What it does not do well

- **It still misses falls and raises false alarms.** On 160 videos of real people (the GMDCSA-24 set), a version that had never seen them raised a red alarm for 53 of 79 falls, about 2 in 3. It recognised 47 at once, and the other 6 only if the person stayed still for about 10 more seconds. The current version scores 54, after a fix made with the help of some of these videos. In 81 videos of normal activity there were 2 false alarms, both during push-ups. These are people acting in a studio, and your home may differ. Do the check in part 5 at the real camera position.
- **Do not mount the camera on the ceiling looking straight down.** Filmed from the ceiling, none of the 30 falls in another test set raised a red alarm. Use a height of 1.8 to 2 m, looking level or slightly down.
- **Leaning back on a low sofa for a long time** used to set off the siren. This was fixed, but it can still happen when the camera is high or a table hides the knees. Draw a bed or sofa zone around the seat. In a **dark room** the software loses track of people easily, so keep enough light.
- **Crawling, mopping, push-ups and playing on the floor** can raise false alarms. Press **Không sao**, or draw a zone around the mat or mattress.
- The software must first see the person standing or sitting still for about half a second. Someone who falls while entering the picture may be missed.
- **Falling onto a bed, sofa or chair, or falling backwards while sitting on the floor,** usually does not start the siren, because it looks like lying down normally. It may turn yellow after a while.
- **Falling into a sitting position** (back still upright) only turns yellow.
- **Slowly collapsing** is harder than a fast fall: about 7 in 10 were caught in simulation. Sliding down a wall looks like sitting down to rest.
- A fall may be missed when furniture fully hides the hips.
- Swaying less than about 20 cm is usually not visible, and walking across the picture is harder to judge than walking towards the camera. It needs about 6 seconds of continuous walking.
- Carrying something, hands in pockets or joint pain can also cause the "Dáng đi bất thường" (Unusual walk) warning.
- In the dark, against the light or far away, the detected skeleton is not reliable.
- It watches one camera and sounds the siren on this computer only. It does not call or send messages.

## 10. Privacy

Pictures stay on this machine and are not sent anywhere. Clips are saved in the `alerts` folder and show the people in your home, so do not share it. Above 2 GB, the oldest clips are deleted automatically.
