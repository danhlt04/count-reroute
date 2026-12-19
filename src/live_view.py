"""Trang camera trực tiếp: xem hình, mức kẹt, và đưa mức đó lên bản đồ."""

import re
import time

import cv2
import streamlit as st

from live import Detector, LatestFrame, Meter, Watch, parse_source
from route_view import open_store, show as show_route
from store import CAMERA_NAME
from ui import board, reason

HOLD = 3.0  # mức phải giữ nguyên chừng này giây mới ghi lên bản đồ, để không nhảy qua lại

SHOWN = 960  # bề rộng ảnh gửi lên trình duyệt


def stop():
    live = st.session_state.pop("live", None)
    if live:
        live["watch"].close()


def start(source, name):
    stop()
    st.session_state.live = {
        "watch": Watch(LatestFrame(parse_source(source)), Detector(), Meter()), "key": (source, name),
        "level": None, "since": 0.0, "saved": None,
    }


@st.fragment(run_every=0.3)
def panel(name, busy, slow):
    """Chỉ vẽ lại hình mới nhất; phần còn lại của trang (bản đồ) vẫn bấm được."""
    live = st.session_state.get("live")
    if not live:
        return
    watch = live["watch"]
    watch.busy, watch.slow = busy, slow
    view, result = watch.latest()
    if view is None:
        st.info("Đang chờ hình từ camera...")
    else:
        # Thu nhỏ trước khi gửi: mã hoá ảnh to tranh tài nguyên với model.
        height, width = view.shape[:2]
        if width > SHOWN:
            view = cv2.resize(view, (SHOWN, round(height * SHOWN / width)))
        st.image(cv2.cvtColor(view, cv2.COLOR_BGR2RGB), width="stretch", output_format="JPEG")
    if watch.ended:
        if watch.error:
            st.error(f"Lỗi khi xử lý hình: {watch.error}")
        st.warning("Camera đã ngắt. Tắt rồi bật lại để kết nối.")
        return
    if not result:
        st.info("Đang đo...")
        return
    speed = "—" if result["speed"] is None else f"{result['speed']:.1f}"
    board(f"Đang {result['level'].upper()}: {result['count']:.1f} xe trong khung, tốc độ {speed}",
          result["level"], reason(result["level"], result["count"], result["speed"], busy, slow))
    # Dưới mức này xe đi nhanh hay mất dấu: đếm thiếu, tốc độ lệch (đo trên videos/a40).
    slow_machine = " — máy đang chậm, số liệu kém tin cậy" if result["fps"] < 8 else ""
    st.caption(f"Model xử lý {result['fps']:.0f} khung/giây{slow_machine}")
    now = time.monotonic()
    if result["level"] != live["level"]:
        live["level"], live["since"] = result["level"], now
    elif now - live["since"] >= HOLD and live["saved"] != live["level"] and name:
        store = open_store()
        store.finish(store.add(name, ""), live["level"], [result])
        live["saved"] = live["level"]
        st.rerun()  # vẽ lại bản đồ theo mức mới


def show():
    source = st.sidebar.text_input("Nguồn camera", "0",
                                   help="0 = webcam của máy. Điện thoại: dán địa chỉ luồng hình của app camera IP.")
    name = st.sidebar.text_input("Tên camera trên bản đồ", "cam-truc-tiep")
    if not re.fullmatch(CAMERA_NAME, name):
        st.sidebar.warning("Tên chỉ gồm chữ, số, gạch dưới, gạch nối: mức sẽ không được ghi lên bản đồ.")
        name = ""
    on = st.sidebar.toggle("Bật camera")
    with st.sidebar.expander("Chỉnh ngưỡng vắng / đông / kẹt"):
        busy = st.slider("Từ mấy xe trong khung thì tính là đông", 1, 40, 8, key="live_busy")
        slow = st.slider("Chậm hơn mức này là kẹt (bề rộng xe/giây)", 0.0, 3.0, 0.5, 0.1, key="live_slow")
    st.subheader("①② Camera thấy gì và đường đang thế nào")
    if on:
        live = st.session_state.get("live")
        if not live or live["key"] != (source, name):
            try:
                with st.spinner("Đang mở camera..."):
                    start(source, name)
            except ValueError as e:
                st.error(str(e))
        panel(name, busy, slow)
    else:
        stop()
        st.info("Đặt camera cố định, nhìn từ trên cao xuống đường, rồi bật công tắc ở cột trái. Hình không được lưu.")
    show_route(None, [])
