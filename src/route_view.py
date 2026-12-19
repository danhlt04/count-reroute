"""Phần đường né trên trang web: camera và mức kẹt đọc từ database (dùng chung với API)."""

import os
import re
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from get_map import MAP_FILE
from route import camera_weights, edge_points, edges_near, length_of, nearest_node, shortest_path
from store import CAMERA_NAME, Store
from track import ROOT

# Hai điểm của ví dụ, lệch khỏi tâm bản đồ chừng này độ kinh (khoảng 500 m mỗi bên).
EXAMPLE = 0.0045
PICKS = ["Điểm xuất phát", "Điểm đích", "Vị trí camera"]
COLORS = {"vắng": "green", "đông": "orange", "kẹt": "red"}


@st.cache_resource
def load_graph():
    import osmnx as ox

    return ox.load_graphml(MAP_FILE)


@st.cache_data
def near(_graph, lat, lon, radius):
    return edges_near(_graph, lat, lon, radius)


def line(G, edges):
    return [p for u, v, k in edges for p in edge_points(G, u, v, G[u][v][k])]


def middle(G, edges):
    """Toạ độ ở khoảng giữa một đường đi, để đặt đoạn kẹt giả sử."""
    half, gone = length_of(G, edges) / 2, 0.0
    for u, v, k in edges:
        gone += G[u][v][k]["length"]
        if gone >= half:
            break
    points = edge_points(G, u, v, G[u][v][k])
    return points[len(points) // 2]


def explain(G, before, after, weights):
    """Vì sao đường đổi hay không đổi."""
    if not weights:
        return "Chưa có chỗ nào đông hoặc kẹt trên bản đồ, nên đường không đổi."
    slow_before = length_of(G, [e for e in before if e in weights])
    if not slow_before:
        return "Đường ngắn nhất không đi qua chỗ đông hay kẹt nào, nên không cần đổi."
    if before == after:
        return (f"Đường ngắn nhất đi qua {slow_before:.0f} m đang đông hoặc kẹt, "
                "nhưng đi vòng còn tốn hơn nên vẫn giữ.")
    slow_after = length_of(G, [e for e in after if e in weights])
    avoid = f"chỉ còn {slow_after:.0f} m như vậy" if slow_after else "tránh hẳn chỗ đó"
    return (f"Đường ngắn nhất đi qua {slow_before:.0f} m đang đông hoặc kẹt. Đường né {avoid}, "
            f"đổi lại dài thêm {length_of(G, after) - length_of(G, before):.0f} m.")


def open_store():
    return Store(Path(os.environ.get("DEMXE_DB") or ROOT / "runs" / "api" / "dem-xe.db"))


def save_level(store, level, windows):
    """Ghi mức của video đang xem thành một lần đo của camera."""
    name = st.text_input("Tên camera của video đang xem (chữ, số, gạch nối)", key="camera_name")
    if st.button(f"Lưu mức {level.upper()} cho camera này"):
        if not re.fullmatch(CAMERA_NAME, name):
            st.error("Tên camera chỉ gồm chữ, số, gạch dưới hoặc gạch nối, tối đa 40 ký tự.")
            return
        store.finish(store.add(name, ""), level, windows)
        st.success(f"Đã lưu camera {name}.")


def show(level, windows):
    st.subheader("③ Đường né (mô phỏng)")
    store = open_store()
    if level:
        st.markdown("Gắn mức vừa đo vào một camera, rồi đặt camera đó lên bản đồ.")
        save_level(store, level, windows)
    if not MAP_FILE.is_file():
        st.info("Chưa có bản đồ. Chạy một lần: python src/get_map.py")
        return
    G = load_graph()
    cameras = store.cameras()
    if cameras:
        st.table({
            "Camera": [c["camera"] for c in cameras],
            "Mức": [c["level"] or "chưa đo" for c in cameras],
            "Trên bản đồ": ["chưa đặt" if c["lat"] is None else f"bán kính {c['radius']:.0f} m" for c in cameras],
        })
    points = st.session_state.setdefault("points", {})
    ys = [d["y"] for _, d in G.nodes(data=True)]
    xs = [d["x"] for _, d in G.nodes(data=True)]
    center = (sum(ys) / len(ys), sum(xs) / len(xs))
    if st.button("Xem ví dụ đường né"):
        for name, side in zip(PICKS[:2], (-EXAMPLE, EXAMPLE)):
            points[name] = (center[0], center[1] + side)
        st.session_state.pretend = True
    pretend = st.toggle("Giả sử kẹt ở giữa đường ngắn nhất (để xem đường né, không lưu)", key="pretend")
    pick = st.radio("Nhấp bản đồ để đặt", PICKS, horizontal=True)
    camera = None
    if pick == PICKS[2]:
        if cameras:
            camera = st.selectbox("Camera cần đặt", [c["camera"] for c in cameras])
            radius = st.slider("Bán kính đoạn đường của camera (mét)", 20, 500, 100, 10)
            placed = any(c["camera"] == camera and c["lat"] is not None for c in cameras)
            if placed and st.button("Gỡ camera này khỏi bản đồ"):
                store.unplace(camera)
                st.rerun()
        else:
            st.info("Chưa có camera nào: lưu mức của một video ở trên, hoặc gửi video qua API.")

    view = folium.Map(location=center, zoom_start=13)
    # Ghim và đường để trong lớp riêng: bản đồ nền không bị dựng lại nên giữ được mức zoom người dùng đang xem.
    layer = folium.FeatureGroup()
    for name, color in zip(PICKS[:2], ("green", "blue")):
        if name in points:
            folium.Marker(points[name], tooltip=name, icon=folium.Icon(color=color)).add_to(layer)
    for c in cameras:
        if c["lat"] is not None:
            folium.Marker((c["lat"], c["lon"]), tooltip=f"{c['camera']}: {c['level'] or 'chưa đo'}",
                          icon=folium.Icon(color=COLORS.get(c["level"], "gray"), icon="camera")).add_to(layer)

    before = start = end = None
    if PICKS[0] in points and PICKS[1] in points:
        start, end = (nearest_node(G, *points[p]) for p in PICKS[:2])
        before, _ = shortest_path(G, start, end)
    jams = list(cameras)
    if pretend and before:
        lat, lon = middle(G, before)
        jams.append({"level": "kẹt", "lat": lat, "lon": lon, "radius": 100})
        folium.Marker((lat, lon), tooltip="Kẹt giả sử", icon=folium.Icon(color="red", icon="warning-sign")).add_to(layer)
    weights = camera_weights(G, jams, near)
    for (u, v, k), factor in weights.items():
        color = "red" if factor >= 3 else "orange"
        folium.PolyLine(edge_points(G, u, v, G[u][v][k]), color=color, weight=9, opacity=0.4).add_to(layer)

    message, why = "Chọn đủ điểm xuất phát và điểm đích để tìm đường.", None
    if start is not None:
        after, _ = shortest_path(G, start, end, weights)
        if before is None or after is None:
            message = "Không có đường đi giữa hai điểm."
        elif before:
            folium.PolyLine(line(G, before), color="gray", weight=6, tooltip="Khi chưa tính kẹt").add_to(layer)
            folium.PolyLine(line(G, after), color="blue", weight=4, dash_array="8",
                            tooltip="Khi có tính kẹt").add_to(layer)
            message = (f"Chưa tính kẹt: {length_of(G, before) / 1000:.2f} km. "
                       f"Có tính kẹt: {length_of(G, after) / 1000:.2f} km"
                       f"{' (đổi đường).' if before != after else ' (giữ nguyên đường).'}")
            why = explain(G, before, after, weights)

    st.markdown(f"**{message}**")
    if why:
        st.write(why)
    st.caption("Xám: đường ngắn nhất. Xanh nét đứt: đường né. Cam: đoạn đông. Đỏ: đoạn kẹt.")
    click = st_folium(view, feature_group_to_add=layer, height=550, use_container_width=True,
                      returned_objects=["last_clicked"], key="route_map",
                      # Lúc xem đường né giả sử thì phóng vào khu trung tâm cho thấy rõ.
                      center=center if pretend else None, zoom=15 if pretend else None).get("last_clicked")
    if click and click != st.session_state.get("last_click"):
        st.session_state.last_click = click
        if pick != PICKS[2]:
            points[pick] = (click["lat"], click["lng"])
        elif camera:
            store.place(camera, click["lat"], click["lng"], radius)
        st.rerun()
