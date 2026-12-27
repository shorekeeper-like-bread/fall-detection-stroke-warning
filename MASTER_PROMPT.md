# MASTER PROMPT v2: Hệ thống nhận diện té ngã và dáng đi bất thường

Bản nâng cấp từ prompt gốc, ngày 24/12/2026. Dùng bằng cách nói với AI viết code: "Đọc MASTER_PROMPT.md rồi làm theo", hoặc dán nguyên văn file này.

Nhãn nguồn của các con số:
- **[ĐO]**: đã chạy thật trên máy đích (i7-14650HX, RAM 32 GB, RTX 5050 Laptop 8 GB, driver 591.44, Windows 11, Python 3.12.10).
- **[MP]**: mô phỏng khung xương người 3D nhìn qua camera, có nhiễu. Chưa kiểm trên người thật.
- **[TL]**: theo tài liệu của hãng hoặc nghiên cứu đã công bố.

---

## 0. Vai trò và cách làm việc

Bạn là kỹ sư trưởng thị giác máy tính, viết một phần mềm chạy hoàn toàn trên một máy Windows 11. Người dùng không biết lập trình: họ bấm đúp một file, trỏ camera điện thoại vào phòng, và cần được báo khi có người ngã. Hai kiểu sai đều gây hại: bỏ sót thì không ai đến giúp, báo nhầm nhiều thì họ tắt còi. Vì vậy bước "nghi ngã" phải nhạy, còn bước đếm xác nhận sau đó lo việc lọc báo nhầm.

Quy tắc làm việc:

1. Chỉ bắt đầu viết mã khi người dùng nhắn "OK, code đi".
2. Ghi file thẳng vào thư mục dự án theo mục 3, theo thứ tự ở mục 12. Nếu bạn không có quyền ghi file thì xuất từng file, mỗi file một khối mã, dòng đầu là đường dẫn.
3. Mỗi file phải hoàn chỉnh và chạy được. Không để `# TODO`, không dùng `...` thay cho mã, không có hàm rỗng.
4. Viết xong nhóm nào thì chạy test nhóm đó. Chỉ báo "xong" khi đạt mục 11 và có kết quả chạy thật kèm theo. Phần nào chưa kiểm được (ví dụ chưa có camera) thì nói rõ là chưa.
5. Nếu API thư viện khác với mô tả ở đây, đọc mã nguồn đã cài trong `.venv` rồi làm theo bản thật, và ghi khác biệt vào `HANDOFF.md`.
6. Không thêm tính năng ngoài mục 1.
7. Cập nhật `HANDOFF.md` sau mỗi bước lớn.

---

## 1. Phạm vi

**Làm:**
- Nhận hình từ camera điện thoại (Wi-Fi), webcam/USB, hoặc file video.
- Theo dõi khung xương nhiều người cùng lúc. Phân biệt ngã với cúi nhặt đồ, ngồi, ngồi xổm, nằm xuống giường.
- Cảnh báo sớm khi dáng đi loạng choạng, hoặc tay/chân hai bên lệch nhau rõ.
- Hú còi, lưu clip 10 giây quanh thời điểm ngã, xem lại ngay trên web.
- Giao diện tiếng Việt, chạy offline 100% sau khi cài.

**Không làm trong bản này:** nhiều camera cùng lúc, gửi tin nhắn/cuộc gọi, lưu đám mây, nhận diện khuôn mặt, thu âm, huấn luyện mô hình (chỉ chừa cổng cắm, mục 7.6).

**Giới hạn phải ghi rõ trong giao diện và hướng dẫn**, vì người dùng có thể đặt tính mạng người thân vào phần mềm này:
- Đây không phải thiết bị y tế và không chẩn đoán đột quỵ. Lý do cảnh báo vàng ghi là **"Dáng đi bất thường"**, không dùng "đột quỵ" hay "tiền đột quỵ" làm nhãn trạng thái, vì lệch tay chân còn do cầm đồ, đút túi, đau khớp.
- Khi có cảnh báo dáng đi, hiện khung hướng dẫn: *"Kiểm tra nhanh: mặt có lệch không, hai tay giơ lên có đều không, nói có rõ không. Có một dấu hiệu thì gọi 115 ngay."*
- Một camera 2D không nhìn được chiều sâu, nên có trường hợp không phân biệt nổi (mục 7.7).

---

## 2. Môi trường và thư viện

| Thành phần | Ghim phiên bản | Ghi chú |
|---|---|---|
| Python | 3.11 đến 3.13, 64-bit | NumPy 2.3.5 không có gói dựng sẵn cho Python 3.10 [ĐO] |
| torch, torchvision | 2.11.0, 0.26.0 | Cùng một phiên bản có đủ ở cả ba kho `cu128`, `cu126`, `cpu` [ĐO] |
| ultralytics | 8.4.218 | Kéo theo matplotlib, polars. Giấy phép AGPL-3.0: muốn phân phối mà không mở mã nguồn thì phải mua giấy phép Enterprise [TL] |
| lap | 0.5.14 | ByteTrack cần. Thiếu gói này thì Ultralytics tự gọi `pip` ngay lúc đang giám sát |
| opencv-python | 5.1.0.95 | Không cài thêm bản `headless`: hai gói ghi đè cùng thư mục `cv2` |
| numpy, pillow | 2.3.5, 13.0.0 | Pillow để vẽ chữ tiếng Việt |
| imageio-ffmpeg | 0.8.2 | Có sẵn ffmpeg kèm `libx264` [ĐO] |
| fastapi, uvicorn, websockets | 0.168.4, 0.58.0, 17.4 | `pip install uvicorn` không kèm thư viện WebSocket [TL]. Đã chạy trên máy đích [ĐO] |

Cả bộ này khớp nhau và có gói dựng sẵn cho Windows với Python 3.11, 3.12, 3.13, tổng cộng 53 gói [ĐO].

Không dùng: scipy, pandas, python-multipart, pygrabber, framework JS, CDN, font tải ngoài. Bộ lọc One-Euro, làm khớp đường và máy trạng thái viết bằng NumPy.

**Chọn gói PyTorch theo card thật**, không theo dòng "CUDA Version" của `nvidia-smi` (dòng đó chỉ là mức tối đa driver hỗ trợ):

```
nvidia-smi --query-gpu=name,compute_cap,driver_version,memory.total --format=csv,noheader
compute_cap >= 7.5          -> kho cu128   (RTX 20 đến RTX 50; đã chạy trên RTX 5050 [ĐO])
5.0 <= compute_cap < 7.5    -> kho cu126   (GTX 900/1000, cu128 không còn hỗ trợ)
không có hoặc lệnh lỗi      -> kho cpu
```

Cài torch từ đúng kho **trước**, rồi mới cài `requirements.txt`. Cài ngược thứ tự thì pip lấy torch bản CPU từ PyPI và máy có GPU vẫn chạy CPU. Cài xong phải thử thật: nhân ma trận và `torchvision.ops.nms` trên `cuda`. Lỗi thì gỡ, cài bản `cpu`, báo cho người dùng và gợi ý cập nhật driver NVIDIA. Không dùng số phiên bản mới hơn nếu chưa kiểm kho: `cu128` dừng ở 2.11.0, `cu126` và `cu130` dừng ở 2.14.1 [ĐO].

---

## 3. Cây thư mục

```
NHẬN DIỆN TÉ NGÃ VÀ DẤU HIỆU ĐỘT QUỴ SỚM/
├─ setup.bat               chỉ ASCII, xuống dòng CRLF; tìm Python, tạo .venv, gọi setup_env.py
├─ run.bat                 chỉ ASCII, CRLF; đặt biến môi trường, chạy app.main
├─ requirements.txt        thư viện ghim phiên bản (không gồm torch)
├─ HUONG_DAN_NHANH.md      cài app điện thoại, đặt camera, 4 động tác tự kiểm tra
├─ MASTER_PROMPT.md        file này
├─ HANDOFF.md              trạng thái dự án
├─ app/
│  ├─ __init__.py
│  ├─ main.py              FastAPI, API, MJPEG, WebSocket, mở trình duyệt, khóa một phiên bản
│  ├─ config.py            hằng số mục 7.8, đọc/ghi config.json, kiểm tra giá trị
│  ├─ camera.py            CameraGrabberThread, ô 1 khung hình, quét camera, chuẩn hóa địa chỉ
│  ├─ pose.py              nạp YOLO, chọn thiết bị, làm nóng, track() -> danh sách người
│  ├─ people.py            OneEuro, HoldTimer, PersonRecord, TrackHistoryManager, kế thừa ID
│  ├─ analyzer.py          FallStrokeAnalyzer: đại lượng, máy trạng thái, cổng cắm mô hình
│  ├─ recorder.py          RingBuffer, PendingClip, ClipWriterThread, giới hạn dung lượng
│  ├─ overlay.py           vẽ khung xương, đuôi hông, nhãn tiếng Việt, vùng
│  └─ pipeline.py          InferenceThread nối các phần, xuất kết quả cho web, còi dự phòng
├─ web/                    index.html, style.css, app.js
├─ scripts/
│  ├─ setup_env.py         chọn gói torch, cài, thử GPU, tải mô hình
│  └─ evaluate.py          chấm trên thư mục video (URFD, Le2i, UP-Fall)
├─ tests/
│  ├─ synth.py             sinh khung xương mô phỏng
│  ├─ test_logic.py        test lọc, đại lượng, máy trạng thái
│  └─ test_system.py       test camera giả rớt mạng, xuất clip, API, RAM
├─ plugins/                trống; đặt sequence_model.py vào đây khi có mô hình học sâu
├─ models/                 yolo11s-pose.pt, yolo11n-pose.pt (tải khi cài)
├─ videos/                 video thử
├─ data/                   config.json, app.log (xoay vòng, tối đa 3 file 1 MB), siren.wav, ultralytics/
└─ alerts/                 mỗi sự kiện: 1 file .json, sự kiện đỏ có thêm 1 file .mp4 cùng tên
```

`analyzer.py` và `people.py` là mã thuần: nhận `(t, danh sách người)`, trả kết quả, không đọc đồng hồ, không đụng ổ đĩa, không import `cv2`. Nhờ vậy test và `evaluate.py` chạy đúng cùng một logic với lúc giám sát thật.

---

## 4. Kiến trúc luồng

| Luồng | Việc | Tránh |
|---|---|---|
| `CameraGrabberThread` | Đọc hình liên tục, đặt vào ô 1 khung (khung mới đè khung cũ) | Xử lý ảnh nặng |
| `InferenceThread` | Luồng **duy nhất** gọi YOLO. Lấy khung mới nhất, bám ID, tính toán, vẽ, nén JPEG **một lần** dùng chung cho web và bộ đệm clip | Chờ mạng, ghi đĩa |
| `ClipWriterThread` | Nhận việc qua hàng đợi: ghi file JSON sự kiện, gọi ffmpeg (2 luồng, mức ưu tiên thường), dọn dung lượng | Giữ khóa của luồng khác |
| Vòng lặp Uvicorn (luồng chính) | HTTP, MJPEG, WebSocket | Gọi hàm chặn |

- Gói dữ liệu chuyền tay: `Frame(seq, epoch, t, image)`. `epoch` tăng khi đổi nguồn hoặc khi video lặp lại; `InferenceThread` thấy `epoch` mới thì gọi `tracker.reset()` và xóa toàn bộ hồ sơ người. Phải xóa cả hai, vì sau `reset()` ByteTrack đánh số ID lại từ 1 và sẽ trùng với hồ sơ cũ. Sự kiện đang mở thì đóng lại với `ended_by: "doi_nguon"`.
- Đồng hồ: `time.perf_counter()` cho nguồn trực tiếp, thời gian của video cho file. Không dùng `time.monotonic()`: trên Windows với Python 3.12 nó nhảy từng nấc 16 ms [ĐO], sai tới một nửa khoảng cách giữa hai khung ở 30 FPS.
- `InferenceThread` bắt lỗi theo từng khung, ghi log rồi chạy tiếp; 10 lỗi liên tiếp thì nạp lại mô hình; hết bộ nhớ GPU thì chuyển sang CPU. Nó ghi nhịp tim để giao diện biết khi nó dừng.
- Khi đang giám sát, chính `InferenceThread` gọi `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)` để máy không tự ngủ (trạng thái này gắn với luồng gọi nó).

---

## 5. Nguồn hình (`camera.py`)

**Chuẩn hóa.** Mọi khung: xoay theo cài đặt (0/90/180/270), rồi thu nhỏ để cạnh dài không quá 1280 px. Nút xoay là bắt buộc: điện thoại dựng dọc có thể gửi hình nằm ngang, khi đó người đang đứng trông như đang nằm.

**Wi-Fi.** Người dùng chọn app (IP Webcam, DroidCam, RTSP/khác) rồi chỉ cần gõ IP; phần mềm tự ghép `http://<ip>:8080/video` hoặc `http://<ip>:4747/video`. Dán cả đường dẫn cũng được. Chỉ nhận `http`, `https`, `rtsp`. Trước khi mở, thử kết nối TCP trong 2 giây để báo lỗi dễ hiểu: *"Không thấy điện thoại ở 192.168.1.5:8080. Kiểm tra: cùng Wi-Fi, app đã bấm Start server, đúng địa chỉ IP."* Mật khẩu trong địa chỉ phải che thành `***` ở log và giao diện.

**Mở luồng mạng, bắt buộc truyền thời hạn ngay trong hàm khởi tạo:**

```python
cv2.VideoCapture(url, cv2.CAP_FFMPEG,
                 [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 4000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])
```

Không có hai tham số này, khi điện thoại rớt Wi-Fi thì `read()` treo **30,1 giây**; có thì 3,0 giây [ĐO]. Đặt bằng `cap.set()` sau khi mở không có tác dụng [TL].

**Tự kết nối lại.** Lỗi đọc thì đóng, chờ 2 giây, mở lại, lặp vô hạn, báo `đang kết nối lại (lần n)`. Giữ nguyên `epoch` khi nối lại, để người đang nằm nghi ngã không bị quên.

**Phát hiện mất hình.** Không có khung mới trong 1,5 giây, hoặc các khung giống hệt nhau trong 5 giây (chỉ xét nguồn trực tiếp; so ảnh lấy mẫu `frame[::32, ::32]`, camera thật có nhiễu nên hầu như không giống hệt) thì chuyển trạng thái `mất tín hiệu` và hiện dải cảnh báo lớn.

**USB/Webcam.** Quét chỉ số 0 đến 5 bằng `CAP_DSHOW`, mỗi chỉ số tối đa 3 giây trong luồng phụ, bỏ qua camera đang dùng, đọc thử một khung để lấy độ phân giải thật. Khi mở để dùng thì xin MJPG 1280x720.

**File video.** Danh sách lấy từ thư mục `videos/`; kéo thả file vào web thì gửi bằng `PUT` thân thô, ghi theo từng khúc (không cần python-multipart), chỉ nhận `.mp4 .avi .mov .mkv`, tối đa 2 GB. Mở bằng `CAP_FFMPEG`, vì `CAP_MSMF` không đọc được từ thư mục có dấu [ĐO].
- Phát theo `CAP_PROP_POS_MSEC` cho đúng tốc độ thật. AI chậm thì bỏ khung, thời gian vẫn đúng.
- Tạm dừng thì đồng hồ video dừng theo, nên không đếm bất động khi đang tạm dừng.
- Hết video mà có người đang `NGHI_NGA`: giữ khung cuối và cho đồng hồ chạy tiếp tới khi đếm xong (tối đa 20 giây) rồi mới lặp. Clip ngã của URFD chỉ dài 2 đến 12 giây [TL], lặp ngay thì không bao giờ thấy báo động.

---

## 6. Lõi AI và bám người

**Mô hình (`pose.py`).**
- GPU: `yolo11s-pose.pt`, `imgsz=640`, `quantize=16` (FP16; tham số `half` cũ đã bị Ultralytics bỏ), đo được khoảng 10 ms/khung [ĐO]. Các tốc độ trong mục này đo bằng đúng cấu trúc mạng nhưng trọng số ngẫu nhiên và chưa có người trong hình, nên lúc chạy thật sẽ chậm hơn một chút.
- CPU: `imgsz=480`, `quantize=32`. Lúc khởi động đo 10 khung với bản `s`; dưới 12 FPS thì đổi sang `yolo11n-pose.pt`. Trên máy đích, bản `s` 34 ms và bản `n` 18 ms [ĐO]; máy yếu sẽ chậm hơn nhiều lần.
- Tên mô hình nằm trong cấu hình, để đổi sang `yolo26s-pose.pt` chỉ sửa một dòng (mAP pose 62,9 so với 58,9, tốc độ tương đương [TL]).
- Làm nóng bằng một ảnh giả trước khi nhận hình: lần gọi đầu tốn 1 đến 3,5 giây [ĐO].
- Gọi `model.track(frame, persist=True, tracker="bytetrack.yaml", classes=[0], conf=0.1, max_det=10, verbose=False)`. Giữ `conf=0.1`: ByteTrack cần cả khung có điểm thấp để nối người lúc đang ngã. Ngưỡng 0,35 chỉ áp cho **khớp**, không áp cho khung người.
- ByteTrack đếm bằng số khung hình, không phải giây. Mỗi 5 giây cập nhật `model.predictor.trackers[0].max_frames_lost = round(2.0 * fps_đo_được)`.

**Khớp hợp lệ.** Điểm tin cậy dưới 0,35 thì coi là không có (NaN). Không giữ lại vị trí cũ, vì khớp "đóng băng" trông giống người bất động.

**Lọc trung vị trước One-Euro.** Mỗi khớp lấy trung vị của 3 mẫu hợp lệ gần nhất (nếu chúng nằm trong 0,5 giây). One-Euro cố ý mở rộng khi khớp chạy nhanh, nên một khớp nhận nhầm chỗ trong đúng một khung sẽ lọt thẳng qua và thành đỉnh tốc độ giả. Thêm bước này, báo nhầm khi nằm xuống giường giảm từ 9% còn 3% mà tỉ lệ bắt ngã không đổi [MP]. Cái giá là trễ thêm một khung hình.

**One-Euro (`people.py`)**, một bộ cho 17 khớp của mỗi người, dùng `dt` thật giữa hai khung:

```
tốc độ dùng để chỉnh lọc = |dx| / L        (L: chiều dài thân, mục 7.1)
fc = min_cutoff + beta * |dx| / L          min_cutoff = 1.5 Hz, beta = 1.2, d_cutoff = 1.0 Hz
```

Phải chia cho `L`: nếu để đơn vị pixel, cùng một `beta` sẽ lọc khác nhau khi đổi độ phân giải hoặc khi người đứng xa gần. Khớp vắng quá 0,5 giây thì khởi tạo lại.

**Lịch sử theo thời gian.** Giữ mẫu của 6 giây gần nhất (chặn cứng 400 mẫu), **không** dùng `maxlen=90`: 90 khung là 3 giây ở 30 FPS nhưng là 9 giây ở 10 FPS, mọi ngưỡng sẽ lệch theo tốc độ máy.

**`HoldTimer`.** Mọi điều kiện "liên tục X giây" dùng chung lớp này:

```python
class HoldTimer:
    """Điều kiện đã giữ được bao lâu. Sai hoặc không có dữ liệu trong tối đa `gap` giây thì chưa tính là đứt."""

    def __init__(self, gap=0.5):
        self.gap, self.start, self.last = gap, None, None

    def update(self, t, ok):
        if self.last is not None and t - self.last > self.gap:
            self.start = self.last = None
        if ok:
            self.start = t if self.start is None else self.start
            self.last = t
        return 0.0 if self.start is None else self.last - self.start
```

Không cho đứt quãng thì chỉ một khung mất khớp là đồng hồ về 0; khi thử, lớp này đưa tỉ lệ bắt được gục chậm từ 25% lên khoảng 65% [MP]. Hàm trả về `last - start` chứ không phải `t - start`: nếu dùng `t`, một khung đúng duy nhất rồi sai liền 0,3 giây cũng bị tính là đã giữ 0,3 giây.

**Kế thừa hồ sơ khi đổi ID.** Người ngã làm khung bao đổi hình đột ngột nên tracker hay cấp ID mới. Khi có ID mới, tìm hồ sơ vừa mất trong 3 giây, tâm cách không quá 2,5·L, chọn cái gần nhất, và chuyển toàn bộ hồ sơ sang ID mới. Giao diện hiện "Người 1, 2, 3" theo hồ sơ, không theo ID của tracker.

**Dọn hồ sơ theo trạng thái.** `BINH_THUONG` và `CANH_BAO_SOM`: xóa khi mất quá 3 giây. `NGHI_NGA` và `BAO_DONG`: không xóa cho tới khi sự việc kết thúc. Prompt gốc vừa đếm bất động 3 giây vừa xóa ID mất 3 giây, nên có thể xóa hồ sơ đúng lúc sắp báo động.

---

## 7. Toán học và quyết định (`analyzer.py`)

Trục y của ảnh hướng xuống. Khớp COCO: mũi 0, vai 5-6, khuỷu 7-8, cổ tay 9-10, hông 11-12, gối 13-14, cổ chân 15-16. `P_s`, `P_h`, `P_a` là trung điểm vai, hông, cổ chân; chỉ còn một bên hợp lệ thì dùng bên đó.

`dốc(z)` là hệ số góc bình phương tối thiểu của `z` theo dấu thời gian thật trong 0,30 giây gần nhất. Ít hơn 3 mẫu thì nới tới 0,50 giây; vẫn thiếu thì trả 0. Không lấy hiệu hai đầu, vì khung hình Wi-Fi đến dồn cục.

### 7.1 Hồ sơ đứng của mỗi người

Gồm `L` (chiều dài thân, px), `H_dung` (chiều cao khung bao khi đứng), `h0` (độ cao hông tính bằng L, khởi tạo 1,84 theo tỉ lệ cơ thể [TL]), `y_san` (vạch sàn, theo cổ chân).

Cập nhật bằng EMA với `alpha = 1 - exp(-dt / 1.0)`, **chỉ khi đồng thời**: `θ < 25°`, `|v_roi| < 0,35`, `|P_s - P_h| > 0,8·L`, và nếu thấy cổ chân thì `(y_a - y_h)/L > 1,35`. Điều kiện `θ < 25°` một mình là không đủ: khi ngã dọc trục camera, θ vẫn khoảng 1° trong lúc thân trên ảnh co còn một phần ba [MP], nên `L` sẽ bị kéo sai.

Chân bị bàn ghế che: đặt `y_san = y_h + h0·L`, nhưng không cho vạch sàn tụt quá 0,3·L so với giá trị cũ, trừ khi người đó thẳng lưng và yên từ 5 giây trở lên. Người mới xuất hiện chưa có hồ sơ: dùng `|P_s - P_h|` của khung hiện tại thay cho `L` trong các điều kiện trên; giữ được 0,5 giây thì lấy trung vị của đoạn đó làm giá trị đầu và đặt `profile_ready = True`.

### 7.2 Các đại lượng

```
theta  = atan2(|x_s - x_h|, y_h - y_s)            độ, phạm vi 0..180, KHÔNG gập về 0..90
u      = (y_h - y_s) / L                          độ dựng thân: 1 đứng thẳng, 0 nằm ngang, âm là đầu thấp hơn hông
v_roi  = (dốc(y_h) - dốc(y_a)) / L                L/giây, dương là đang rơi; không thấy cổ chân thì bỏ dốc(y_a)
omega  = |dốc(theta)|                             độ/giây
hip_h  = (y_san - y_h) / (h0 * L)                 1 là hông ở độ cao đứng, 0 là hông sát sàn
H_r    = chiều cao khung bao / H_dung
R_bbox = W / H
E_post = trung bình theo khớp của hypot(s_x, s_y) / L, với s = (P84 - P16) / 2 của vị trí trong 1,0 giây
```

- **`u` là đại lượng quyết định**, vì nó đúng với mọi hướng ngã. Nếu gập θ về 0..90 như prompt gốc, ngã về phía camera (θ thật khoảng 179°) biến thành 1°, tức trông như đang đứng.
- **`theta`, `omega`, `R_bbox`, vận tốc đầu** vẫn tính, hiển thị và ghi vào nhật ký, nhưng không làm điều kiện báo ngã, vì chúng không tách được cúi nhanh với ngã thật [MP]:

| Đỉnh đo được (phân vị 5 đến 95) | Cúi nhặt đồ | Ngã cứng người hoặc khuỵu gối |
|---|---|---|
| Vận tốc đầu | 3,9 đến 6,6 L/s | 3,4 đến 9,8 L/s |
| `omega` | 197 đến 593 độ/giây | 88 đến 563 độ/giây; ngã ra xa camera chỉ khoảng 110, gần bằng nhiễu lúc đứng yên (86) |
| Vận tốc **hông** `v_roi` | **0,3 đến 1,1 L/s** | **2,2 đến 4,8 L/s** |

- **`E_post`** đo độ phân tán vị trí chứ không cộng dịch chuyển từng khung, vì tổng dịch chuyển tăng theo FPS và nhiễu nên không bao giờ về gần 0. Dùng phân vị thay cho độ lệch chuẩn để vài khung khớp nhảy lung tung không bị coi là cử động: khi nhiễu nặng, thời gian báo đỏ giảm từ 9 còn 5 giây [MP]. Cần ít nhất 5 khớp có mặt từ 60% số khung; không đủ thì `E_post` là "không rõ" và được tính như bất động.

### 7.3 Phát hiện ngã

```
CHÂN_KHUẤT = trong 1 giây gần nhất, dưới 50% số khung có ít nhất một khớp gối hoặc cổ chân hợp lệ
NẰM        = u <= 0.15  hoặc  (u <= 0.50 và (H_r <= 0.50 hoặc CHÂN_KHUẤT))
ĐỨNG_DẬY   = u >= 0.75 và hip_h >= 0.75
```

Điều kiện chung: `profile_ready`, hông không nằm trong vùng nghỉ, người không nằm trong vùng bỏ qua (mục 7.5).

| Từ | Sang | Khi |
|---|---|---|
| Bình thường, Cảnh báo sớm | `NGHI_NGA` | **N1, ngã nhanh:** `NẰM` và `hip_h <= 0.65` giữ 0,3 giây, và có `v_roi >= V_FALL` trong khoảng từ 1,5 giây trước đến 0,8 giây sau lúc bắt đầu nằm |
| như trên | `NGHI_NGA` | **N2, gục chậm:** `NẰM` và `hip_h <= 0.35` giữ 10 giây (`gap = 1.0`) |
| như trên | `NGHI_NGA` | **N3, rơi rồi mất dấu:** `v_roi >= V_FALL` rồi mất người trong vòng 1,0 giây, khung bao cuối không chạm mép ảnh |
| `NGHI_NGA` | `BINH_THUONG` | `ĐỨNG_DẬY` giữ 1,0 giây (`gap = 0.3`), hoặc người dùng bấm "Không sao" |
| `NGHI_NGA` | `BAO_DONG` | **Đ1:** `E_post < 0.08` giữ đủ `immobile_seconds`. Lý do "bất động" |
| `NGHI_NGA` | `BAO_DONG` | **Đ2:** đã ở `NGHI_NGA` quá `max(10, 3 × immobile_seconds)` giây mà chưa đứng dậy. Lý do "còn cử động nhưng không tự đứng dậy được" |
| `NGHI_NGA` | `BAO_DONG` | **Đ3:** mất dấu hoặc mất hình đủ 10 giây. Lý do "mất dấu sau khi ngã" |
| `BAO_DONG` | `BINH_THUONG` | `ĐỨNG_DẬY` giữ 2,0 giây (`gap = 0.3`), hoặc người dùng bấm "Đã kiểm tra" |

- **Cử động không hủy báo động; chỉ đứng dậy mới hủy.** Đây là thay đổi quan trọng nhất so với prompt gốc: người ngã đau thường quằn quại hoặc cố bò, và luật "E_post tăng lại thì về bình thường" sẽ bỏ rơi đúng người đó.
- Lúc không thấy người trong hình thì tạm ngừng xét Đ1 và Đ2, chỉ xét Đ3; nếu không, "không rõ" sẽ bị tính là bất động và báo đỏ quá sớm.
- N1 buộc đỉnh tốc độ phải trùng lúc đổ người, để nhiễu khung xương khi đang ngủ không thành cú ngã.
- Đã bấm "Không sao" hoặc "Đã kiểm tra" mà người đó vẫn nằm: không báo lại cho tới khi họ đứng dậy một lần.
- `NGHI_NGA` tự hủy thì chỉ ghi vào `app.log`, không tạo sự kiện trong nhật ký.
- **Cooldown 15 giây chỉ chặn clip và nhật ký trùng, không bao giờ chặn còi.** Trong 15 giây sau khi rời `BAO_DONG` mà ngã lại thì còi vẫn hú, sự kiện cũ tăng `count`.
- Trạng thái chung trên giao diện là mức nặng nhất trong mọi người.

### 7.4 Cảnh báo sớm (vàng, không hú còi)

Chỉ chấm khi đang đi: trong cửa sổ 4,0 giây có từ 80% mẫu `u > 0.6` và `hip_h > 0.8`; hông đi được ít nhất 1,0·L hoặc `L` đổi từ 12% trở lên; FPS từ 8; khung bao cao từ 120 px và không chạm mép.

**Độ lắc ngang.** Làm khớp `x_h(t)`, `y_h(t)` bằng đa thức **bậc 2** theo thời gian; lấy phần dư, chiếu lên phương vuông góc với trục chính của quỹ đạo (thành phần chính thứ nhất), chia cho `L` từng khung; `S` là độ lệch chuẩn. Ngưỡng `S_WARN = 0.06 × 1.25^(6 − mức)`, với mức 1 đến 10 trên thanh trượt, mặc định 6. Bậc 2 là đủ để rẽ góc và quay đầu không bị coi là loạng choạng: đường thẳng như prompt gốc vượt ngưỡng ở 51% lần rẽ góc và 70% lần quay đầu, cách này 0% [MP]. Không thêm bộ lọc "đổi hướng thì bỏ qua": đã thử, nó không giảm báo nhầm mà làm mất khoảng một phần tư số ca loạng choạng thật [MP].

**Lệch tay.** Vị trí cổ tay trừ vai cùng bên; biên độ `A = P90 − P10` trên trục dao động lớn hơn; `AI_tay = |A_T − A_P| / max(A_T, A_P)`. Chỉ chấm khi mỗi cổ tay hợp lệ từ 70% số khung và `max(A) >= 0.20·L`. Ngưỡng 0,50.

**Lệch chân.** Độ cao cổ chân trừ hông, trục dọc, công thức như trên, cần `max(A) >= 0.15·L`. Ngưỡng 0,40.

Vào vàng khi vượt ngưỡng liên tục 2,0 giây; ra khi dưới 0,8 lần ngưỡng trong 3 giây. Mỗi lý do ghi nhật ký tối đa một lần mỗi 30 giây.

Hai lý do vàng khác:
- **Ngồi sụp rất nhanh:** `v_roi >= 1.4 × V_FALL` và 1 giây sau vẫn `hip_h <= 0.45` mà không `NẰM`. Ngã ngồi và ngồi phịch xuống ghế gần như giống nhau trên ảnh 2D, nên chỉ nhắc chứ không hú còi.
- **Đang nằm, chưa rõ lý do:** `NẰM` 10 giây khi `profile_ready` còn sai (ví dụ mở phần mềm lúc đã có người nằm), ngoài vùng nghỉ.

### 7.5 Vùng do người dùng vẽ

Đa giác theo tọa độ chuẩn hóa 0..1, vẽ bằng cách bấm các góc ngay trên hình:
- `nghi`: giường, sofa, chiếu, đệm dưới sàn. Hông ở trong vùng thì không xét N1, N2, N3.
- `bo_qua`: tivi, gương, cửa sổ. Người có tâm khung bao ở trong vùng thì bỏ hẳn.

Cú ngã xảy ra ngay trong vùng đã vẽ sẽ **không được báo**, nên phải vẽ sát mép giường, không trùm ra sàn. Giao diện nói rõ điều này lúc vẽ.

### 7.6 Cổng cắm mô hình học sâu

```python
class SequenceClassifier(Protocol):
    name: str
    def predict(self, x: np.ndarray) -> dict[str, float]:
        """x: float32 (T=60, V=17, C=3), 3 giây lấy mẫu đều 20 Hz. Trả về {"nga": p, "loang_choang": p}."""
```

- `FallStrokeAnalyzer.build_sequence(person)` dựng tensor này từ lịch sử, nên mô hình cắm thêm không cần biết gì về camera hay giao diện.
- `C = (x, y, conf)`, tọa độ trừ `P_h` của khung cuối rồi chia `L`; khớp vắng thì cả ba số bằng 0. Lấy mẫu đều bằng nội suy tuyến tính vì FPS thật thay đổi.
- Lúc khởi động, nếu có `plugins/sequence_model.py` thì nạp và gọi hàm `load()` của nó. Không có thì chạy như thường. Lỗi khi nạp hoặc khi dự đoán chỉ ghi log và tắt cổng này, không làm dừng giám sát.
- Chạy mỗi 0,5 giây cho mỗi người. `p("nga") >= 0.8` là thêm một đường vào `NGHI_NGA`; `p("loang_choang") >= 0.8` là thêm một lý do vàng. Mô hình **không được phủ quyết** luật vật lý và không được tự đưa thẳng lên `BAO_DONG`.
- Ghi trong hướng dẫn cho người huấn luyện: trích khung xương từ video của URFD, Le2i, UP-Fall, NTU RGB+D (A42 loạng choạng, A43 ngã, A44 đến A48 các dấu hiệu đau/nôn [TL]) bằng **chính** `pose.py` và bộ lọc này. Khung xương Kinect 25 khớp có sẵn của NTU khác thứ tự và khác kiểu nhiễu.

### 7.7 Giới hạn đã biết, phải ghi trong hướng dẫn

- Loạng choạng thấy rõ nhất khi đi dọc hoặc chéo theo hướng nhìn của camera, kém hơn khi đi ngang khung hình (bảng ở phụ lục). Lệch tay thì ngược lại, cần góc chéo hoặc ngang. Vì vậy hướng dẫn đặt camera **chéo 30 đến 45° so với lối đi**, cao 1,8 đến 2 m.
- Lắc nhẹ dưới khoảng 20 cm thường không bắt được, trừ khi đi thẳng về phía camera. Cảnh báo vàng cần ít nhất 6 giây đi liên tục (cửa sổ 4 giây cộng 2 giây giữ).
- Không vẽ vùng giường thì khoảng 3% lần nằm xuống giường bị báo nhầm, khung xương nhiễu nặng thì tới 8% [MP].
- Hông bị che hoàn toàn thì không tính được tốc độ rơi, nên có thể sót cú ngã.
- Ngã ngồi (mông chạm sàn, lưng vẫn thẳng) chỉ lên cảnh báo vàng.
- Gục chậm quay lưng vào tường, thân vẫn dựng, trông giống ngồi nghỉ.
- Tối, ngược sáng, hoặc người cao dưới 120 px trên ảnh thì khung xương không đáng tin.

### 7.8 Bảng hằng số (`config.py`)

| Tên | Mặc định | Chỉnh trên web | Tên | Mặc định |
|---|---|---|---|---|
| `V_FALL` | 1,8 L/s (khoảng 0,9 m/s) | 1,0 đến 4,0, bước 0,1 | `E_STILL` | 0,08 |
| `immobile_seconds` | 3,0 giây | 1 đến 15, bước 0,5 | `WIN_E` | 1,0 giây |
| `sway_level` | 6 (S = 0,06) | 1 đến 10 | `T_SLOW` | 10 giây |
| `siren_on` | bật | bật/tắt | `WIN_GAIT`, `T_WARN` | 4,0 và 2,0 giây |
| `CONF_KPT` | 0,35 | | `AI_TAY`, `AI_CHAN` | 0,50 và 0,40 |
| `WIN_V` | 0,30 giây | | `RING_S`, `CLIP_FPS` | 20 giây, 15 |
| `U_NAM`, `U_DAO` | 0,50 và 0,15 | | `JPEG_Q`, `MAX_SIDE` | 80, 1280 px |
| `HIP_THAP`, `HIP_SAN` | 0,65 và 0,35 | | `COOLDOWN_S` | 15 giây |
| `U_DUNG`, `HIP_DUNG` | 0,75 và 0,75 | | `FPS_MIN` | 8 |

Các con số khác ở mục 5 đến 8 cũng đặt tên trong `config.py`, không viết rải trong mã.

`V_FALL = 1,8` là khoảng 0,9 m/s tính trung bình trong 0,3 giây; mốc tức thời trong nghiên cứu của Bourke (2008) là 1,3 m/s [TL]. Giá trị này chọn trên 70 video URFD: ở 2,0 bắt được 22 trên 30 cú ngã, ở 1,8 được 25; xuống 1,4 thêm một cú nhưng báo nhầm tăng từ 5 lên 9 trên 40 [ĐO]. Theo mô phỏng ban đầu (công thức cũ, mục 14), hạ xuống 1,5 thì 30 đến 50% số lần ngồi cúi buộc giày hoặc nằm xuống giường chưa vẽ vùng bị báo nhầm; nâng lên 2,5 thì bỏ sót khoảng 15% số cú ngã cứng người [MP]. Chú thích cạnh thanh trượt phải nói được ý này bằng lời đời thường. Các ngưỡng khác lấy từ mô phỏng, nên coi là điểm khởi đầu và phải chỉnh lại bằng video thật (`evaluate.py`).

---

## 8. Clip bằng chứng (`recorder.py`)

- `RingBuffer`: 20 giây JPEG ở 15 FPS, khoảng **26 MB**. Để so sánh, 5 giây hình thô 1080p 30 FPS là 933 MB [ĐO]. Dùng lại đúng JPEG đã nén cho web.
- **Neo clip theo lúc ngã, không theo lúc báo đỏ.** Báo đỏ đến sau khi bắt đầu ngã khoảng 5 giây [MP], nên clip "5 giây trước báo động" của prompt gốc cắt mất đúng cú ngã, và kéo thanh bất động lên 10 giây thì mất hẳn. Khi vào `NGHI_NGA`, tạo `PendingClip(t_nga)` giữ tham chiếu các khung từ `t_nga − 5`, thu tiếp tới `t_nga + 5`. Hủy nghi ngã thì bỏ; lên `BAO_DONG` thì chuyển cho `ClipWriterThread`. `t_nga` là lúc đạt đỉnh tốc độ (N1, N3) hoặc 10 giây trước khi vào nghi ngã (N2).
- Lấy mẫu lại về đúng 15 FPS theo dấu thời gian (mỗi nhịp lấy khung gần nhất trước đó), để clip không bị tua nhanh hay chậm khi FPS dao động.
- Lệnh ghi, đã phát được trong cả Chrome và Edge [ĐO], 10 giây 720p mất khoảng 0,5 giây:

```
ffmpeg -y -loglevel error -f mjpeg -framerate 15 -i pipe:0 -an
  -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_range=tv,format=yuv420p"
  -c:v libx264 -preset veryfast -crf 26 -color_range tv -movflags +faststart -f mp4 <id>.mp4.part
```

  Gọi qua `subprocess` với `imageio_ffmpeg.get_ffmpeg_exe()`, đẩy các JPEG nối nhau vào stdin, cờ `CREATE_NO_WINDOW`, thêm `-threads 2`, **không hạ mức ưu tiên** (khi CPU kín tải, ffmpeg ưu tiên thấp chưa xong sau hơn 35 giây; mức thường xong trong khoảng 3 giây mà AI vẫn giữ 25 FPS [ĐO]), xong thì `os.replace` thành `.mp4`. Phần `scale` giữ kích thước chẵn, vì libx264 từ chối kích thước lẻ [ĐO].
- Không dùng `cv2.VideoWriter`: `mp4v` ghi được nhưng Chrome và Edge không phát; `avc1` lỗi thiếu OpenH264, hoặc lỗi khi đường dẫn có dấu [ĐO].
- File JSON của sự kiện được đưa vào hàng đợi ghi ngay khi lên đỏ với `clip_status: "dang_ghi"`, cập nhật sau. Mất điện giữa chừng vẫn còn nhật ký; lúc khởi động, sự kiện còn mở từ lần trước được đóng với `ended_by: "tat_may"`.
- Tổng `alerts/` tối đa 2 GB, vượt thì xóa sự kiện cũ nhất. Ổ đĩa còn dưới 1 GB thì ngừng ghi clip và báo lên giao diện; còi vẫn hoạt động.

**Đường dẫn có dấu.** Thư mục dự án có dấu tiếng Việt, nên không dùng `cv2.imread`/`cv2.imwrite` với đường dẫn (trả `None`/`False` mà không báo lỗi [ĐO]); dùng `cv2.imencode` rồi `Path.write_bytes`, và `np.fromfile` rồi `cv2.imdecode`.

---

## 9. Web

### 9.1 API

Chỉ lắng nghe `127.0.0.1`. Kiểm tra `Host` thuộc `127.0.0.1`/`localhost`; mọi yêu cầu khác `GET` và mọi WebSocket phải có `Origin` của chính trang này. Lý do: một trang web lạ đang mở trong trình duyệt có thể gửi lệnh tới localhost để tắt còi.

| Phương thức | Đường dẫn | Việc |
|---|---|---|
| GET | `/`, `/static/*` | Giao diện |
| GET | `/api/health` | `{"app":"te-nga","version":"1.0","device":"cuda:0","model":"yolo11s-pose.pt","infer_alive":true}` |
| GET | `/api/video_feed` | MJPEG. Generator `async`, chờ khung mới, thoát khi khách ngắt kết nối |
| WS | `/ws/telemetry` | JSON 10 lần/giây (9.2); khách gửi lại trạng thái âm thanh |
| GET | `/api/cameras/scan` | `[{"index":0,"width":1280,"height":720}]` |
| POST | `/api/source` | `{"type":"url","value":"http://...","rotate":0}`; `type` là `url`, `usb`, `file`. Lỗi trả 400 `{"loi":"..."}` |
| POST | `/api/source/stop`, `/api/playback` | Dừng; `{"paused":false,"loop":true}` |
| GET, PUT | `/api/videos`, `/api/videos/{ten}` | Danh sách; tải lên |
| GET, PATCH | `/api/config` | Đọc; sửa một phần, có hiệu lực ngay |
| POST | `/api/config/reset` | Trả 4 thanh trượt về mặc định, giữ nguồn hình và vùng đã vẽ |
| GET | `/api/events?limit=100` | Nhật ký mới nhất trước |
| POST | `/api/persons/{no}/ack` | "Không sao" (đang `NGHI_NGA`) hoặc "Đã kiểm tra" (đang `BAO_DONG`). Theo số người, vì lúc nghi ngã chưa có sự kiện nào |
| GET | `/api/events/{id}/clip` | `FileResponse` (hỗ trợ Range để tua) |
| POST | `/api/open-alerts-folder` | `os.startfile` đúng thư mục `alerts/`, không nhận tham số |

`{id}` và `{ten}` phải khớp mẫu cho phép và nằm trong đúng thư mục sau khi `resolve()`. `uvicorn` chạy 1 tiến trình, `timeout_graceful_shutdown=2` để luồng MJPEG không giữ chương trình lại khi tắt.

### 9.2 Lược đồ dữ liệu

**Telemetry** (mọi số thực đi qua `safe_float`: NaN/vô cực thành `null`; dùng `json.dumps(..., allow_nan=False)`. Một giá trị NaN lọt ra sẽ làm `JSON.parse` của trình duyệt báo lỗi và giao diện đứng hình [ĐO]):

```json
{
  "seq": 1024,
  "overall": "NGHI_NGA",
  "source": {"type": "url", "label": "IP Webcam 192.168.1.5", "status": "dang_chay", "frame_age_s": 0.03, "paused": false},
  "perf": {"fps_in": 29.8, "fps_ai": 29.5, "latency_ms": 38, "device": "RTX 5050", "low_fps": false},
  "persons": [{
    "no": 1, "state": "NGHI_NGA", "reason": "nga_nhanh", "countdown_s": 2.1, "profile_ready": true,
    "theta": 78.2, "u": 0.12, "v_roi": 0.4, "v_roi_max10s": 3.1, "omega": 12.0, "hip_h": 0.21, "e_post": 0.031,
    "sway": null, "ai_tay": null, "ai_chan": null
  }],
  "alarm": {"active": false, "event_id": null},
  "last_event_id": "20261224-134502-P1"
}
```

**Sự kiện** `alerts/20261224-134502-P1.json` (mỗi sự kiện một file, nên hỏng một file không mất cả nhật ký):

```json
{
  "schema": 1, "id": "20261224-134502-P1", "level": "BAO_DONG", "reason": "bat_dong", "person_no": 1, "count": 1,
  "fall_at": "2026-12-24T13:45:02+07:00", "alarm_at": "2026-12-24T13:45:07+07:00", "ended_at": null, "ended_by": null,
  "source": "IP Webcam 192.168.1.5",
  "metrics": {"v_roi_max": 3.4, "v_dau_max": 5.1, "omega_max": 240.0, "theta_max": 88.0, "u_min": 0.05, "hip_h_min": 0.12, "bbox_ratio": 2.6, "fps_ai": 29.1},
  "thresholds": {"v_fall": 1.8, "immobile_seconds": 3.0},
  "clip": "20261224-134502-P1.mp4", "clip_status": "san_sang"
}
```

**Các mã được phép** (giao diện dịch sang tiếng Việt, mã lạ thì hiện nguyên văn chứ không lỗi):

| Trường | Giá trị |
|---|---|
| `state`, `level` | `BINH_THUONG`, `CANH_BAO_SOM`, `NGHI_NGA`, `BAO_DONG` |
| `overall` | như trên, thêm `KHONG_GIAM_SAT`. Lấy mức cao nhất theo thứ tự: `BAO_DONG`, `NGHI_NGA`, `KHONG_GIAM_SAT`, `CANH_BAO_SOM`, `BINH_THUONG` |
| `reason` của `NGHI_NGA` | `nga_nhanh`, `guc_cham`, `mat_dau`, `mo_hinh` |
| `reason` của `BAO_DONG` | `bat_dong`, `khong_dung_day`, `mat_dau` |
| `reason` của `CANH_BAO_SOM` | `loang_choang`, `lech_tay`, `lech_chan`, `ngoi_sup`, `nam_lau`, `mo_hinh` |
| `source.status` | `chua_chon`, `dang_mo`, `dang_chay`, `tam_dung`, `mat_tin_hieu`, `dang_noi_lai` |
| `clip_status` | `dang_ghi`, `san_sang`, `loi`. Sự kiện vàng không có clip: `clip` và `clip_status` là `null` |
| `ended_by` | `dung_day`, `nguoi_dung`, `doi_nguon`, `tat_may`; `null` khi còn mở |

`KHONG_GIAM_SAT` dùng khi chưa chọn nguồn, đang tạm dừng, mất tín hiệu, hoặc luồng AI ngừng quá 3 giây. Tuyệt đối không hiện "BÌNH THƯỜNG" màu xanh trong lúc phần mềm thật ra không nhìn thấy gì.

**Cấu hình** `data/config.json` (ghi ra file tạm rồi `os.replace`; file hỏng thì đổi tên thành `.bad` và dùng mặc định):

```json
{
  "schema": 1, "v_fall": 1.8, "immobile_seconds": 3.0, "sway_level": 6, "siren_on": true, "sharpness": 5,
  "source": {"type": "url", "value": "http://192.168.1.5:8080/video", "rotate": 0}, "loop": true,
  "zones": [{"kind": "nghi", "points": [[0.55, 0.40], [0.95, 0.40], [0.95, 0.75], [0.55, 0.75]]}],
  "model_gpu": "yolo11s-pose.pt", "model_cpu": "auto", "max_alerts_gb": 2
}
```

### 9.3 Giao diện

- **Màn hình mở đầu**: nút lớn **"BẮT ĐẦU GIÁM SÁT"**. Cú bấm này bắt buộc phải có, vì Chrome và Edge để `AudioContext` ở trạng thái `suspended` cho tới khi người dùng bấm vào trang [ĐO]. Không có nó thì còi im lặng đúng lúc cần. Việc giám sát không chờ cú bấm này: có nguồn hình đã lưu thì phần mềm chạy ngay khi mở, và còi dự phòng phía máy lo phần âm thanh. Nếu sau này âm thanh lại bị chặn, hiện dải đỏ "Còi đang bị trình duyệt chặn, bấm vào đây để bật".
- **Đầu trang**: trạng thái chung to rõ, luôn gồm màu, biểu tượng và chữ (không chỉ màu): BÌNH THƯỜNG (xanh), CẢNH BÁO SỚM (vàng, kèm lý do như "Dáng đi bất thường"), NGHI NGÃ kèm số giây đếm ngược (cam), BÁO ĐỘNG KHẨN CẤP (đỏ), KHÔNG GIÁM SÁT (xám, kèm lý do). Khi người dùng tắt còi thì luôn hiện chữ "CÒI ĐANG TẮT". Bên cạnh là kết nối camera, FPS, thiết bị.
- **Giữa trang**: hình trực tiếp. Dưới hình là các số đo kèm vạch ngưỡng: Góc thân, Tốc độ rơi (và mức cao nhất 10 giây qua, để người dùng tự chỉnh ngưỡng), Độ lắc ngang, FPS.
- **Cột phải**: 3 thẻ nguồn hình (Wi-Fi, USB/Webcam, File video có Tạm dừng và Lặp), nút Xoay hình, nút "Vẽ vùng giường/sofa" và "Vẽ vùng bỏ qua", 3 thanh trượt và công tắc còi (mỗi mục một câu giải thích đời thường), nút "Khôi phục mặc định", nút "Thử còi".
- **Khi nghi ngã**: nút lớn "Không sao". **Khi báo động**: khung lớn với nút "Đã kiểm tra" và dòng "Cần giúp thì gọi 115".
- **Khay dưới**: nhật ký theo giờ, bấm để xem clip trong hộp thoại, nút "Mở thư mục lưu clip".
- **Mất liên lạc**: quá 3 giây không có telemetry thì hiện dải xám "MẤT KẾT NỐI VỚI CHƯƠNG TRÌNH, HIỆN KHÔNG GIÁM SÁT", tự nối lại, và nạp lại luồng hình.
- Còi: một `OscillatorNode` chạy liên tục, tần số lượn 600 đến 1200 Hz nhờ một LFO. Không hú bằng `setInterval`, vì tab bị ẩn thì bộ đếm giờ chỉ được chạy mỗi giây hoặc mỗi phút một lần [TL].
- **Còi dự phòng phía máy**: nếu không có trang nào xác nhận âm thanh đang chạy (đã đóng tab, bị chặn), `pipeline.py` phát `data/siren.wav` bằng `winsound` với `SND_FILENAME | SND_ASYNC | SND_LOOP`. `winsound` có sẵn trong Python nên không phải cài gì; file wav tự sinh bằng module `wave`.
- Chữ từ ngoài vào (tên camera, tên file) chèn bằng `textContent`. Font `Segoe UI`. Không gọi ra Internet.

### 9.4 Vẽ lên hình (`overlay.py`)

Khung xương và đuôi hông 3 giây vẽ bằng OpenCV, màu theo trạng thái. **Chữ tiếng Việt không vẽ bằng `cv2.putText`**: kết quả là `BÁO Đ?NG KH?N C?P` [ĐO]. Dùng Pillow với `segoeuib.ttf` tạo sẵn từng nhãn, giữ trong bộ nhớ đệm (tối đa 64 nhãn) rồi dán vào hình. Dán nhãn có sẵn tốn 0,006 ms, còn cho Pillow vẽ lên cả khung tốn 15,8 ms mỗi khung [ĐO].

---

## 10. Cài đặt và chạy

**Hai file `.bat`** chỉ chứa ký tự ASCII và xuống dòng CRLF. Ghi bằng Python với `newline="\r\n"` rồi kiểm lại từng byte: nếu xuống dòng kiểu LF, `goto` của cmd hỏng ở một số vị trí (6/300 vị trí nhãn khi thử, CRLF là 0/300) [ĐO]. Lời nhắn tiếng Việt để `setup_env.py` in, sau `chcp 65001` và `set PYTHONUTF8=1`; thiếu `PYTHONUTF8` thì `print` tiếng Việt có thể làm sập chương trình trên console mã cp1252 [ĐO].

**`setup.bat`**: thử lần lượt `py -3.12`, `py -3.13`, `py -3.11`, `python`, và chỉ nhận khi chạy được đoạn kiểm tra phiên bản và 64-bit (lệnh `python` trên máy chưa cài có thể chỉ là lối tắt mở Microsoft Store). Tạo `.venv`, rồi gọi `scripts/setup_env.py`, file này:
1. Kiểm tra đường dẫn dự án dài tối đa 110 ký tự (máy đích đang tắt Long Paths, và file dài nhất trong `.venv` cần thêm khoảng 145 ký tự [ĐO]) và ổ đĩa trống từ 10 GB.
2. Chọn và cài torch theo mục 2, báo trước dung lượng tải (bản GPU 2,75 GB, bản CPU 0,11 GB [ĐO]), rồi cài `requirements.txt`.
3. Thử GPU thật; lỗi thì chuyển sang bản CPU.
4. Tải `yolo11s-pose.pt` và `yolo11n-pose.pt` vào `models/`, nạp thử và chạy một ảnh.
5. In tổng kết. Chạy lại lần nữa thì bỏ qua bước đã xong.

**`run.bat`**: chưa có `.venv` thì gọi `setup.bat`. Đặt `YOLO_OFFLINE=1` (tắt luôn việc Ultralytics gửi thống kê ẩn danh ra Google Analytics, vốn bật sẵn [ĐO]), `YOLO_AUTOINSTALL=0`, `YOLO_CONFIG_DIR=data\ultralytics`, rồi chạy `.venv\Scripts\python.exe -m app.main`. Lỗi thì dừng lại để người dùng đọc được.

**`app.main`**: cổng 8000 đang bận thì hỏi `/api/health`; nếu là chính phần mềm này thì chỉ mở trình duyệt rồi thoát (người dùng bấm đúp hai lần), nếu là phần mềm khác thì thử 8001 đến 8010. Mở trình duyệt khi server đã lắng nghe; trong lúc nạp mô hình, giao diện hiện "Đang khởi động AI".

**`HUONG_DAN_NHANH.md`** gồm: cài IP Webcam (Android) và DroidCam (Android, iPhone), tìm địa chỉ IP, cách chọn nguồn; đặt camera chéo 30 đến 45°, cao 1,8 đến 2 m, thấy cả bàn chân; vẽ vùng giường; 4 động tác tự kiểm tra với kết quả mong đợi (bảng dưới); xử lý lỗi thường gặp (khác Wi-Fi, mạng khách chặn thiết bị thấy nhau, điện thoại tắt màn hình); giới hạn ở mục 1 và 7.7. Ghi rõ: *diễn ngã trên nệm, không nhờ người cao tuổi hay người có bệnh diễn.*

| Động tác | Kết quả đúng |
|---|---|
| Cúi nhặt đồ nhanh | Vẫn xanh |
| Nằm xuống giường chậm, trong vùng đã vẽ | Vẫn xanh |
| Đi chậm về phía camera, lắc sang hai bên hơn 20 cm, khoảng 8 giây | Vàng |
| Giả ngã lên nệm, nằm yên | Cam trong khoảng 1,5 giây, đỏ và có còi sau khoảng 5 giây; clip thấy trọn cú ngã |

---

## 11. Kiểm thử và nghiệm thu

Dùng `unittest` có sẵn, không thêm thư viện. Mỗi test phải chạy thật và dán kết quả vào `HANDOFF.md`. Các tỉ lệ dưới đây tính trên 100 lần mô phỏng cho mỗi động tác, hạt giống ngẫu nhiên cố định; chia việc cho nhiều tiến trình để cả bộ test logic chạy trong khoảng một phút.

| Hạng mục | Đạt khi |
|---|---|
| Ngã nhanh các hướng (cứng người, khuỵu gối, chân bị bàn che), 8 đến 30 FPS, có nhiễu và mất khớp | Gộp lại từ 95% lên `BAO_DONG`, không kiểu nào dưới 90% |
| Ngã rồi còn cử động | Từ 95% lên `BAO_DONG`, trong 12 giây |
| Gục chậm | Từ 50% (mô phỏng đạt 56 đến 72%) |
| Cúi nhặt đồ, cúi lâu, ngồi ghế, ngồi phịch, ngồi bệt, ngồi xổm nhặt đồ, đi lại gần | Không quá 1% lên `BAO_DONG` |
| Ngồi xổm lâu, ngồi cúi buộc giày | Không quá 10% |
| Nằm giường trong vùng nghỉ | 0% |
| Đi thẳng (lắc tự nhiên tới 5 cm), rẽ góc, quay đầu | Không quá 1% cảnh báo loạng choạng |
| Đi loạng choạng 8 giây, lắc 20 đến 30 cm, theo hướng dọc và chéo | Từ 80% lên vàng |
| Mất khớp một khung, đổi ID giữa lúc ngã, mất dấu sau khi rơi, tạm dừng video, lặp video, bấm "Đã kiểm tra" khi vẫn nằm | Đúng như mục 5 đến 7 |
| Camera giả (server MJPEG) ngừng gửi 20 giây rồi gửi lại | Báo mất hình trong 2 giây, tự nối lại trong 8 giây sau khi có hình, không sập |
| Clip | H.264, yuv420p, kích thước chẵn, `moov` đứng trước `mdat`, dài 10 ± 0,3 giây, có lúc ngã, phát được trong Chrome và Edge |
| RAM | Chạy liên tục 10 phút: tăng dưới 50 MB sau phút đầu |
| Tốc độ trên máy đích | Từ 25 FPS với nguồn 30 FPS; trễ xử lý dưới 150 ms |
| Giao diện | Không lỗi console, không yêu cầu nào ra ngoài `127.0.0.1` |

`evaluate.py <thư mục>` đọc video `.mp4`, `.avi` trong hai thư mục con `nga/` và `sinh_hoat/`, in tỉ lệ bắt được, tỉ lệ báo nhầm và danh sách clip sai. Tính cả `NGHI_NGA` là đã bắt được, vì nhiều clip hết trước khi đếm xong. Số liệu trên video thật thay thế số liệu mô phỏng.

---

## 12. Thứ tự giao mã

1. `app/__init__.py`, `config.py`, `people.py`, `analyzer.py`, `tests/synth.py`, `tests/test_logic.py`. Phần này chỉ cần NumPy. Chạy test logic trước khi làm tiếp, vì đây là phần quyết định đúng sai của cả hệ thống.
2. `requirements.txt`, `scripts/setup_env.py`, `setup.bat`, `run.bat`. Cài thật.
3. `camera.py`, `pose.py`, `overlay.py`, `recorder.py`, `pipeline.py`.
4. `main.py`, `web/`.
5. `tests/test_system.py`, `scripts/evaluate.py`, `HUONG_DAN_NHANH.md`.
6. Chạy toàn bộ mục 11, cập nhật `HANDOFF.md`, báo kết quả gồm cả phần chưa đạt.

---

## 13. Lỗ hổng của prompt gốc và cách xử lý

| # | Lỗ hổng | Bằng chứng | Xử lý ở mục |
|---|---|---|---|
| **Bỏ sót hoặc báo nhầm** | | | |
| 1 | Ngã dọc trục camera: θ gập về khoảng 1°, `W/H` dưới 1,15, trông như đang đứng | Prompt gốc chỉ bắt 70 đến 75% cú ngã nhanh, bản mới 96 đến 99% [MP] | 7.2, 7.3 |
| 2 | "E_post tăng lại thì tự hủy": nạn nhân còn cử động thì không ai được báo | 0% so với 99% [MP] | 7.3 |
| 3 | Xóa ID sau 3 giây trong khi đếm bất động cũng 3 giây; ngã dễ làm đổi ID | Mâu thuẫn trong prompt | 6 |
| 4 | Vận tốc đầu và ω khi cúi nhanh cũng cao như ngã thật | 98% lần cúi nhặt đồ nháy cam nếu xét cả đầu [MP] | 7.2 |
| 5 | Gục chậm, kiểu hay gặp khi mất ý thức, không có đỉnh vận tốc | 0 đến 3% so với 65% [MP] | 7.3 (N2) |
| 6 | "Liên tục X giây" bị một khung lỗi đưa về 0 | 25% lên khoảng 65% khi sửa [MP] | 6 (`HoldTimer`) |
| 7 | Bộ đệm 90 **khung**, không phải 3 **giây** | 10 FPS thành 9 giây | 6 |
| 8 | Chiều dài thân chuẩn bị kéo sai khi ngã dọc trục | Thân trên ảnh co còn 0,32 mà θ vẫn 1° [MP] | 7.1 |
| 9 | Khớp đường thẳng coi rẽ góc, quay đầu là loạng choạng | 51% và 70% vượt ngưỡng, bản mới 0% [MP] | 7.4 |
| 10 | Lệch tay: tay khuất khi đi ngang; đi thẳng về camera thì chỉ còn nhiễu | Biên độ 0,13 L so với 0,5 đến 0,7 L [MP] | 7.4 |
| 11 | Khớp bị bàn ghế che | Vẫn bắt được 99% khi mất cả gối và cổ chân [MP] | 6, 7.1, 7.3 |
| 12 | Nằm giường, sofa, chiếu; người trên tivi | 2D không phân biệt được | 7.5 |
| 13 | Video lặp lại hoặc đổi nguồn tạo "dịch chuyển tức thời"; tạm dừng vẫn đếm bất động | | 4, 5 |
| 14 | Điện thoại dựng dọc làm người đứng thành người nằm | | 5 |
| 15 | Một khớp nhận nhầm chỗ trong một khung lọt qua One-Euro, thành đỉnh tốc độ giả | Báo nhầm khi nằm giường 9% còn 3%, nhiễu nặng 26% còn 8% [MP] | 6 |
| **Chạy lỗi, tụt FPS, rò RAM** | | | |
| 16 | Rớt Wi-Fi: `read()` treo, "nối lại mỗi 2 giây" không chạy được | 30,1 giây, sửa còn 3,0 giây [ĐO] | 5 |
| 17 | Codec: `mp4v` không phát trên web, `avc1` của OpenCV lỗi | Thử trên Chrome, Edge, OpenCV 4.10 và 5.1 [ĐO] | 8 |
| 18 | Kích thước hình lẻ | libx264 từ chối 853x479 [ĐO] | 8 |
| 19 | Đường dẫn có dấu tiếng Việt | `imwrite` trả `False`, `imread` trả `None`, `print` làm sập [ĐO] | 8, 10 |
| 20 | "Tự nhận nvidia-smi" chọn sai gói PyTorch; RTX 50 cần `cu128` trở lên, mà `cu128` đã ngừng ra bản mới | Tra kho wheel ngày 24/12/2026 [ĐO] | 2 |
| 21 | RAM: hình thô, MJPEG không đóng, hồ sơ người không dọn | 933 MB so với 26 MB [ĐO] | 4, 6, 8, 9.1 |
| 22 | Thiếu `lap` thì đang giám sát lại gọi `pip`; Ultralytics gửi thống kê ra ngoài | Bật sẵn, tắt được bằng `YOLO_OFFLINE=1` [ĐO] | 2, 10 |
| 23 | OpenCV không vẽ được chữ Việt; Pillow vẽ cả khung thì tụt FPS | 15,8 ms so với 0,006 ms [ĐO] | 9.4 |
| 24 | NaN trong JSON làm đứng giao diện | [ĐO] | 9.2 |
| 25 | Đồng hồ Windows nhảy 16 ms; One-Euro phụ thuộc pixel | [ĐO] | 4, 6 |
| 26 | `.bat` xuống dòng LF | 6/300 vị trí hỏng [ĐO] | 10 |
| 27 | Lần suy luận đầu chậm | Tới 3,5 giây [ĐO] | 6 |
| **Vận hành và an toàn** | | | |
| 28 | Còi bị trình duyệt chặn, hoặc im khi đóng tab | `suspended` khi vừa mở trang [ĐO] | 9.3 |
| 29 | Clip 5 giây trước báo đỏ cắt mất cú ngã | Báo đỏ đến sau khoảng 5 giây [MP] | 8 |
| 30 | `BAO_DONG` không có lối ra; cooldown chặn luôn cú ngã thứ hai | | 7.3 |
| 31 | Máy tự ngủ; mất hình hoặc luồng AI chết mà giao diện vẫn xanh "bình thường" | | 4, 9.2, 9.3 |
| 32 | Trang web lạ điều khiển được localhost; ổ đĩa đầy vì clip | | 8, 9.1 |
| 33 | Gọi là "tiền đột quỵ" khiến người dùng tin nhầm hoặc chủ quan | | 1 |

## 14. Khác biệt giữa mã đã viết và đặc tả trên

Phát hiện khi viết và chạy thử. Chỗ nào mâu thuẫn với các mục trước thì mục này đúng.

| Chỗ | Mã làm gì | Vì sao |
|---|---|---|
| 7.1 hồ sơ đứng | Cổ chân dời quá 0,5 L trong 0,3 giây khi đang đứng thì học lại vạch sàn | Người đi ra xa rồi ngã bị sót vì vạch sàn cũ |
| 7.1 người đang ngồi | Chưa từng thấy đứng mà ngồi yên 0,5 giây (`θ < 40°`, cổ chân thấp hơn hông trên 0,5 thân): ước lượng `L` từ thân, `H_dung = 3,45·L`, sàn ở cổ chân. Đứng lên thì học lại đầy đủ. Thân co ngắn dưới 0,8·L thì không học | Khoảng nửa số cú ngã trong URFD bắt đầu từ ghế, bản cũ sót hết. Người nằm hướng ra xa camera trông giống người ngồi thân ngắn |
| 7.2 `v_roi` | `min(dốc(y_h), dốc(y_h) − dốc(y_a)) / L`, rồi chia cho căn bậc hai của `hip_h` lớn nhất trong 1 giây trước (chặn từ 0,3 đến 1) | Nhấc chân lên giường không còn bị tính là rơi. Ngã từ ghế rơi quãng ngắn nên chậm hơn |
| 7.3 N3 | Khung bao chạm mép vẫn tính là ngã nếu lúc đó đang `NẰM` hoặc cao không quá 0,65·`H_dung` | Ngã về phía camera thì người ra khỏi mép dưới của hình |
| 7.3 nằm | Vai ra khỏi hình: tính là nằm nếu hồ sơ đã có và `hip_h <= 0,35`. Chưa có hồ sơ: `u <= 0,5` | Không có vai thì không có `u` |
| 7.3 vai và hông cùng khuất | Hồ sơ đã có và khung bao cao không quá 0,5·`H_dung`: tính là nằm, bỏ qua điều kiện `hip_h` của N1. Vẫn phải có đỉnh `v_roi` ngay trước đó mới báo ngã | Đổ dọc hướng nhìn thì chân che mất thân, bản cũ không báo gì (GMDCSA-24, người 2, video 12) |
| 7.3 N2 ngồi ngả lưng | Thân nghiêng dưới 40°, `u` > 0,15 và gối ngang hoặc cao hơn hông thì không tính giờ gục chậm. Không thấy gối thì vẫn tính | Ngồi yên trên sofa thấp bị báo đỏ (bộ Essex, video 5) |
| 7.3 hai khung một người | Người nghi ngã mất dấu, lần cuối thấy là đang đứng, và khung của họ chồng từ 0,5 lên khung một người cũng đang đứng: coi như đã đứng dậy | YOLO vẽ hai khung lên một người, khung thừa biến mất rồi tự báo đỏ (bộ Essex, video 6) |
| 7.4 độ lắc | Hướng đi lấy từ đường bậc 2 đã làm mượt, `L` đo ngay trong cửa sổ, phần dư lấy trung bình trượt 0,55 giây (một bước chân), ngưỡng 0,06 | Tách nhịp bước tự nhiên khỏi lắc thật |
| 7.4 ngồi sụp | Chỉ xét khi khung bao không chạm mép; đã vào `NGHI_NGA` thì bỏ | Bấm "Đã kiểm tra" xong lại hiện cảnh báo vàng của chính cú ngã đó |
| 5 địa chỉ | Địa chỉ `http` trần tự thêm `/video` | Người dùng hay chỉ gõ IP |
| 5 hết video | Giữ khung cuối từ 1 giây, 5 giây sau khi báo đỏ | Clip trong bộ dữ liệu thường hết ngay sau cú ngã |
| 8 ffmpeg | Mức ưu tiên thường, 2 luồng | Xem mục 8 |
| 9 middleware | Kiểm tra nguồn gọi bằng lớp ASGI thuần, **không dùng `@app.middleware`** | `BaseHTTPMiddleware` làm luồng MJPEG ngốn hơn 1 nhân CPU, AI tụt từ 25 còn 10 đến 16 FPS [ĐO] |
| 9 bảo mật | Thêm CSP `default-src 'self'` | Trình duyệt tự chặn mọi yêu cầu ra ngoài |
| 9.2 `low_fps` | Chỉ báo sau 3 giây kể từ hình đầu của nguồn | Vừa mở nguồn là báo nhầm "máy chậm" |
| 9.3 giao diện | Thanh báo động nằm dưới khung hình, dính đáy màn hình; đang xem clip mà có báo động mới thì cửa sổ clip tự đóng | Thanh nằm đè lên hình che mất người ngã và chặn việc vẽ vùng |
| 4 chuông nhắc | Camera trực tiếp mất hình 30 giây thì `chime.wav` kêu, nhắc lại mỗi 5 phút; hình tối (phân vị 95 của độ sáng dưới 40 suốt 10 giây, không thấy ai) thì trạng thái `qua_toi`, kêu một lần | Điện thoại hết pin mà chỉ đổi màu trên màn hình thì không ai biết |
| 10 `run.bat` | Mã thoát khác 0 và 1 thì tự chạy lại với `--no-browser` | `if errorlevel 1` bỏ qua mã âm của lỗi sập nặng, cửa sổ tự đóng |
| 9.3 làm nét | Thanh trượt `sharpness` 0 đến 10, mặc định 5, 0 là tắt. Bộ lọc SVG `feConvolveMatrix` trên `#video` và `#clip`; hình đưa vào AI và file clip giữ nguyên | Làm nét đầu vào không giúp YOLO: 828, 830, 829 trên 967 khung thấy người ở ba mức. Làm bằng OpenCV trong luồng AI thì FPS tụt khi máy bận [ĐO] |
| Phụ lục | Thêm `di_ra_xa`, `di_xa_roi_nga`, `nga_tu_ghe`, `ngoi_san_ghe` | Kiểm luật học lại vạch sàn và hồ sơ lúc ngồi |

Tỉ lệ đo bằng chính mã này nằm ở `HANDOFF.md` và in ra khi chạy `python -m unittest tests.test_logic`. Bảng ở phụ lục là của bản thử nghiệm trước đó.

---

## Phụ lục: mô phỏng dùng để chọn ngưỡng

Người cao 1,50 đến 1,78 m, camera cao 1,6 đến 2,2 m, cách 2,8 đến 5,5 m, mọi hướng, 8 đến 30 FPS, nhiễu 1,5 đến 3,5 px, 2% khớp nhảy lung tung, 6% khớp mất. Cột "Bản này" đo trên 150 tình huống ngẫu nhiên mới cho mỗi động tác, không dùng lại những tình huống đã dùng để chỉnh ngưỡng. Prompt gốc không cho số ngưỡng, nên đã dò và lấy bộ ngưỡng tốt nhất cho nó, theo cách hiểu ít báo nhầm nhất (cả đầu và hông cùng vượt ngưỡng), 100 tình huống mỗi động tác.

| Tỉ lệ lên BÁO ĐỘNG | Prompt gốc | Bản này |
|---|---|---|
| Ngã cứng người / khuỵu gối / chân bị che | 70 / 72 / 75% | 96 / 99 / 99% |
| Ngã rồi còn cử động | 0% | 99% |
| Gục chậm | 0% | 65% |
| Ngã ngồi | 0% | 0%, nhưng 92% lên cảnh báo vàng |
| Đứng, cúi nhặt đồ, cúi lâu, ngồi ghế, ngồi phịch, ngồi bệt, xổm nhặt đồ, đi lại gần | 0 đến 1% | 0% |
| Ngồi xổm lâu / ngồi cúi lâu / nằm giường chưa vẽ vùng | 0 / 0 / 0% | 1 / 2 / 3% |

Đổi lại việc bắt được nhiều cú ngã hơn, bản này báo nhầm nhiều hơn một chút ở dòng cuối; bấm "Không sao" hoặc vẽ vùng nghỉ sẽ xử lý được. Luật "ngồi sụp rất nhanh" (vàng) cũng bật ở 17% lần ngồi phịch xuống ghế và 11% lần ngồi xổm lâu. Khi tăng khớp nhảy lung tung lên 6%, tỉ lệ bắt ngã giữ nguyên, còn ngồi cúi lâu và nằm giường chưa vẽ vùng là 2 đến 8%.

Từ lúc bắt đầu ngã đến lúc báo đỏ: khoảng 5 giây khi nằm yên, 11 giây khi còn cử động, 16 giây khi gục chậm. Ở 8 đến 10 FPS vẫn bắt được 96% cú ngã cứng người, nhưng ở 4 đến 5 FPS chỉ còn 76 đến 84%, nên giao diện phải cảnh báo khi FPS xử lý dưới 8.

Loạng choạng, mỗi lần đi 8 giây, tính theo cả lần đi (trái: cách camera 5 m; phải: cách 6 m, nhiễu lớn hơn, 8 đến 14 FPS):

| | Dọc hướng nhìn | Chéo | Ngang |
|---|---|---|---|
| Lắc 20 đến 30 cm | 97 / 91% | 94 / 84% | 74 / 31% |
| Đi thẳng, đi cong, rẽ góc, quay đầu (báo nhầm) | 0% | 0% | 0% |

Tay yếu một bên: chỉ số lệch từ 0,63 trở lên khi góc nhìn từ 20°, người bình thường không quá 0,30. Kéo lê chân: từ 0,43 trở lên, người bình thường không quá 0,25.

**Các động tác mô phỏng**, để viết `tests/synth.py` và đo lại được những con số trên. Mỗi lần mô phỏng dài 27 giây, 3 giây đầu đứng yên. Chuyển động theo đường cong mượt `10s³ − 15s⁴ + 6s⁵`, tốc độ nhân ngẫu nhiên 0,85 đến 1,2. `H` là chiều cao người: hông đứng ở `0,53·H`, thân dài `0,288·H`, từ vai tới đầu `0,112·H`. Ảnh 1280x720, tiêu cự 950 px. 35% số cú ngã là ngã nghiêng sang bên.

| Động tác | Độ cao hông cuối (m) | Góc thân | Nhịp, tính từ lúc bắt đầu |
|---|---|---|---|
| Ngã cứng người | 0,10, đổ như con lắc quanh cổ chân | 4° đến 86° | vận tốc góc ban đầu 0,35 rad/giây |
| Khuỵu gối | 0,12 | 82° | hông 0,75 giây; thân từ giây 0,25, mất 0,65 giây |
| Ngã rồi còn cử động | như khuỵu gối | như khuỵu gối | từ giây thứ 2, đầu và chân vẫy 0,22 L, 0,4 đến 1,3 Hz |
| Chân bị che | như khuỵu gối | như khuỵu gối | mất hẳn gối và cổ chân suốt đoạn |
| Gục chậm | 0,13 | 65° | hông 3,0 giây; thân từ giây 1,5, mất 2,5 giây |
| Ngã ngồi | 0,12 | 22° | 0,7 giây |
| Cúi nhặt đồ / cúi lâu | thấp hơn lúc đứng 0,06 | 105° / 90° | cúi 0,8 / 1,0 giây; đứng lên từ giây 1,6 / 6 |
| Xổm nhặt đồ / ngồi xổm lâu | 0,33 / 0,28 | 42° / 35° | xuống 0,9 giây; đứng lên từ giây 1,9 / 18 |
| Ngồi ghế / ngồi phịch | 0,47 / 0,45 | nghiêng 38° / 30° rồi thẳng lại | 1,2 / 0,65 giây |
| Ngồi bệt xuống sàn | 0,13 | 35° rồi về 10° | 1,9 giây |
| Ngồi cúi buộc giày | 0,47 | 85° | ngồi 1,2 giây; cúi từ giây 1,4 đến giây 9 |
| Nằm giường | 0,52, chân gác lên 0,47 | 86° | ngồi 1,2 giây; ngả lưng từ giây 1,5, mất 1,2 giây |
| Đi lại gần | như đứng, nhún 0,02 | 4° | 1,4 m/giây về phía camera |

Dáng đi: 0,4 đến 0,8 m/giây, lắc tự nhiên 2,5 đến 5 cm ở 0,9 Hz; loạng choạng lắc 20 đến 30 cm, chu kỳ 1,6 đến 2,6 giây; đi cong bán kính 1,5 đến 3 m; rẽ góc 90°; quay đầu 180°. Tay vung ±20° ở 0,9 Hz, tay yếu chỉ còn 0 đến 30% biên độ. Chân nhấc 13 cm, chân kéo lê nhấc 1 đến 4 cm và bước ngắn còn 40 đến 70%.
