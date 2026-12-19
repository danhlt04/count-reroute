"""Tải video, chỉnh vạch đếm, xem mức kẹt. Chạy: streamlit run src/app.py"""

import hashlib
import json
import re
from pathlib import Path
import cv2
import numpy as np
import streamlit as st
from streamlit_image_coordinates import streamlit_image_coordinates

from count import count_crossings, direction_names
from level import analyze, inside, outline, overall
from live_view import show as show_live, stop as stop_live
from route_view import show as show_route
from ui import board, reason, summary
from track import MODEL, ROOT, run

RUNS = ROOT / "runs"
UPLOADS = ROOT / "videos" / "uploads"
NAMES = {"car": "Ô tô", "motorcycle": "Xe máy", "bus": "Xe buýt", "truck": "Xe tải"}

st.set_page_config(page_title="Đếm xe", layout="wide")
st.title("Đếm xe và mức kẹt")
st.markdown("Từ hình một camera đường: **① đếm xe**, **② báo vắng / đông / kẹt**, "
            "**③ tìm đường tránh chỗ kẹt** trên bản đồ Nha Trang. Đường né là mô phỏng, "
            "không phải giao thông thật.")

if st.sidebar.radio("Nguồn hình", ["Video", "Camera trực tiếp"], horizontal=True) == "Camera trực tiếp":
    show_live()
    st.stop()
stop_live()

upload = st.sidebar.file_uploader("Tải video mới", type=["mp4", "webm", "avi", "mov", "mkv"])
if upload and st.sidebar.button("Xử lý video", type="primary"):
    # Tên file do người dùng đặt: bỏ ký tự lạ để không ghi ra ngoài thư mục.
    name = re.sub(r"[^\w.-]+", "_", upload.name).lstrip(".")
    if not name:
        st.error("Tên file không hợp lệ, hãy đổi tên rồi tải lại.")
        st.stop()
    UPLOADS.mkdir(parents=True, exist_ok=True)
    # Thêm mã theo nội dung để hai video trùng tên không ghi đè kết quả của nhau.
    content = upload.getvalue()
    source = UPLOADS / f"{Path(name).stem}-{hashlib.sha1(content).hexdigest()[:8]}{Path(name).suffix}"
    # Tên có model để đổi model thì không mở nhầm kết quả cũ.
    out = RUNS / f"{source.stem}-bytetrack-{Path(MODEL).stem}.mp4"
    # File JSON chỉ được ghi khi xử lý xong, nên có nó nghĩa là video này đã có kết quả đầy đủ.
    if out.with_suffix(".json").is_file() and out.is_file():
        st.sidebar.info("Video này đã xử lý rồi, đang mở kết quả cũ.")
    else:
        source.write_bytes(content)
        bar = st.progress(0.0, "Đang nhận diện xe...")
        try:
            run(source, "bytetrack", out, progress=lambda p: bar.progress(p, "Đang nhận diện xe..."))
        except (Exception, SystemExit) as e:
            out.with_suffix(".json").unlink(missing_ok=True)
            st.error(f"Không xử lý được video: {e}")
            st.stop()
        bar.empty()
    st.session_state.video = out.with_suffix(".json")

files = sorted(p for p in RUNS.glob("*.json") if p.with_suffix(".mp4").is_file())
if not files:
    st.info("Chưa có kết quả. Tải một video ở cột bên trái.")
    st.stop()

file = st.sidebar.selectbox("Video", files, format_func=lambda p: p.stem, key="video")
data = json.loads(file.read_text(encoding="utf-8"))
w, h = data["size"]

with st.sidebar.expander("Chỉnh vạch đếm"):
    st.caption("Vị trí tính theo % khung hình.")
    left, right = st.slider("Hai đầu vạch (ngang)", 0, 100, (0, 100))
    y_left = st.slider("Độ cao đầu trái", 0, 100, 70)
    y_right = st.slider("Độ cao đầu phải", 0, 100, 70)
    total = len(data["frames"])
    n = st.slider("Khung hình xem trước", 0, total - 1, total // 2) if total > 1 else 0

a = (w * left / 100, h * y_left / 100)
b = (w * right / 100, h * y_right / 100)
if a == b:
    st.sidebar.warning("Hai đầu vạch đang trùng nhau nên không đếm được xe.")
result = count_crossings(data["frames"], a, b)

st.subheader("① Camera thấy gì")
cap = cv2.VideoCapture(str(file.with_suffix(".mp4")))
cap.set(cv2.CAP_PROP_POS_FRAMES, n)
ok, frame = cap.read()
cap.release()
# Vùng đo lưu riêng cho từng video, theo toạ độ gốc của khung hình.
region = st.session_state.setdefault("regions", {}).setdefault(file.stem, [])
if ok:
    thick = max(2, w // 300)
    cv2.line(frame, (round(a[0]), round(a[1])), (round(b[0]), round(b[1])), (0, 0, 255), thick)
    for p in region:
        cv2.circle(frame, p, 2 * thick, (0, 255, 255), -1)
    if len(region) > 1:
        cv2.polylines(frame, [np.array(outline(region))], len(region) > 2, (0, 255, 255), thick)
    st.caption("Vạch đỏ là vạch đếm xe. Muốn đo riêng một chiều đường thì bấm từ 3 điểm quanh "
               "chiều đó lên hình; không bấm thì đo cả khung hình.")
    click = streamlit_image_coordinates(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), width="stretch",
                                        image_format="JPEG", key=f"frame_{file.stem}")
    # Thành phần trả lại cú bấm cũ ở mỗi lần chạy lại: chỉ nhận khi có cú bấm mới.
    clicks = st.session_state.setdefault("clicks", {})
    if click and click != clicks.get(file.stem):
        clicks[file.stem] = click
        region.append((round(click["x"] * w / click["width"]), round(click["y"] * h / click["height"])))
        st.rerun()
else:
    st.warning("Không đọc được khung hình xem trước từ video kết quả.")
if region and st.button(f"Xoá vùng đo ({len(region)} điểm)"):
    region.clear()
    st.rerun()

names = direction_names(a, b)
for col, (direction, counts) in zip(st.columns(2), result.items()):
    col.metric(f"Đi {names[direction]} qua vạch", sum(counts.values()))
with st.expander("Số xe theo loại và tải video"):
    for col, (direction, counts) in zip(st.columns(2), result.items()):
        col.caption(f"Đi {names[direction]}")
        col.table({"Loại xe": list(NAMES.values()), "Số xe": [counts[k] for k in NAMES]})
    st.download_button("Tải video đã đánh dấu", file.with_suffix(".mp4").read_bytes(),
                       file_name=f"{file.stem}.mp4", mime="video/mp4")

st.subheader("② Đường đang thế nào")
level, windows = None, []
if "fps" in data:
    with st.sidebar.expander("Chỉnh ngưỡng vắng / đông / kẹt"):
        busy = st.slider("Từ mấy xe trong khung thì tính là đông", 1, 40, 8)
        slow = st.slider("Chậm hơn mức này là kẹt (bề rộng xe/giây)", 0.0, 3.0, 0.5, 0.1)
    windows = analyze(inside(data["frames"], region), data["fps"], busy=busy, slow=slow)
    level = overall(windows)
if level:
    why = reason(level, *summary(windows, level), busy, slow)
    if len({x["level"] for x in windows}) > 1:
        why += " Đây là mức chiếm nhiều thời gian nhất."
    board(f"Mức giao thông: {level.upper()}", level, why)
    if len(region) > 2:
        st.caption("Chỉ tính xe trong vùng đo, nên có thể cần hạ ngưỡng số xe ở cột bên trái. "
                   "Số xe qua vạch vẫn tính theo vạch.")
    with st.expander("Xem từng đoạn 5 giây"):
        st.table({
            "Đoạn (giây)": [f"{x['start']:.0f}–{x['end']:.0f}" for x in windows],
            "Xe trong khung": [f"{x['count']:.1f}" for x in windows],
            "Tốc độ": ["—" if x["speed"] is None else f"{x['speed']:.1f}" for x in windows],
            "Mức": [x["level"] for x in windows],
        })
else:
    st.info("Kết quả cũ, chưa có dữ liệu tốc độ: xử lý lại video để xem mức kẹt.")

show_route(level, windows)
