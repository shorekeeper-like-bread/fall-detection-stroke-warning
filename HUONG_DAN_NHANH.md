# Hướng dẫn nhanh

> **Đọc trước khi dùng.** Đây không phải thiết bị y tế và không chẩn đoán đột quỵ. Phần mềm có thể bỏ sót hoặc báo nhầm, nên không thay thế người trông nom.
> Nghi ngờ đột quỵ hoặc chấn thương thì **gọi 115 ngay**, đừng chờ phần mềm.

## 1. Cài đặt (một lần duy nhất)

1. Bấm đúp **`setup.bat`**. Cần có mạng và ổ đĩa trống từ 10 GB. Máy có card NVIDIA sẽ tải khoảng 3 GB, nên có thể mất 10 phút hoặc lâu hơn.
2. Nếu cửa sổ báo không tìm thấy Python: cài Python 3.12 từ `https://www.python.org/downloads/`, nhớ tích ô **Add python.exe to PATH**, rồi bấm đúp `setup.bat` lại.
3. Thấy dòng **CAI DAT XONG** là được. Từ đây phần mềm chạy không cần Internet.

## 2. Chạy

1. Bấm đúp **`run.bat`**. Một cửa sổ đen hiện ra, sau đó trình duyệt tự mở trang giám sát.
2. Bấm nút **BẮT ĐẦU GIÁM SÁT** để bật còi trên trang.
3. Bấm **Thử còi** ở mục Cài đặt và chỉnh âm lượng máy cho đủ nghe từ phòng khác.

**Đừng đóng cửa sổ đen: đóng là ngừng giám sát.** Cũng nên tắt chế độ ngủ (Sleep) của máy tính, vì máy ngủ thì không ai trông.

**Muốn máy bật lên là tự giám sát** (ví dụ sau khi mất điện hoặc Windows cập nhật ban đêm): bấm chuột phải vào `run.bat`, chọn *Create shortcut* (Tạo lối tắt). Nhấn phím Windows + R, gõ `shell:startup` rồi Enter, và chép lối tắt đó vào thư mục vừa mở. Phần mềm tự nối lại camera dùng lần trước. Bỏ lối tắt đi là thôi. Windows phải đăng nhập xong thì phần mềm mới chạy.

Địa chỉ trang thường là `http://127.0.0.1:8000`. Nếu cổng 8000 đang có phần mềm khác dùng, phần mềm tự chuyển sang 8001 đến 8010; địa chỉ đúng in trong cửa sổ đen.

## 3. Nối camera điện thoại

Điện thoại và máy tính phải vào **cùng một mạng Wi-Fi**.

**Android, dùng IP Webcam**
1. Cài app **IP Webcam** từ CH Play, mở app, cho phép dùng camera.
2. Trong *Video preferences*, chọn độ phân giải 1280x720 hoặc 640x480.
3. Kéo xuống cuối, bấm **Start server**. Màn hình hiện địa chỉ dạng `http://192.168.1.5:8080`.
4. Trên trang web: mục **Nguồn hình**, thẻ **Wi-Fi**, chọn *IP Webcam*, gõ `192.168.1.5` rồi bấm **Kết nối**.

**Android hoặc iPhone, dùng DroidCam**
1. Cài app **DroidCam**, mở app. Màn hình hiện *WiFi IP* và *Port* 4747.
2. Trên trang web: chọn *DroidCam*, gõ địa chỉ IP, bấm **Kết nối**.
3. DroidCam chỉ phục vụ một nơi xem mỗi lúc. Đang mở nó ở chỗ khác thì tắt đi.

**Camera an ninh:** chọn *Khác* và dán cả đường dẫn `rtsp://...` của camera.

**Webcam hoặc điện thoại cắm cáp USB:** thẻ **USB / Webcam**, bấm **Quét camera**, rồi bấm chọn camera. Điện thoại cắm cáp cần thêm phần mềm DroidCam trên máy tính để Windows nhận nó như một webcam.

**File video:** thẻ **File video**, kéo thả file vào ô. Dùng cách này để thử với video có sẵn.

Cắm sạc cho điện thoại, và đừng để app camera bị tắt khi khóa màn hình.

## 4. Đặt camera

- Cao **1,8 đến 2 m**, chúc nhẹ xuống, **chéo 30 đến 45° so với lối đi**.
- Thấy được toàn thân, **cả bàn chân**, khi người đứng ở mọi chỗ cần trông.
- Đủ sáng, không hướng thẳng vào cửa sổ. Ban đêm cần để đèn.
- Đặt cố định. Hình bị nằm ngang thì bấm **Xoay hình**.

Đặt camera xong thì vẽ vùng ở mục **Vùng trên hình**:
- **Vùng giường/sofa:** bấm lần lượt các góc giường, rồi bấm Xong. Nằm ở đây sẽ không bị báo nhầm.
  Ngã **bên trong** vùng này cũng **không được báo**, nên vẽ sát mép giường, đừng trùm ra sàn.
- **Vùng bỏ qua:** tivi, gương, cửa sổ, nơi có hình người không cần theo dõi.

Dời camera thì phải vẽ lại vùng.

## 5. Tự kiểm tra trong 5 phút

**Diễn ngã trên nệm dày. Không nhờ người cao tuổi hay người có bệnh diễn.**

Đứng thẳng, thấy cả người trong hình khoảng 3 giây trước mỗi động tác, để phần mềm biết chiều cao của bạn.

| Động tác | Kết quả đúng |
|---|---|
| Cúi nhanh nhặt đồ rồi đứng lên | Vẫn xanh |
| Nằm chậm xuống giường, trong vùng đã vẽ | Vẫn xanh |
| Đi chậm về phía camera khoảng 8 giây, người lắc sang hai bên hơn 20 cm | Vàng |
| Giả ngã lên nệm (nệm nằm ngoài vùng đã vẽ), nằm yên | Cam trong khoảng 1,5 giây, đỏ và hú còi sau khoảng 5 giây |

Còi hú thì bấm **Đã kiểm tra** để tắt. Vài giây sau, mục **Nhật ký cảnh báo** có dòng mới, bấm vào để xem lại clip khoảng 10 giây quanh lúc ngã.

Động tác nào sai thì thử lại 2 đến 3 lần rồi mới chỉnh thanh trượt.

## 6. Ý nghĩa màu

| Màu | Trạng thái | Nên làm |
|---|---|---|
| Xanh | Bình thường | Không cần làm gì |
| Vàng, không hú còi | Cảnh báo sớm: đi loạng choạng, tay hoặc chân hai bên lệch nhau, ngồi sụp nhanh, nằm chưa rõ lý do | Nếu là dáng đi, kiểm tra nhanh: mặt có lệch, hai tay giơ có đều, nói có rõ. Có một dấu hiệu thì gọi 115 |
| Xám | Không giám sát: mất hình, hình quá tối, ống kính bị che, chưa chọn camera, hoặc AI chưa chạy | Xem lại camera, Wi-Fi, bật đèn |
| Cam | Nghi ngã, đang đếm | Đến xem. Không sao thì bấm **Không sao** |
| Đỏ, hú còi | Ngã và không đứng dậy được | Đến giúp ngay. Xong bấm **Đã kiểm tra** |

Người ngã còn cử động nhưng không đứng dậy được vẫn bị báo đỏ, sau khoảng 10 giây. Báo động chỉ tự hết khi người đó **đứng dậy**.

**Nghe tiếng "đinh đoong"** là máy đang nhắc: camera đã mất hình hơn nửa phút, không ai được trông. Chuông nhắc lại mỗi 5 phút tới khi có hình. Nếu do phòng tối hoặc ống kính bị che thì chỉ kêu một lần. Không cần giám sát nữa thì bấm **Ngừng camera**. Tắt *Còi báo động* thì chuông này cũng tắt.

## 7. Chỉnh cho hợp nhà mình

| Hiện tượng | Cách chỉnh |
|---|---|
| Ngồi xuống nhanh hay cúi buộc giày bị báo cam/đỏ | Kéo *Ngưỡng tốc độ ngã* sang phải một chút |
| Giả ngã mà không báo | Kéo *Ngưỡng tốc độ ngã* sang trái một chút |
| Muốn có thêm thời gian bấm "Không sao" | Tăng *Nằm yên bao lâu thì hú còi* |
| Cảnh báo vàng quá nhiều | Giảm *Độ nhạy loạng choạng* |
| Hình xem hơi mờ | Kéo *Làm nét hình* sang phải |
| Hình nổi hạt, viền gắt | Kéo *Làm nét hình* sang trái, hết cỡ là tắt |

*Làm nét hình* chỉ làm rõ hình trên trang web, cả lúc xem trực tiếp lẫn lúc xem lại clip. Nó không giúp bắt ngã tốt hơn, và file clip trong thư mục vẫn là hình gốc. Hình nhòe hẳn thì lau ống kính, chạm vào màn hình điện thoại để lấy nét lại, hoặc bật thêm đèn.

Rối quá thì bấm **Khôi phục mặc định**. Nút này không xóa vùng đã vẽ.

Có sẵn video thật (URFD, Le2i, UP-Fall hoặc tự quay) thì chấm điểm cả bộ được. Tạo thư mục, ví dụ `D:\bo_video`, bên trong có `nga` (video có người ngã) và `sinh_hoat` (video bình thường). Mở PowerShell tại thư mục phần mềm rồi chạy:

```powershell
.venv\Scripts\python.exe scripts\evaluate.py D:\bo_video
```

## 8. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Không kết nối được điện thoại | Mở địa chỉ `http://<IP>:8080` bằng trình duyệt trên máy tính. Không mở được thì do mạng: kiểm tra cùng Wi-Fi, đừng dùng mạng khách (Guest), tắt VPN và dữ liệu di động trên điện thoại |
| Hôm qua chạy, hôm nay không | Điện thoại đã đổi địa chỉ IP. Xem lại địa chỉ trên app |
| Hình hay mất | Lại gần cục phát Wi-Fi, hạ độ phân giải trong app. Phần mềm tự nối lại, không cần bấm gì |
| Báo "Máy xử lý quá chậm" | Máy yếu, dễ bỏ sót cú ngã. Đóng bớt phần mềm nặng |
| Trang báo còi bị chặn | Bấm vào dải thông báo đó một lần |
| Không nghe còi | Xem ô *Còi báo động* đã bật chưa, âm lượng và loa của máy |
| Trang báo mất kết nối với chương trình | Cửa sổ đen đã bị đóng. Bấm đúp `run.bat` lại |

Lỗi khác: xem file `data\app.log`.

## 9. Những gì phần mềm chưa làm tốt

- **Vẫn sót và vẫn báo nhầm.** Trên 160 video người thật mà phần mềm chưa từng gặp (bộ GMDCSA-24), nó báo đỏ 53 trong 79 cú ngã, tức khoảng 2 trên 3. Trong đó 47 cú được nhận ra ngay, 6 cú còn lại chỉ báo khi người đó nằm yên thêm khoảng 10 giây. Tính riêng ngã xuống sàn là 52 trên 68. Trong 81 đoạn sinh hoạt có 2 đoạn báo nhầm, đều là người hít đất. Đó là người diễn ngã trong phòng quay, ở nhà bạn có thể khác. Đừng dùng phần mềm thay cho người trông nom. Hãy làm phần tự kiểm tra ở mục 5 tại đúng chỗ đặt camera.
- **Đừng gắn camera trên trần nhìn thẳng xuống.** Cũng 30 cú ngã đó, quay từ trên trần thì không báo đỏ được cú nào. Đặt cao 1,8 đến 2 m, nhìn ngang hoặc hơi chếch xuống.
- **Ngồi ngả lưng lâu trên sofa thấp** từng làm phần mềm hú còi nhầm, đã sửa, nhưng camera đặt cao hoặc bàn che mất gối thì vẫn có thể nhầm. Hãy bấm **Vẽ vùng giường/sofa** khoanh ghế lại. **Phòng tối** làm phần mềm dễ mất dấu người, hãy để đèn đủ sáng.
- **Bò, lau nhà, hít đất, chơi dưới sàn** dễ bị báo nhầm. Bấm **Không sao**, hoặc vẽ vùng giường, chiếu, nệm ở chỗ hay nằm.
- Phần mềm cần thấy người đó đứng hoặc ngồi yên khoảng nửa giây trước đã. Vừa vào khung hình đã ngã ngay thì có thể sót.
- **Ngã lên giường, sofa, ghế và đang ngồi dưới sàn mà ngã ngửa** thường không hú còi, vì trông giống nằm xuống bình thường. Nằm lâu thì có thể lên vàng.
- **Ngã ngồi** (mông chạm sàn, lưng vẫn thẳng) chỉ lên vàng, không hú còi.
- **Gục từ từ** khó hơn ngã nhanh: trong mô phỏng bắt được khoảng 7 trên 10 lần. Gục tựa lưng vào tường thì trông giống ngồi nghỉ.
- Hông bị bàn ghế che hoàn toàn thì có thể sót cú ngã.
- Lắc nhẹ dưới khoảng 20 cm thường không thấy, và đi ngang qua khung hình khó thấy hơn đi về phía camera. Phải đi liên tục khoảng 6 giây mới đủ để đánh giá.
- Cầm đồ, đút tay vào túi hay đau khớp cũng có thể gây cảnh báo "Dáng đi bất thường".
- Tối, ngược sáng hoặc đứng quá xa thì khung xương không đáng tin.
- Chỉ theo dõi một camera, và chỉ hú còi tại máy tính này. Phần mềm không gọi điện hay nhắn tin.

## 10. Riêng tư

Hình ảnh chỉ nằm trên máy này, không gửi đi đâu. Clip ở thư mục `alerts`, chứa hình người thân của bạn nên đừng chia sẻ thư mục này. Khi vượt 2 GB, clip cũ nhất tự bị xóa.
