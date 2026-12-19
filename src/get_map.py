"""Tải bản đồ đường ô tô 4 phường Nha Trang từ OpenStreetMap (ODbL). Chạy một lần."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP_FILE = ROOT / "maps" / "nhatrang.graphml"
WARDS = [f"Phường {name}, Khánh Hòa, Vietnam"
         for name in ("Nha Trang", "Bắc Nha Trang", "Nam Nha Trang", "Tây Nha Trang")]


def main():
    import time

    import osmnx as ox
    from shapely.ops import unary_union

    ox.settings.cache_folder = str(ROOT / ".cache" / "osmnx")
    shapes = []
    for name in WARDS:
        shapes.append(ox.geocode_to_gdf(name).geometry.iloc[0])
        time.sleep(1.1)  # Nominatim giới hạn khoảng 1 yêu cầu/giây
    G = ox.graph_from_polygon(unary_union(shapes), network_type="drive")
    G = ox.truncate.largest_component(G, strongly=True)  # để mọi cặp điểm đều có đường
    MAP_FILE.parent.mkdir(exist_ok=True)
    ox.save_graphml(G, MAP_FILE)
    print(f"{G.number_of_nodes()} nút, {G.number_of_edges()} cạnh -> {MAP_FILE}")


if __name__ == "__main__":
    main()
