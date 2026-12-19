# dem-xe

Đếm xe từ video giao thông và ước lượng mức vắng / đông / kẹt, rồi tăng trọng số đoạn đường kẹt để Dijkstra tìm đường né (**mô phỏng, không phải giao thông thời gian thực**).

![Xe được đóng khung, gắn ID, và vạch đếm](docs/demo.jpg)

Ảnh cắt từ "Motorway A40 - on bridge above the traffic" của Kathinka Engels (CC BY 3.0, Wikimedia Commons), đã vẽ thêm khung và vạch ([giấy phép](https://creativecommons.org/licenses/by/3.0/)). Trong ảnh có một lỗi thật: biển chỉ đường bên phải bị nhận là xe buýt.

## Cài và chạy (Python 3.14, GPU NVIDIA)

```
python -m venv .venv
.venv/Scripts/python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe src/get_map.py
.venv/Scripts/python.exe -m streamlit run src/app.py
```

Mở http://localhost:8501, tải video ở cột bên trái, bấm **Xử lý video**. Trang đi theo ba bước: ① camera thấy gì (khung xe, số xe qua vạch), ② đường đang vắng / đông / kẹt và vì sao, ③ đường né. Muốn xem ngay đường né mà chưa có camera kẹt: bấm **Xem ví dụ đường né** (đoạn kẹt là giả sử, không lưu). Test: `.venv/Scripts/python.exe -m unittest discover -s tests`.

Kiểm trên trình duyệt thật (cần Microsoft Edge, `pip install -r requirements-dev.txt`, video `videos/a40.webm` đã xử lý và bản đồ đã tải): `.venv/Scripts/python.exe tests/e2e.py`.

## Chạy bằng Docker (CPU)
Cần Docker Desktop. Máy không cần cài Python hay GPU. Image được build và chạy thử tự động trong CI.

```
docker compose up -d --build     # lần đầu lâu: tải thư viện, model và bản đồ
docker compose down              # tắt, giữ lại kết quả đã lưu
docker compose down -v           # tắt và xóa kết quả đã lưu
```

- Web: http://127.0.0.1:8501 · API: http://127.0.0.1:8000/docs
- Image chỉ gồm `src/`, cấu hình Streamlit, `LICENSE`, thư viện, model gốc và bản đồ; không chứa video, bộ dữ liệu, `.env` hay lịch sử git.
- Chưa có đăng nhập nên cổng chỉ mở trong máy này. Đừng đổi `127.0.0.1` thành `0.0.0.0` khi chưa thêm xác thực.
- Chạy CPU nên chậm hơn bản GPU. Trong container không dùng được webcam cắm máy; camera qua địa chỉ mạng (điện thoại) thì dùng được, chưa thử.

## API nhiều camera
Mỗi "camera" là một tên; gửi video lên, máy chủ xử lý lần lượt ở nền và lưu kết quả vào SQLite (`runs/api/`).

```
.venv/Scripts/python.exe src/api.py      # mở http://127.0.0.1:8000/docs để bấm thử
```

| Đường dẫn | Làm gì |
|---|---|
| `POST /videos` (`camera`, `file`) | xếp video vào hàng đợi, trả số việc |
| `GET /jobs/{id}` | trạng thái và mức từng đoạn 5 giây |
| `GET /cameras` | mức mới nhất và vị trí của mỗi camera |
| `PUT /cameras/{camera}/location` | đặt vị trí camera: `lat`, `lon`, `radius` (mét) |
| `GET /cameras/{camera}/history` | các lần gửi của một camera |

Chưa có đăng nhập nên chỉ nghe trên máy chạy nó. Chạy đúng một tiến trình. Dùng ngưỡng mặc định, chưa dùng vùng đo, và chưa nối với trang web ở trên.

## Camera trực tiếp
Cột trái → **Nguồn hình: Camera trực tiếp**. Nguồn `0` là webcam; điện thoại thì cài app camera IP, cùng mạng Wi-Fi, dán địa chỉ luồng hình vào ô **Nguồn camera**. Bật **Bật camera**: xem xe được đóng khung, số xe, tốc độ, mức; mức giữ ổn định vài giây thì tự ghi lên bản đồ. Không lưu hình. Camera phải đứng yên. Mới kiểm bằng file video làm camera giả, **chưa kiểm với webcam hay điện thoại thật**.

## Cách tính
- Nhận diện và gắn ID: YOLO26n + ByteTrack. Có file `yolo26n-vn.pt` (train thêm ảnh xe Việt Nam, không kèm trong repo) thì app dùng nó, không thì dùng model gốc COCO. Chọn model khác: đặt biến môi trường `DEM_XE_MODEL`. Image Docker chỉ có model gốc.
- Đếm: mỗi ID một lần khi cắt vạch; loại xe lấy theo nhãn xuất hiện nhiều nhất của ID đó.
- Mức giao thông, mỗi đoạn 5 giây: ít xe trong khung → vắng; đủ đông và tốc độ trung vị thấp → kẹt; còn lại → đông. Tốc độ tính bằng bề rộng xe/giây. Hai ngưỡng chỉnh được trên web (mặc định: dưới 8 xe là vắng; tốc độ dưới 0,5 là kẹt).
- Vùng đo (tuỳ chọn): bấm từ 3 điểm lên ảnh xem trước để chỉ tính mức giao thông trong đường bao các điểm đó, ví dụ một chiều đường. Số xe qua vạch không đổi theo vùng.

## Thử trên video kẹt
Model gốc `yolo26n.pt`, ngưỡng mặc định, mỗi video một đoạn ngắn:

| Video (Wikimedia Commons) | Kết quả | Số xe TB, tốc độ (mỗi đoạn 5 giây) |
|---|---|---|
| "Chaos In Cairo" (CC BY-SA 4.0) | kẹt | 9,0–10,6 xe; 0,06–0,13 |
| "17. listopadu 2012, ucpaná magistrála kvůli demonstraci" (CC BY-SA 3.0) | kẹt | 10,3–10,9 xe; 0,11–0,17 |
| A40 (không kẹt, để đối chứng) | đông | tốc độ 0,55–1,13 |

Đây là kiểm thử định tính trên 3 video, chưa phải đo độ chính xác. A40 có đoạn chỉ cách ngưỡng kẹt một chút (0,55 so với 0,5). Trên video kẹt, vài xe buýt nhỏ bị nhận là xe tải.

## Đường né (mô phỏng)
Cuối trang web: lưu mức của video đang xem cho một camera (video gửi qua API cũng hiện ở đây, vì web và API dùng chung database), đặt vị trí từng camera, rồi chọn điểm xuất phát và điểm đích. Trọng số cạnh gần camera = chiều dài × hệ số (vắng 1, đông 1,5, kẹt 3; cạnh gần nhiều camera lấy hệ số lớn nhất), rồi Dijkstra tìm lại đường. Các hệ số là giá trị đặt tạm, chưa hiệu chỉnh theo thời gian đi thật; vị trí camera trên bản đồ do người dùng tự chọn; đây không phải giao thông thời gian thực.

Bản đồ: © OpenStreetMap contributors (ODbL).

## Sai số so với đếm tay
Video A40 (24,6 giây, đường cao tốc), vạch ngang ở 70% khung hình, một người đếm một lần.

| Chiều, loại xe | Đếm tay | Máy đếm | Lệch |
|---|---|---|---|
| Xuống, ô tô | 16 | 15 | -1 |
| Xuống, xe tải | 3 | 4 | +1 |
| Lên, ô tô | 10 | 9 | -1 |
| Lên, xe tải | 1 | 0 | -1 |
| **Tổng** | **30** | **28** | **-2 (-6,7%)** |

Máy cũng đếm 0 xe máy, 0 xe buýt như đếm tay. -6,7% là lệch ròng (thừa và thiếu bù nhau); cộng trị tuyệt đối từng dòng là 4/30 ≈ 13%, riêng chiều lên 9/11 (-18%).

Chiều xuống khớp tổng (19/19) nhưng lệch theo loại, nên tổng khớp chưa có nghĩa là đúng từng xe. Mẫu nhỏ, không có xe máy và xe buýt: số này không đại diện cho đường Việt Nam.

Số trên đo bằng model gốc (chạy `track.py` với `DEM_XE_MODEL=yolo26n.pt`). Chạy lại: `.venv/Scripts/python.exe src/evaluate.py --xuong 16 0 0 3 --len 10 0 0 1` (cần `runs/a40-bytetrack.json`).

## Model train thêm xe Việt Nam
Train 33 lượt trên Kaggle. Tập test: 600 ảnh từ 4 camera TP.HCM không dùng để train (conf 0.25, IoU 0.5; một số ảnh thiếu nhãn).

| Lớp | Xe thật | Recall gốc → train | Precision gốc → train |
|---|---|---|---|
| Xe máy | 1728 | 2,5% → 78,0% | 58,7% → 86,2% |
| Ô tô | 434 | 63,4% → 71,4% | 62,9% → 73,6% |
| Xe buýt | 82 | 51,2% → 68,3% | 28,6% → 39,2% |
| Xe tải | 433 | 27,3% → 69,3% | 72,8% → 79,8% |
| Tất cả | 2677 | 17,9% → 75,2% | 58,3% → 80,4% |

Đổi lại, trên các video nhìn gần ngoài Việt Nam (Cairo, Praha, A40) model này bắt được ít ô tô hơn model gốc. Video kiểu đó nên chạy với `DEM_XE_MODEL=yolo26n.pt`.

## Đo độ đúng của mức kẹt
Kết quả sơ bộ với model gốc `yolo26n.pt`: đúng 10/17 đoạn (59%), 7 đoạn đông bị báo "vắng". Mẫu nhỏ và lệch (17 đoạn, 6 video, 15 đoạn "đông", 2 "kẹt", không có "vắng"): luôn đoán "đông" cũng đúng 15/17, nên số này chưa chứng minh được app phân mức tốt.

Cùng 17 đoạn, model train thêm đúng 7/17 (41%), thấp hơn model gốc: sai cả 10 đoạn đều do báo "vắng". Ngưỡng 8 xe chưa được chỉnh lại cho model này, vì chưa có đoạn "vắng" nào để biết hạ ngưỡng có làm sai đường thoáng không.

```
.venv/Scripts/python.exe src/level_eval.py cat     # cắt video trong videos/ thành đoạn 10 giây
.venv/Scripts/python.exe src/level_eval.py cham    # xem và chấm: 1 vắng, 2 đông, 3 kẹt, 0 bỏ, q nghỉ
.venv/Scripts/python.exe src/level_eval.py diem    # tỉ lệ đúng, bảng nhầm lẫn, ngưỡng nên dùng
```

Chấm theo cùng một tiêu chí: **vắng** là đường thoáng, ít xe; **đông** là nhiều xe nhưng vẫn chạy; **kẹt** là nhiều xe và đứng hoặc nhích từng chút. Đoạn quay rung, chuyển cảnh thì bỏ (0). Công cụ chấm cả khung hình, không dùng vùng đo.

## Hạn chế
- Xe đã ở bên kia vạch khi mới xuất hiện thì không được đếm; tracker đổi ID giữa đường có thể làm đếm sót hoặc đếm hai lần; ngưỡng tin cậy thấp (0.1) dễ sinh khung giả.
- Chỉ dùng cho camera đứng yên, nhìn chếch từ trên, một cảnh liền.
- Xe ở xa và cảnh xe máy dày đặc bị sót nhiều.
- Không chọn vùng đo thì hai chiều bị gộp: một chiều kẹt, chiều kia thoáng sẽ bị trung hoà. Vùng đo phải bấm tay và mất khi tải lại trang.
- Không phân biệt dừng đèn đỏ với kẹt; xe đỗ cũng được tính.
- Ngưỡng phụ thuộc góc quay; chọn vùng đo nhỏ thì thường phải hạ ngưỡng số xe.

## Giấy phép
Mã nguồn phát hành theo AGPL-3.0 (`LICENSE`) vì dùng Ultralytics. Video thử không nằm trong repo: "Motorway A40 - on bridge above the traffic", Kathinka Engels, CC BY 3.0 (Wikimedia Commons).

Dữ liệu train và test model (không nằm trong repo, đã gộp và đổi mã lớp bằng `src/merge_data.py`; giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) áp dụng cho các bộ ghi CC BY 4.0):
- [vehicle-vietnam-cantho](https://universe.roboflow.com/vehicle/vehicle-vietnam-cantho-2gxc8) (Roboflow Universe), CC BY 4.0.
- [vietnamese-vehicle](https://universe.roboflow.com/car-classification/vietnamese-vehicle) (Roboflow Universe), CC BY 4.0; chỉ dùng một phần ảnh.
- [vietnamese-vehicles-dataset](https://www.kaggle.com/datasets/duongtran1909/vietnamese-vehicles-dataset) (Kaggle), chỉ dùng ảnh camera TP.HCM. Chưa rõ giấy phép, nên model train ra không được phát hành.
